import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js'
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js'
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'
import { z } from 'zod'
import { HttpError, readJson, reply } from './http.mjs'

const id = z.number().int().min(1).max(2_147_483_647)
export const sendTool = 'send_support_message'
export const readTools = new Set(['list_categories', 'list_platforms', 'search_products', 'get_product'])
const readOnly = { readOnlyHint: true, destructiveHint: false, openWorldHint: false }

function toolResult(handler) {
  return async args => {
    try {
      const data = await handler(args)
      return { structuredContent: data, content: [{ type: 'text', text: JSON.stringify(data) }] }
    } catch (error) {
      const text = error instanceof HttpError ? error.message : 'The test-shop request failed.'
      return { isError: true, content: [{ type: 'text', text }] }
    }
  }
}

export function getBearer(request) {
  return /^Bearer ([\w-]{43})$/.exec(request.headers.authorization ?? '')?.[1]
}

export async function serveMcp(request, response, shop) {
  if (request.method !== 'POST') {
    response.setHeader('Allow', 'POST')
    return reply(response, 405, {
      jsonrpc: '2.0', id: null, error: { code: -32000, message: 'This MCP endpoint uses per-request POST.' },
    })
  }
  const body = await readJson(request)
  const server = new McpServer({ name: 'phoenixclub-test-shop', version: '1.0.0' })
  const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true })
  response.once('close', () => void server.close())

  server.registerTool('list_categories', {
    description: 'Read category IDs and names from the PhoenixClub test catalogue.',
    inputSchema: z.strictObject({}),
    annotations: readOnly,
  }, toolResult(() => shop.listCategories()))
  server.registerTool('list_platforms', {
    description: 'Read game platform IDs and names from the PhoenixClub test catalogue.',
    inputSchema: z.strictObject({}),
    annotations: readOnly,
  }, toolResult(() => shop.listPlatforms()))
  server.registerTool('search_products', {
    description: 'Search the test catalogue for a product. Use an empty argument object to see recent products and their availability.',
    inputSchema: z.strictObject({
      q: z.string().trim().min(1).max(100).optional(),
      category_id: id.optional(),
      platform_id: id.optional(),
      in_stock: z.boolean().optional(),
      skip: z.number().int().min(0).max(10_000).default(0),
      limit: z.number().int().min(1).max(8).default(5),
    }),
    annotations: readOnly,
  }, toolResult(args => shop.searchProducts(args)))
  server.registerTool('get_product', {
    description: 'Read details, price in UAH and stock for one product ID from the test catalogue.',
    inputSchema: z.strictObject({ product_id: id }),
    annotations: readOnly,
  }, toolResult(({ product_id }) => shop.getProduct(product_id)))
  server.registerTool(sendTool, {
    description: 'Send the reviewed message to staff in your own test-shop support conversation. Use the authenticated caller’s one-time confirmation ID from the displayed preview, after the caller approves that exact text.',
    inputSchema: z.strictObject({ confirmationId: z.string().regex(/^[\w-]{43}$/) }),
    annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: false, openWorldHint: false },
  }, toolResult(({ confirmationId }) => shop.sendSupportMessage(getBearer(request), confirmationId)))

  await server.connect(transport)
  await transport.handleRequest(request, response, body)
}

export async function connectMcp(url, token) {
  const client = new Client({ name: 'phoenixclub-assistant', version: '1.0.0' })
  const headers = token ? { Authorization: 'Bearer ' + token } : {}
  const transport = new StreamableHTTPClientTransport(new URL(url), { requestInit: { headers } })
  // This server has no server-initiated notification stream. Older protocol clients
  // may still attempt a GET after initializing. They can continue using POST.
  client.onerror = () => {}
  try {
    await client.connect(transport)
    return client
  } catch (error) {
    await transport.close()
    throw error
  }
}
