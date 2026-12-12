import { defineConfig } from '@playwright/test';

// wishmoa E2E: 모바일 375px 기준, 시험 1개씩 순서대로(시드 데이터를 공유하므로 병렬 금지)
export default defineConfig({
  testDir: './tests',
  outputDir: '../.temp/playwright-output',
  timeout: 90000,
  expect: { timeout: 8000 },
  retries: 0,
  workers: 1,
  fullyParallel: false,
  reporter: [['json', { outputFile: '../.temp/test-results.json' }], ['list']],
  use: {
    baseURL: `http://localhost:${process.env.FRONTEND_PORT || '3000'}`,
    viewport: { width: 375, height: 812 },
    locale: 'ko-KR',
    timezoneId: 'Asia/Seoul',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
    actionTimeout: 10000,
    navigationTimeout: 20000,
  },
  projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
});
