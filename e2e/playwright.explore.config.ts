import { defineConfig } from '@playwright/test';

// 가디언 탐색 시험(explore/): 본 시험과 상태를 나눔. 375px, 1개씩 순서대로
export default defineConfig({
  testDir: './explore',
  outputDir: '../.temp/playwright-output-explore',
  timeout: 120000,
  expect: { timeout: 8000 },
  retries: 0,
  workers: 1,
  fullyParallel: false,
  reporter: [['list']],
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
