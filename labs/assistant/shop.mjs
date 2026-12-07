import { randomBytes } from 'node:crypto'
import { HttpError } from './http.mjs'

const shopTargets = new Set([
  'http://127.0.0.1:18080',
  'http://phoenixclub-check-frontend-1',
])
const csrfCookieName = 'phoenix_csrf_18080'
const customerCookieName = 'phoenix_customer_18080'
const ttl = 15 * 60_000
const previewTtl = 2 * 60_000
const unknownDelivery = 'The result could not be verified. Check your test-shop conversation before sending again.'
const key = () => randomBytes(32).toString('base64url')

function getCookie(response, name) {
  return response.headers.getSetCookie().map(value => value.split(';')[0])
    .find(value => value.startsWith(name + '='))
}

function publicProduct(product, detail = false) {
  const { id, name, price, discount_price, stock, is_used, category_id, platform_id } = product
  const info = { id, name, price_uah: discount_price ?? price, stock, is_used, category_id, platform_id }
  if (detail) info.description = product.description?.slice(0, 700) ?? ''
  return info
}

export function createShop(target, fetcher = fetch) {
  if (!shopTargets.has(target)) throw new Error('The assistant requires an isolated test-shop URL.')
  const sessions = new Map()

  async function api(path, options = {}) {
    let response
    try {
      response = await fetcher(target + path, {
        ...options,
        redirect: 'error',
        signal: AbortSignal.timeout(7500),
      })
    } catch {
      throw new HttpError(503, 'The isolated shop is unavailable. Start the phoenixclub-check project.')
    }
    if (response.status === 404) throw new HttpError(404, 'The test shop could not find this item.')
    if (response.status === 401 || response.status === 403 || (response.status === 400 && path === '/api/account/login')) {
      throw new HttpError(401, 'Sign in with an active customer account on the test shop.')
    }
    if (response.status === 429) throw new HttpError(429, 'The test shop rate limit was reached. Try again later.')
    if (!response.ok) throw new HttpError(502, 'The isolated shop could not complete this request.')
    return response
  }

  async function directory(path) {
    const rows = await (await api(path)).json()
    return { items: rows.slice(0, 50).map(({ id, name }) => ({ id, name })), total: rows.length }
  }

  function getSession(token) {
    const session = sessions.get(token)
    if (!session || session.expires <= Date.now()) {
      sessions.delete(token)
      throw new HttpError(401, 'Sign in to your test-shop customer account.')
    }
    return session
  }

  return {
    listCategories: () => directory('/api/categories'),
    listPlatforms: () => directory('/api/platforms'),
    async searchProducts(args) {
      const query = new URLSearchParams(Object.entries(args).filter(([, value]) => value !== undefined))
      const response = await api('/api/products?' + query)
      const { items, nextLink } = await response.json()
      return { items: items.map(item => publicProduct(item)), nextSkip: nextLink ? args.skip + args.limit : null }
    },
    async getProduct(id) {
      return publicProduct(await (await api('/api/products/' + id)).json(), true)
    },
    async signIn(email, password) {
      for (const [token, session] of sessions) {
        if (session.expires <= Date.now()) sessions.delete(token)
      }
      if (sessions.size >= 100) throw new HttpError(429, 'Too many sessions. Try again later.')
      const csrfResponse = await api('/api/account/csrf')
      const { csrf_cookie, csrf_token } = await csrfResponse.json()
      const csrfCookie = getCookie(csrfResponse, csrfCookieName)
      if (csrf_cookie !== csrfCookieName || !csrf_token || csrfCookie !== `${csrfCookieName}=${csrf_token}`) {
        throw new HttpError(502, 'The test shop did not issue CSRF credentials.')
      }
      const response = await api('/api/account/login', {
        method: 'POST',
        headers: { Cookie: csrfCookie, 'X-CSRF-Token': csrf_token },
        body: new URLSearchParams({ username: email, password }),
      })
      const customerCookie = getCookie(response, customerCookieName)
      if (!customerCookie) throw new HttpError(502, 'The test shop did not issue a customer session.')
      if (sessions.size >= 100) throw new HttpError(429, 'Too many sessions. Try again later.')
      const token = key()
      sessions.set(token, {
        headers: { Cookie: csrfCookie + '; ' + customerCookie, 'X-CSRF-Token': csrf_token },
        preview: null,
        expires: Date.now() + ttl,
      })
      return { token, expiresInSeconds: ttl / 1000 }
    },
    async signOut(token) {
      const session = sessions.get(token)
      sessions.delete(token)
      if (session) {
        try {
          await api('/api/account/logout', { method: 'POST', headers: session.headers })
        } catch {
          // The assistant session is revoked even if the shop cannot be reached.
        }
      }
    },
    preview(token, body) {
      const session = getSession(token)
      const confirmationId = key()
      session.preview = { confirmationId, body, expires: Date.now() + previewTtl }
      return { confirmationId, body, expiresInSeconds: previewTtl / 1000 }
    },
    async sendSupportMessage(token, confirmationId) {
      const session = getSession(token)
      const preview = session.preview
      if (!preview || preview.confirmationId !== confirmationId || preview.expires <= Date.now()) {
        throw new HttpError(409, 'Review a fresh message preview before sending.')
      }
      // Consume before awaiting the upstream write so even simultaneous calls cannot replay it.
      session.preview = null
      try {
        const response = await api('/api/account/chat', {
          method: 'POST',
          body: JSON.stringify({ body: preview.body }),
          headers: { ...session.headers, 'Content-Type': 'application/json' },
        })
        const { id, created_at } = await response.json()
        if (response.status !== 201 || !Number.isInteger(id)) throw new Error('Unconfirmed write')
        return { id, created_at, sent: true }
      } catch (error) {
        if (error instanceof HttpError && error.status < 500) throw error
        throw new HttpError(502, unknownDelivery)
      }
    },
  }
}
