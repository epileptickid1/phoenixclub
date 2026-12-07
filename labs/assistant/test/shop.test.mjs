import assert from 'node:assert/strict'
import { randomUUID } from 'node:crypto'
import { test } from 'node:test'
import { connectMcp, sendTool } from '../mcp.mjs'

const shop = 'http://127.0.0.1:18080'
const assistant = 'http://127.0.0.1:18103'
const password = 'Only-for-isolated-assistant-checks!19'

async function account() {
  const csrf = await fetch(shop + '/api/account/csrf')
  const { csrf_token } = await csrf.json()
  const email = 'mcp-' + randomUUID() + '@example.com'
  const headers = {
    Cookie: csrf.headers.getSetCookie()[0].split(';')[0],
    'X-CSRF-Token': csrf_token, 'Content-Type': 'application/json',
  }
  const register = await fetch(shop + '/api/account/register', {
    method: 'POST', headers, body: JSON.stringify({ email, password }),
  })
  assert.equal(register.status, 201)
  const login = await fetch(shop + '/api/account/login', {
    method: 'POST', headers: { ...headers, 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ username: email, password }),
  })
  assert.equal(login.status, 204)
  return { email, cookies: login.headers.getSetCookie()[0].split(';')[0] }
}

async function post(path, body, token) {
  return fetch(assistant + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(token && { Authorization: 'Bearer ' + token }) },
    body: JSON.stringify(body),
  })
}

test('MCP reads the isolated shop and stores one confirmed message in the owner conversation', async t => {
  const anonymous = await connectMcp(assistant + '/mcp')
  t.after(() => anonymous.close())
  for (const name of ['list_categories', 'list_platforms', 'search_products']) {
    const result = await anonymous.callTool({ name, arguments: {} })
    assert.ok(Array.isArray(result.structuredContent?.items), name)
  }
  const [owner, other] = await Promise.all([account(), account()])
  const login = await post('/api/session', { email: owner.email, password })
  assert.equal(login.status, 200)
  const { token } = await login.json()
  t.after(() => fetch(assistant + '/api/session', { method: 'DELETE', headers: { Authorization: 'Bearer ' + token } }))
  const message = 'PhoenixClub isolated MCP verification ' + randomUUID()
  const preview = await post('/api/support/preview', { body: message }, token)
  assert.equal(preview.status, 200)
  const { confirmationId, body } = await preview.json()
  assert.equal(body, message)
  const args = { name: sendTool, arguments: { confirmationId } }
  assert.ok((await anonymous.callTool(args)).isError)
  const stream = await post('/api/support/confirm', { confirmationId }, token)
  const output = await stream.text()
  assert.match(output, /event: tool_result\ndata: {"name":"send_support_message","ok":true/)
  assert.match(output, /event: done/)
  const retry = await post('/api/support/confirm', { confirmationId }, token)
  assert.match(await retry.text(), /event: error/)
  const ownerChat = await (await fetch(shop + '/api/account/chat', { headers: { Cookie: owner.cookies } })).json()
  const otherChat = await (await fetch(shop + '/api/account/chat', { headers: { Cookie: other.cookies } })).json()
  assert.equal(ownerChat.messages.filter(entry => entry.body === message && entry.sender === 'customer').length, 1)
  assert.equal(otherChat.messages.filter(entry => entry.body === message).length, 0)
})
