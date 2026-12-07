import assert from 'node:assert/strict'
import { once } from 'node:events'
import { test } from 'node:test'
import { createApp } from '../server.mjs'
import { connectMcp, sendTool } from '../mcp.mjs'

const directory = [{ id: 1, name: 'Demo category' }]
const product = { id: 3, name: 'Demo cartridge', price: '999.00', discount_price: '799.00', stock: 2 }
const token = 'x'.repeat(43)

function fixtureShop(calls, writes) {
  return async function fixture(url, options) {
    const target = new URL(url)
    calls.push(target.pathname)
    if (target.pathname.endsWith('/csrf')) {
      return Response.json({ csrf_cookie: 'phoenix_csrf_18080', csrf_token: 'test-csrf' }, { headers: [
        ['Set-Cookie', 'phoenix_csrf=ambient; Path=/'], ['Set-Cookie', 'phoenix_csrf_18080=test-csrf; Path=/'],
      ] })
    }
    if (target.pathname.endsWith('/login')) {
      assert.equal(options.headers.Cookie, 'phoenix_csrf_18080=test-csrf')
      const email = options.body.get('username')
      return new Response(null, { status: 204, headers: [
        ['Set-Cookie', 'phoenix_customer=ambient; Path=/'], ['Set-Cookie', `phoenix_customer_18080=${email}; Path=/`],
      ] })
    }
    if (target.pathname.endsWith('/logout')) return new Response(null, { status: 204 })
    if (target.pathname.endsWith('/chat')) {
      assert.equal(options.headers['X-CSRF-Token'], 'test-csrf')
      writes.push({ cookies: options.headers.Cookie, ...JSON.parse(options.body) })
      return Response.json({ id: 84, created_at: '2026-01-01T00:00:00Z' }, { status: 201 })
    }
    if (target.pathname.endsWith('/products')) {
      assert.equal(target.searchParams.get('skip'), '0')
      return Response.json({ items: [product], nextLink: null })
    }
    if (target.pathname.endsWith('/products/3')) return Response.json(product)
    return Response.json(directory)
  }
}

function fixtureModel(calls) {
  return async function model(url, options) {
    if (url.endsWith('/tags')) return Response.json({ models: [{ name: 'qwen3:1.7b' }] })
    const body = JSON.parse(options.body)
    calls.push(body)
    const messages = calls.length === 1
      ? [{ message: { tool_calls: [
          { function: { name: 'search_products', arguments: { limit: 1 } } },
          { function: { name: sendTool, arguments: { confirmationId: token } } },
        ], thinking: 'private model reasoning' }, done: false }]
      : [{ message: { content: 'Demo ' }, done: false }, { message: { content: 'cartridge' }, done: false }]
    return new Response([...messages, { message: {}, done: true }].map(value => JSON.stringify(value)).join('\n') + '\n')
  }
}

async function start(t, options) {
  const server = createApp(options).listen(0, '127.0.0.1')
  await once(server, 'listening')
  t.after(() => { server.closeAllConnections(); server.close() })
  const origin = 'http://127.0.0.1:' + server.address().port
  async function post(path, body, bearer, headers = {}) {
    if (bearer) headers.Authorization = 'Bearer ' + bearer
    return fetch(origin + path, {
      method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body),
    })
  }
  async function connect(bearer) {
    const client = await connectMcp(origin + '/mcp', bearer)
    t.after(() => client.close())
    return client
  }
  return { post, connect }
}

test('official MCP clients discover four reads and one write, and the server validates inputs', async t => {
  const calls = []
  const { connect, post } = await start(t, { shopFetch: fixtureShop(calls, []) })
  const client = await connect()
  const { tools } = await client.listTools()
  assert.equal(tools.filter(tool => tool.annotations.readOnlyHint).length, 4)
  assert.equal(tools.filter(tool => !tool.annotations.readOnlyHint).length, 1)
  for (const name of ['list_categories', 'list_platforms']) {
    const response = await client.callTool({ name, arguments: {} })
    assert.deepEqual(response.structuredContent.items, directory)
  }
  const products = await client.callTool({ name: 'search_products', arguments: { limit: 1 } })
  assert.equal(products.structuredContent.items[0].price_uah, '799.00')
  const detail = await client.callTool({ name: 'get_product', arguments: { product_id: 3 } })
  assert.equal(detail.structuredContent.name, product.name)
  for (const args of [{ product_id: '../account/chat' }, { product_id: 3, path: '/admin/orders' }, { product_id: 999999999999 }]) {
    const response = await client.callTool({ name: 'get_product', arguments: args })
    assert.ok(response.isError)
  }
  assert.equal(calls.length, 4)
  const foreign = await post('/mcp', {}, undefined, { Origin: 'https://example.invalid' })
  assert.equal(foreign.status, 403)
  assert.throws(() => createApp({ shopUrl: 'http://localhost:8080' }), /isolated/)
})

test('only an authenticated caller can use their one-time message preview', async t => {
  const writes = []
  const { connect, post } = await start(t, { shopFetch: fixtureShop([], writes) })
  async function signIn(email) {
    const response = await post('/api/session', { email, password: 'test-fixture-password' })
    assert.equal(response.status, 200)
    return (await response.json()).token
  }
  const body = 'Test-only message in the owner conversation'
  const [ownerToken, strangerToken] = await Promise.all([signIn('owner@example.com'), signIn('other@example.com')])
  const unauthenticated = await post('/api/support/preview', { body }, null, { Cookie: 'phoenix_customer_18080=ambient' })
  assert.equal(unauthenticated.status, 401)
  const preview = await post('/api/support/preview', { body }, ownerToken)
  const { confirmationId } = await preview.json()
  const args = { name: sendTool, arguments: { confirmationId } }
  assert.ok((await (await connect()).callTool(args)).isError)
  assert.ok((await (await connect(strangerToken)).callTool(args)).isError)
  assert.equal(writes.length, 0)
  const owner = await connect(ownerToken)
  const concurrent = await Promise.all([owner.callTool(args), owner.callTool(args)])
  assert.equal(concurrent.filter(result => result.isError).length, 1)
  assert.deepEqual(writes, [{ cookies: 'phoenix_csrf_18080=test-csrf; phoenix_customer_18080=owner@example.com', body }])
})

test('SSE exposes real MCP reads and final token chunks without forwarding any write tools', async t => {
  const writes = []
  const modelRequests = []
  const { post } = await start(t, { shopFetch: fixtureShop([], writes), modelFetch: fixtureModel(modelRequests) })
  const response = await post('/api/chat', { history: [{ role: 'user', content: 'What is in stock?' }] })
  assert.match(response.headers.get('content-type'), /^text\/event-stream/)
  const output = await response.text()
  assert.match(output, /event: tool_call\ndata: {"name":"search_products"/)
  assert.match(output, /event: tool_result\ndata: {"name":"search_products","ok":true/)
  assert.match(output, /event: token\ndata: {"text":"Demo "}/)
  assert.match(output, /event: token\ndata: {"text":"cartridge"}/)
  assert.match(output, /event: done/)
  assert.doesNotMatch(output, /private model reasoning|send_support_message/)
  assert.equal(modelRequests.length, 2)
  assert.ok(modelRequests.every(request => request.tools.every(tool => tool.function.name !== sendTool)))
  assert.deepEqual(writes, [])
})
