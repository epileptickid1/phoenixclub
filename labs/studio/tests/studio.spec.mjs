import { expect, test } from '@playwright/test'

async function signIn(page, user, password) {
  await page.goto('/')
  await page.getByLabel('Демонстраційний профіль').selectOption(user)
  await page.getByLabel('Пароль', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Увійти', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Спільний документ' })).toBeVisible()
}

function block(page, text) {
  return page.locator('.doc-block').filter({ hasText: text })
}

test('independent browsers sync Markdown, drag order, keyboard order, conflicts and reconnect', async ({ page: anna, browser, baseURL }) => {
  const other = await browser.newContext({ baseURL })
  const oleh = await other.newPage()
  try {
    await Promise.all([signIn(anna, 'anna', 'orbit-anna'), signIn(oleh, 'oleh', 'orbit-oleh')])
    await anna.getByLabel('Новий тип блоку').selectOption('paragraph')
    await anna.getByRole('button', { name: 'Додати блок' }).click()
    await anna.locator('textarea').fill('Спільна **версія** <b>текст</b>')
    await expect(oleh.locator('.block-preview strong').filter({ hasText: 'версія' })).toBeVisible()
    await expect(oleh.locator('.block-preview b')).toHaveCount(0)
    await expect(block(oleh, 'Спільна версія')).toHaveClass(/remote-change/)
    await expect(oleh.getByText('Анна редагує блок')).toBeVisible()
    await anna.getByRole('button', { name: 'Готово' }).click()

    const moved = block(anna, 'Спільна версія')
    await moved.getByRole('button', { name: /Перетягнути блок/ }).dragTo(anna.locator('.doc-block').first(), { targetPosition: { x: 15, y: 8 } })
    await expect(oleh.locator('.doc-block').first()).toContainText('Спільна версія')
    await expect(oleh.getByText('Анна переміщує блок')).toBeVisible()
    await oleh.locator('.doc-block').first().getByRole('button', { name: /Перетягнути блок/ }).press('Alt+ArrowDown')
    await expect(anna.locator('.doc-block').nth(1)).toContainText('Спільна версія')

    let release
    let received
    const waitForRelease = new Promise((resolve) => { release = resolve })
    const pending = new Promise((resolve) => { received = resolve })
    const stall = async (route) => {
      received()
      await waitForRelease
      await route.continue()
    }
    await anna.route('**/api/rooms/orbit/changes', stall)
    await block(anna, 'Спільна версія').getByRole('button', { name: 'Редагувати' }).click()
    await block(oleh, 'Спільна версія').getByRole('button', { name: 'Редагувати' }).click()
    await anna.locator('textarea').fill('Чернетка Анни')
    await pending
    await oleh.locator('textarea').fill('Версія Олега')
    await expect(oleh.getByText('Документ збережено')).toBeVisible()
    release()
    await expect(anna.getByText('Обидва варіанти збережено', { exact: false })).toBeVisible()
    await expect(anna.locator('textarea')).toHaveValue('Чернетка Анни')
    await anna.getByText('Поточний Markdown на сервері').click()
    await expect(anna.locator('.conflict pre')).toHaveText('Версія Олега')
    await anna.unroute('**/api/rooms/orbit/changes', stall)

    await anna.reload()
    await expect(anna.getByRole('button', { name: 'Зберегти мою чернетку' })).toBeVisible()
    await anna.getByRole('button', { name: 'Зберегти мою чернетку' }).click()
    await expect(oleh.locator('textarea')).toHaveValue('Чернетка Анни')
    await expect(anna.getByText('Документ збережено')).toBeVisible()

    await other.setOffline(true)
    await anna.locator('.doc-block').nth(1).getByRole('button', { name: 'Редагувати' }).click()
    await anna.locator('textarea').fill('Зміна під час відключення')
    await expect(anna.getByText('Документ збережено')).toBeVisible()
    await other.setOffline(false)
    await expect(oleh.locator('textarea')).toHaveValue('Зміна під час відключення')
    await oleh.close()
    const reopened = await other.newPage()
    await reopened.goto('/')
    await expect(reopened.locator('.doc-block').nth(1)).toContainText('Зміна під час відключення')
  } finally {
    await other.close()
  }
})

test('tenant denial, synchronized plan flags and actual shared Canvas pixels', async ({ page: anna, browser, baseURL }) => {
  const other = await browser.newContext({ baseURL })
  const third = await browser.newContext({ baseURL })
  const oleh = await other.newPage()
  const iryna = await third.newPage()
  try {
    await Promise.all([
      signIn(anna, 'anna', 'orbit-anna'), signIn(oleh, 'oleh', 'orbit-oleh'), signIn(iryna, 'iryna', 'harbor-iryna'),
    ])
    expect((await iryna.request.get('/api/rooms/orbit')).status()).toBe(403)
    await expect(iryna.getByText('Ідеї команди «Гавань»')).toBeVisible()
    await Promise.all([anna.getByRole('button', { name: 'Дошка', exact: true }).click(), oleh.getByRole('button', { name: 'Дошка', exact: true }).click()])
    await expect(oleh.getByText('Дошка доступна в Premium')).toBeVisible()
    await expect(oleh.getByRole('button', { name: 'Увімкнути Premium' })).toHaveCount(0)
    await anna.getByRole('button', { name: 'Увімкнути Premium' }).click()
    const canvas = oleh.locator('canvas')
    await expect(canvas).toBeVisible()

    await oleh.bringToFront()
    await canvas.scrollIntoViewIfNeeded()
    const canvasBox = await canvas.boundingBox()
    await oleh.getByRole('button', { name: 'Стрілка', exact: true }).click()
    const drawingRequest = oleh.waitForResponse((response) => response.url().endsWith('/api/rooms/orbit/changes'))
    await oleh.mouse.move(canvasBox.x + canvasBox.width * 0.2, canvasBox.y + canvasBox.height * 0.3)
    await oleh.mouse.down()
    await oleh.mouse.move(canvasBox.x + canvasBox.width * 0.7, canvasBox.y + canvasBox.height * 0.3, { steps: 10 })
    await oleh.mouse.up()
    expect((await drawingRequest).status()).toBe(200)
    await expect(anna.getByTestId('shape-count')).toHaveText('1')
    await expect(anna.getByText('Олег малює на дошці')).toBeVisible()
    const pixel = () => anna.locator('canvas').evaluate((element) => element.getContext('2d').getImageData(400, 162, 1, 17).data.some(Boolean))
    await expect.poll(pixel).toBe(true)

    await anna.getByRole('button', { name: 'Повернути Basic' }).click()
    await expect(oleh.getByText('Дошка доступна в Premium')).toBeVisible()
    await expect(oleh.locator('canvas')).toHaveCount(0)
    await anna.getByRole('button', { name: 'Увімкнути Premium' }).click()
    await anna.reload()
    await anna.getByRole('button', { name: 'Дошка', exact: true }).click()
    await expect(anna.getByTestId('shape-count')).toHaveText('1')
    await expect.poll(pixel).toBe(true)
    await oleh.getByRole('button', { name: 'Видалити останню мою фігуру' }).click()
    await expect(anna.getByTestId('shape-count')).toHaveText('0')
  } finally {
    await other.close()
    await third.close()
  }
})
