import { Web3 } from 'web3'

const $ = selector => document.querySelector(selector)
const caseInput = $('#case')
const roleInput = $('#role')
const advance = $('#advance')
const refresh = $('#refresh')
const result = $('#result')
const statusNames = ['Без запису', 'Прийнято', 'У ремонті', 'Готово до видачі']
let config
let contract
let current
let busy = false

function updateControls() {
  const operator = roleInput.value === '0'
  advance.disabled = busy || !contract || !operator || current === undefined || current >= 3
  refresh.disabled = busy || !contract
  caseInput.disabled = busy
  roleInput.disabled = busy
  $('#account').textContent = config?.accounts[Number(roleInput.value)] ?? ''
  advance.textContent = operator && current < 3 ? 'Записати: ' + statusNames[current + 1] : 'Записати наступний етап'
}

async function readLedger() {
  const caseNumber = Number(caseInput.value)
  const [status, events] = await Promise.all([
    contract.methods.status(caseNumber).call(),
    contract.getPastEvents('StatusChangedOnChain', {
      filter: { caseNumber }, fromBlock: 0, toBlock: 'latest',
    }),
  ])
  current = Number(status)
  $('#steps').querySelectorAll('li').forEach((item, index) => {
    item.toggleAttribute('data-done', index < current)
    if (index === current) item.setAttribute('aria-current', 'step')
    else item.removeAttribute('aria-current')
  })
  $('#empty').hidden = events.length !== 0
  const items = events.map(event => {
    const item = document.createElement('li')
    const title = document.createElement('strong')
    title.textContent = statusNames[Number(event.returnValues.current)] + ' · блок ' + event.blockNumber
    const hash = document.createElement('code')
    hash.textContent = event.transactionHash
    item.append(title, hash)
    return item
  })
  $('#journal').replaceChildren(...items.reverse())
}

async function run(handler, message) {
  if (busy) return
  busy = true
  updateControls()
  result.textContent = ''
  try {
    await handler()
  } catch {
    result.textContent = message
  } finally {
    busy = false
    updateControls()
  }
}

caseInput.addEventListener('change', () => {
  current = undefined
  void run(readLedger, 'Не вдалося прочитати звернення з локального контракту.')
})
roleInput.addEventListener('change', updateControls)
refresh.addEventListener('click', () => void run(readLedger, 'Не вдалося оновити дані з локального контракту.'))
advance.addEventListener('click', () => void run(async () => {
  const tx = contract.methods.advance(Number(caseInput.value), current)
  const from = config.accounts[Number(roleInput.value)]
  const gas = await tx.estimateGas({ from })
  const receipt = await tx.send({ from, gas: gas.toString() })
  result.textContent = 'Транзакцію підтверджено в блоці ' + receipt.blockNumber + '.'
  current = undefined
  await readLedger()
}, 'Не вдалося підтвердити новий етап. Оновіть стан із мережі перед повторною спробою.'))

void run(async () => {
  const response = await fetch('/api/contract')
  if (!response.ok) throw new Error()
  config = await response.json()
  const web3 = new Web3(window.location.origin + '/rpc')
  const chain = await web3.eth.getChainId()
  if (chain !== BigInt(config.chainId) || chain !== 31337n) throw new Error()
  contract = new web3.eth.Contract(config.abi, config.address)
  $('#network').textContent = 'Локальна мережа Anvil · ' + chain
  $('#contract').textContent = config.address
  await readLedger()
}, 'Локальна мережа недоступна. Запустіть лабораторний сервіс і перезавантажте сторінку.')
