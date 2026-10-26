export default {
  testDir: '.', testMatch: '*.spec.mjs', timeout: 60000, workers: 1,
  outputDir: './results', reporter: 'list',
  use: { baseURL: 'http://localhost:18080', channel: process.env.BROWSER_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined),
         headless: true, screenshot: 'only-on-failure' },
};
