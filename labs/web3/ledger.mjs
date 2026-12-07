import { spawn } from 'node:child_process'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { createServer } from 'node:net'
import { setTimeout as delay } from 'node:timers/promises'
import solc from 'solc'
import { Web3 } from 'web3'

const require = createRequire(import.meta.url)
const chainId = 31337
const contractName = 'RepairLedger'
const filename = contractName + '.sol'

export async function compileLedger() {
  const content = await readFile(new URL('./contracts/' + filename, import.meta.url), 'utf8')
  const output = JSON.parse(solc.compile(JSON.stringify({
    language: 'Solidity',
    sources: { [filename]: { content } },
    settings: {
      evmVersion: 'cancun',
      optimizer: { enabled: true, runs: 200 },
      outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object'] } },
    },
  })))
  const errors = output.errors?.filter(item => item.severity === 'error') ?? []
  if (errors.length) throw new Error(errors.map(item => item.formattedMessage).join('\n'))
  const { abi, evm } = output.contracts[filename][contractName]
  return { abi, data: '0x' + evm.bytecode.object }
}

function freeLoopbackPort() {
  return new Promise((resolve, reject) => {
    const socket = createServer()
    socket.once('error', reject)
    socket.listen(0, '127.0.0.1', () => {
      const { port } = socket.address()
      socket.close(error => error ? reject(error) : resolve(port))
    })
  })
}

export async function createLedger() {
  const artifact = await compileLedger()
  const port = await freeLoopbackPort()
  const platform = process.platform
  const arch = process.arch === 'x64' ? 'amd64' : process.arch
  const binary = platform === 'win32' ? 'anvil.exe' : 'anvil'
  const executable = require.resolve(`@foundry-rs/anvil-${platform}-${arch}/bin/${binary}`)
  const anvil = spawn(executable, [
    '--host', '127.0.0.1', '--port', String(port), '--chain-id', String(chainId), '--hardfork', 'cancun',
    '--accounts', '2', '--balance', '100', '--mnemonic-random', '12', '--quiet',
  ], { windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'] })
  const rpcUrl = 'http://127.0.0.1:' + port
  let problem
  let diagnostic = ''
  anvil.once('error', error => { problem = error })
  anvil.stderr.on('data', bytes => { diagnostic = (diagnostic + bytes.toString()).slice(-4000) })
  const close = () => { if (anvil.exitCode === null) anvil.kill() }

  try {
    let ready = false
    for (let i = 0; i < 50; i += 1) {
      if (problem || anvil.exitCode !== null) throw problem ?? new Error('Anvil exited. ' + diagnostic)
      try {
        const response = await fetch(rpcUrl, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'eth_chainId', params: [] }),
          signal: AbortSignal.timeout(1000),
        })
        if (Number((await response.json()).result) === chainId) {
          ready = true
          break
        }
      } catch {
        // Wait for Anvil to bind the private RPC port.
      }
      await delay(100)
    }
    if (!ready) throw new Error('Anvil failed to start on its loopback port.')
    const web3 = new Web3(rpcUrl)
    const accounts = await web3.eth.getAccounts()
    const factory = new web3.eth.Contract(artifact.abi)
    const deploy = factory.deploy({
      data: artifact.data,
    })
    const gas = await deploy.estimateGas({ from: accounts[0] })
    const contract = await deploy.send({ from: accounts[0], gas: gas.toString() })
    const config = { chainId, accounts, address: contract.options.address, abi: artifact.abi }
    return { config, close, rpcUrl, web3, contract }
  } catch (error) {
    close()
    throw error
  }
}
