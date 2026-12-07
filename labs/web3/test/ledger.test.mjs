import assert from 'node:assert/strict'
import { once } from 'node:events'
import { test } from 'node:test'
import { Web3 } from 'web3'
import { createLedger } from '../ledger.mjs'
import { createWebServer } from '../server.mjs'

test('a browser-style web3 client reads the local Solidity contract and records a repair', async t => {
  const ledger = await createLedger()
  const server = createWebServer(ledger).listen(0, '127.0.0.1')
  t.after(() => { server.closeAllConnections(); server.close() })
  await once(server, 'listening')
  const url = 'http://127.0.0.1:' + server.address().port
  const config = await (await fetch(url + '/api/contract')).json()
  const [operator, customer] = config.accounts
  const web3 = new Web3(url + '/rpc')
  assert.equal(await web3.eth.getChainId(), 31337n)
  assert.ok((await web3.eth.getCode(config.address)).length > 2)
  const contract = new web3.eth.Contract(config.abi, config.address)
  assert.equal((await contract.methods.operator().call()).toLowerCase(), operator.toLowerCase())
  assert.equal(await contract.methods.status(1001).call(), 0n)
  assert.equal(await contract.methods.status(1002).call(), 0n)
  await assert.rejects(contract.methods.status(9999).call())
  await assert.rejects(contract.methods.advance(1001, 0).estimateGas({ from: customer }))

  const first = contract.methods.advance(1001, 0)
  const gas = await first.estimateGas({ from: operator })
  const firstReceipt = await first.send({ from: operator, gas: gas.toString() })
  assert.equal(firstReceipt.status, 1n)
  assert.match(firstReceipt.transactionHash, /^0x[\da-f]{64}$/i)
  assert.equal(await contract.methods.status(1001).call(), 1n)
  await assert.rejects(first.estimateGas({ from: operator }))
  assert.equal(await contract.methods.status(1002).call(), 0n)

  await contract.methods.advance(1001, 1).send({ from: operator, gas: '150000' })
  await contract.methods.advance(1001, 2).send({ from: operator, gas: '150000' })
  await assert.rejects(contract.methods.advance(1001, 3).estimateGas({ from: operator }))
  assert.equal(await contract.methods.status(1001).call(), 3n)
  const events = await contract.getPastEvents('StatusChangedOnChain', {
    filter: { caseNumber: 1001 }, fromBlock: 0, toBlock: 'latest',
  })
  assert.deepEqual(events.map(event => event.returnValues.current), [1n, 2n, 3n])
  assert.equal(events[0].transactionHash, firstReceipt.transactionHash)
  assert.equal(events[0].returnValues.recordedBy.toLowerCase(), operator.toLowerCase())

  async function rpc(method, params, origin) {
    return fetch(url + '/rpc', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(origin && { Origin: origin }) },
      body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
    })
  }
  assert.equal((await (await rpc('anvil_reset', [])).json()).error.code, -32601)
  assert.equal((await (await rpc('eth_sendTransaction', [{ from: operator, to: customer, value: '0x1' }])).json()).error.code, -32601)
  assert.equal((await rpc('eth_chainId', [], 'https://example.invalid')).status, 403)
})
