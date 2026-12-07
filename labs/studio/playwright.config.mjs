const python = process.env.STUDIO_PYTHON || 'python'
const url = `http://127.0.0.1:${process.env.STUDIO_TEST_PORT || 18101}`

export default {
  testDir: './tests',
  testMatch: '*.spec.mjs',
  timeout: 60000,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: url,
    channel: process.env.STUDIO_BROWSER || (process.platform === 'win32' ? 'msedge' : undefined),
    headless: true,
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: `"${python}" tests/serve.py`,
    url: `${url}/api/health`,
    timeout: 90000,
    reuseExistingServer: false,
  },
}
