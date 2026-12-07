import { readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { pathToFileURL } from 'node:url'
import { z } from 'zod'
import { confirmSupport, createModel, runChat } from './chat.mjs'
import { HttpError, readJson, reply } from './http.mjs'
import { getBearer, serveMcp } from './mcp.mjs'
import { createShop } from './shop.mjs'

const assets = {
  '/': ['index.html', 'text/html'],
  '/style.css': ['style.css', 'text/css'],
  '/app.js': ['app.js', 'text/javascript'],
}
const login = z.strictObject({ email: z.email().max(254), password: z.string().min(1).max(128) })
const message = z.strictObject({ body: z.string().trim().min(1).max(1000) })
const confirm = z.strictObject({ confirmationId: z.string().regex(/^[\w-]{43}$/) })
const history = z.strictObject({
  history: z.array(z.strictObject({
    role: z.enum(['user', 'assistant']),
    content: z.string().trim().min(1).max(1500),
  })).min(1).max(5).refine(entries => entries.at(-1)?.role === 'user'),
})

async function input(request, schema) {
  const parsed = schema.safeParse(await readJson(request))
  if (!parsed.success) throw new HttpError(400, 'Check your submitted fields and their lengths.')
  return parsed.data
}

async function stream(response, handler) {
  response.writeHead(200, { 'Content-Type': 'text/event-stream; charset=utf-8', 'X-Accel-Buffering': 'no' })
  response.flushHeaders()
  const disconnected = new AbortController()
  response.once('close', () => disconnected.abort())
  const signal = AbortSignal.any([disconnected.signal, AbortSignal.timeout(180_000)])
  const emit = (event, value) => {
    if (!response.destroyed) response.write('event: ' + event + '\ndata: ' + JSON.stringify(value) + '\n\n')
  }
  const heartbeat = setInterval(() => response.write(': heartbeat\n\n'), 10_000)
  try {
    await handler(emit, signal)
    emit('done', {})
  } catch (error) {
    if (!disconnected.signal.aborted) {
      const message = error instanceof HttpError ? error.message : signal.aborted
        ? 'The request timed out.'
        : 'The assistant could not complete the request.'
      emit('error', { message })
    }
  } finally {
    clearInterval(heartbeat)
    response.end()
  }
}

export function createApp({
  shopUrl = 'http://127.0.0.1:18080',
  ollamaUrl = 'http://127.0.0.1:18140',
  shopFetch,
  modelFetch,
} = {}) {
  const shop = createShop(shopUrl, shopFetch)
  const model = createModel(ollamaUrl, modelFetch)
  let chatActive = false
  const server = createServer(async (request, response) => {
    response.setHeader('Cache-Control', 'no-store')
    response.setHeader('Referrer-Policy', 'no-referrer')
    response.setHeader('X-Content-Type-Options', 'nosniff')
    response.setHeader('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    const port = server.address().port
    const hosts = ['localhost', '127.0.0.1'].map(name => name + ':' + port)
    try {
      const host = request.headers.host
      const origin = request.headers.origin
      if (!hosts.includes(host) || (origin && origin !== 'http://' + host)) {
        throw new HttpError(403, 'Open the assistant on its loopback URL.')
      }
      const path = new URL(request.url, 'http://localhost').pathname
      const method = request.method
      const mcpUrl = 'http://127.0.0.1:' + port + '/mcp'
      if (path === '/mcp') return await serveMcp(request, response, shop)
      if (method === 'GET' && Object.hasOwn(assets, path)) {
        const [file, type] = assets[path]
        const body = await readFile(new URL('./public/' + file, import.meta.url))
        response.writeHead(200, { 'Content-Type': type + '; charset=utf-8' })
        return response.end(body)
      }
      if (method === 'GET' && path === '/health') return reply(response, 200, { status: 'ok' })
      if (method === 'GET' && path === '/api/model') {
        return reply(response, 200, { model: model.name, ready: await model.ready() })
      }
      if (method === 'POST' && path === '/api/chat') {
        const { history: messages } = await input(request, history)
        if (chatActive) throw new HttpError(429, 'The local model is already processing another request.')
        chatActive = true
        try {
          return await stream(response, (emit, signal) => runChat(model, mcpUrl, messages, emit, signal))
        } finally {
          chatActive = false
        }
      }
      if (method === 'POST' && path === '/api/session') {
        const { email, password } = await input(request, login)
        return reply(response, 200, await shop.signIn(email, password))
      }
      const token = getBearer(request)
      if (method === 'DELETE' && path === '/api/session') {
        await shop.signOut(token)
        return response.writeHead(204).end()
      }
      if (method === 'POST' && path === '/api/support/preview') {
        const { body } = await input(request, message)
        return reply(response, 200, shop.preview(token, body))
      }
      if (method === 'POST' && path === '/api/support/confirm') {
        const { confirmationId } = await input(request, confirm)
        return await stream(response, (emit, signal) => confirmSupport(mcpUrl, token, confirmationId, emit, signal))
      }
      return reply(response, 404, { error: 'This route is unavailable.' })
    } catch (error) {
      if (response.headersSent) return response.end()
      return reply(response, error.status ?? 500, {
        error: error instanceof HttpError ? error.message : 'The assistant could not complete the request.',
      })
    }
  })
  return server
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const bind = process.env.BIND_HOST ?? '127.0.0.1'
  createApp({ shopUrl: process.env.SHOP_URL, ollamaUrl: process.env.OLLAMA_URL })
    .listen(18103, bind, () => console.log('Assistant and MCP are listening on port 18103.'))
}
