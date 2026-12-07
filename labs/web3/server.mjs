import { readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { pathToFileURL } from 'node:url'
import { createLedger } from './ledger.mjs'

const assets = {
  '/': ['./public/index.html', 'text/html'],
  '/app.js': ['./dist/app.js', 'text/javascript'],
  '/style.css': ['./public/style.css', 'text/css'],
}
const reads = new Set([
  'eth_chainId', 'eth_call', 'eth_blockNumber', 'eth_estimateGas', 'eth_getBlockByNumber',
  'eth_getCode', 'eth_getLogs', 'eth_getTransactionCount', 'eth_getTransactionReceipt',
  'eth_getTransactionByHash', 'eth_gasPrice', 'eth_maxPriorityFeePerGas', 'eth_feeHistory', 'net_version',
])

function json(response, status, value) {
  response.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' })
  return response.end(JSON.stringify(value))
}

async function body(request) {
  if (request.headers['content-type']?.split(';')[0] !== 'application/json') throw new Error()
  let size = 0
  const chunks = []
  for await (const chunk of request.iterator({ destroyOnReturn: false })) {
    size += chunk.length
    if (size > 8192) {
      request.resume()
      throw new Error()
    }
    chunks.push(chunk)
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf8'))
}

export function createWebServer(ledger) {
  const { config, rpcUrl, web3 } = ledger
  const selector = web3.eth.abi.encodeFunctionSignature('advance(uint32,uint8)')
  const localAccounts = new Set(config.accounts.map(account => account.toLowerCase()))
  const address = config.address.toLowerCase()

  function permitsWrite(params) {
    const tx = params?.[0]
    const data = tx?.data ?? tx?.input
    return params?.length === 1 && typeof tx?.from === 'string' && localAccounts.has(tx.from.toLowerCase())
      && typeof tx.to === 'string' && tx.to.toLowerCase() === address
      && typeof data === 'string' && /^0x[0-9a-fA-F]{136}$/.test(data) && data.startsWith(selector)
      && (tx.value === undefined || /^0x0+$/.test(tx.value))
  }

  const server = createServer(async (request, response) => {
    response.setHeader('Cache-Control', 'no-store')
    response.setHeader('X-Content-Type-Options', 'nosniff')
    response.setHeader('Referrer-Policy', 'no-referrer')
    response.setHeader('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    const { port } = server.address()
    const host = request.headers.host
    const origin = request.headers.origin
    if (!['127.0.0.1:' + port, 'localhost:' + port].includes(host) || (origin && origin !== 'http://' + host)) {
      return json(response, 403, { error: 'Open the lab on its loopback URL.' })
    }
    const path = new URL(request.url, 'http://localhost').pathname
    if (request.method === 'GET' && path === '/health') return json(response, 200, { status: 'ok' })
    if (request.method === 'GET' && path === '/api/contract') return json(response, 200, config)
    if (request.method === 'GET' && Object.hasOwn(assets, path)) {
      try {
        const [file, type] = assets[path]
        const data = await readFile(new URL(file, import.meta.url))
        response.writeHead(200, { 'Content-Type': type + '; charset=utf-8' })
        return response.end(data)
      } catch {
        return json(response, 500, { error: 'Unable to load the lab asset.' })
      }
    }
    if (request.method !== 'POST' || path !== '/rpc') return json(response, 404, { error: 'Route unavailable.' })
    let payload
    try {
      payload = await body(request)
      if (payload?.jsonrpc !== '2.0' || !['number', 'string'].includes(typeof payload.id)
          || !Array.isArray(payload.params)) throw new Error()
    } catch {
      return json(response, 400, { jsonrpc: '2.0', id: null, error: { code: -32600, message: 'Invalid request' } })
    }
    if (!reads.has(payload.method) && !(payload.method === 'eth_sendTransaction' && permitsWrite(payload.params))) {
      return json(response, 200, { jsonrpc: '2.0', id: payload.id, error: { code: -32601, message: 'Method unavailable' } })
    }
    try {
      const upstream = await fetch(rpcUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        redirect: 'error',
        signal: AbortSignal.timeout(8000),
      })
      return json(response, 200, await upstream.json())
    } catch {
      return json(response, 200, { jsonrpc: '2.0', id: payload.id, error: { code: -32000, message: 'Local chain unavailable' } })
    }
  })
  server.on('close', ledger.close)
  return server
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const ledger = await createLedger()
  const server = createWebServer(ledger)
  for (const signal of ['SIGINT', 'SIGTERM']) {
    process.once(signal, () => server.close())
  }
  server.on('error', error => {
    ledger.close()
    console.error(error.message)
    process.exitCode = 1
  })
  server.listen(18104, process.env.BIND_HOST ?? '127.0.0.1', () => console.log('Repair ledger listening on port 18104.'))
}
