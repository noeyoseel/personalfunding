/**
 * 제품 검증 개선 1회차(D-09 ~ D-12) 재검증 증거 촬영 · 잘못된 입력 탐색 (가디언, 2026-12-12)
 * 실행: cd e2e && E2E_ITER=3 npx playwright test -c playwright.explore.config.ts
 * 본 시험(tests/scenarios.spec.ts)과 상태를 공유하지 않도록 폴더를 나눔. 시드 적재 직후 실행 전제
 * 결과: .temp/iter-<E2E_ITER>/explore.jsonl (판정 근거), 스크린샷 x3-*.png
 */
import { test, expect, type Page, type BrowserContext, type Request } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import {
  GW, TOKENS, SHOT_DIR, fundingId, memberId, apiLogin, injectLogin, authHeader, tokenOf, inspect, sql,
  watchFriendResponses, FORBIDDEN_KEYS,
} from '../tests/helpers';

const LOG = path.join(SHOT_DIR, 'explore.jsonl');
const log = (o: Record<string, unknown>) => fs.appendFileSync(LOG, JSON.stringify(o) + '\n');
const shot = (page: Page, name: string) => page.screenshot({ path: path.join(SHOT_DIR, `x3-${name}.png`), fullPage: false });
const shotFull = (page: Page, name: string) => page.screenshot({ path: path.join(SHOT_DIR, `x3-${name}.png`), fullPage: true });

async function stubExternal(context: BrowserContext) {
  await context.route(/^https:\/\/(example\.com|shop\.example\.com|qr\.kakaopay\.com|toss\.me)\//i, (r) =>
    r.fulfill({ status: 200, contentType: 'text/html', body: '<html><body><h1 id="remit-app">송금 앱(시험용 대역)</h1></body></html>' }),
  );
}
test.beforeEach(async ({ context }) => { await stubExternal(context); });

async function friendCtx(browser: import('@playwright/test').Browser) {
  const ctx = await browser.newContext({ viewport: { width: 375, height: 812 }, locale: 'ko-KR', timezoneId: 'Asia/Seoul' });
  await stubExternal(ctx);
  return { ctx, page: await ctx.newPage() };
}

/** 친구 화면 글자에서 원 · % 를 찾아 줄 단위로 돌려줌(판정은 문서에서) */
async function moneyLines(page: Page) {
  const text = await page.evaluate(() => document.body.innerText);
  return text.split('\n').map((s) => s.trim()).filter((s) => /원|%|[0-9],[0-9]{3}/.test(s));
}

// ======================================================================================
test.describe('A. 화면 촬영 (375px)', () => {
  test('A1 로그인 동의 줄', async ({ page }) => {
    await page.goto('/');
    const line = page.getByText(/시작하면 이용약관.*개인정보 처리방침.*동의하게 돼요/);
    await expect(line).toBeVisible();
    const box = await line.boundingBox();
    const links = await line.locator('a').count();
    log({ id: 'A1', text: await line.innerText(), links, box });
    await shot(page, '01-login-consent');
  });

  test('A2 메뉴 열림 · 내 펀딩 기록(108) · 탈퇴 확인 창', async ({ page, request }) => {
    const r = await injectLogin(page, request, 108);
    log({ id: 'A2-login', nextRoute: r.nextRoute, fundingId: r.fundingId ?? null });
    await page.goto('/start');
    const menuBtn = page.getByRole('button', { name: '메뉴' });
    await expect(menuBtn).toBeVisible();
    log({ id: 'A2-menu-btn', box: await menuBtn.boundingBox() });
    await menuBtn.click();
    const menu = page.getByRole('dialog', { name: '메뉴' });
    await expect(menu).toBeVisible();
    const items = await menu.getByRole('button').allInnerTexts();
    const links = await menu.getByRole('link').allInnerTexts();
    log({ id: 'A2-menu-items', items, links });
    await page.waitForTimeout(800); // 창 올라오는 움직임(0.28s) 끝난 뒤 촬영
    await shot(page, '02-menu-open');
    await menu.getByRole('button', { name: '내 펀딩 기록' }).click();
    await expect(page).toHaveURL(/\/funding\/history$/);
    await expect(page.getByRole('heading', { name: '내 펀딩 기록' })).toBeVisible();
    await page.waitForTimeout(500);
    const cards = await page.getByRole('main').getByRole('button').allInnerTexts().catch(() => []);
    const bodyText = await page.evaluate(() => document.body.innerText);
    log({ id: 'A2-history-108', cards, money: bodyText.split('\n').filter((s) => /원|%/.test(s)) });
    await inspect(page, 'x3-history-108');
    await shotFull(page, '03-history-108');
    // 탈퇴 확인 창(누르지 않음)
    await page.goto('/start');
    await page.getByRole('button', { name: '메뉴' }).click();
    await page.getByRole('dialog', { name: '메뉴' }).getByRole('button', { name: '탈퇴하기' }).click();
    const w = page.getByRole('dialog').filter({ hasText: '탈퇴할까요?' });
    await expect(w).toBeVisible();
    log({ id: 'A2-withdraw', text: await w.innerText() });
    await page.waitForTimeout(800);
    await shot(page, '13-withdraw-dialog');
    await w.getByRole('button', { name: '아니요' }).click();
  });

  test('A3 기록 → 마무리(105, 설문 숨김)', async ({ page, request }) => {
    await injectLogin(page, request, 105);
    await page.goto('/start');
    await page.getByRole('button', { name: '메뉴' }).click();
    await page.getByRole('dialog', { name: '메뉴' }).getByRole('button', { name: '내 펀딩 기록' }).click();
    await expect(page.getByText('받기 마무리함').first()).toBeVisible();
    await shot(page, '04-history-105');
    await page.getByRole('button', { name: /받기 마무리함/ }).first().click();
    await expect(page).toHaveURL(/\/funding\/closed$/);
    await expect(page.getByRole('heading', { name: '받기를 마무리했어요' })).toBeVisible();
    const survey = await page.getByRole('link', { name: /짧은 설문 하기/ }).count();
    const surveyText = await page.getByText('원하는 선물을 받았는지 알려 주세요', { exact: false }).count();
    const hasMenu = await page.getByRole('button', { name: '메뉴' }).count();
    log({ id: 'A3', survey, surveyText, hasMenu, url: page.url() });
    await inspect(page, 'x3-closed-105');
    await shotFull(page, '05-closed-105-no-survey');
  });

  test('A4 받을 곳 기본값 · toss.me · 다른 주소 · 계좌로 바꾸기 (107 새 초안)', async ({ page, request }) => {
    const r = await injectLogin(page, request, 107, { draft: true });
    log({ id: 'A4-draft', fundingId: r.fundingId });
    await page.goto('/new/receiver');
    const radios = page.getByRole('radio');
    await expect(radios.first()).toContainText('계좌번호');
    const checked = await page.getByRole('radio', { name: /계좌번호/ }).getAttribute('aria-checked');
    log({ id: 'A4-default', first: await radios.first().innerText(), second: await radios.nth(1).innerText(), accountChecked: checked });
    await shotFull(page, '06-receiver-default');
    await page.getByRole('radio', { name: /카카오페이 송금 링크/ }).click();
    const linkBox = page.getByRole('textbox', { name: '카카오페이 송금 링크' });
    await linkBox.fill('https://toss.me/wishmoa-guardian');
    await expect(page.getByText(/토스아이디 링크는 2024년 8월에/)).toBeVisible();
    await shot(page, '07-receiver-tossme');
    await linkBox.fill('https://link.example-pay.co.kr/guardian');
    await expect(page.getByText('카카오페이 송금 링크만 쓸 수 있어요. 계좌번호로 등록해 주세요.')).toBeVisible();
    await shot(page, '08-receiver-other-host');
    await page.getByRole('button', { name: '계좌번호로 바꾸기' }).click();
    await expect(page.getByRole('radio', { name: /계좌번호/ })).toHaveAttribute('aria-checked', 'true');
    await shot(page, '09-receiver-switch-account');
  });

  test('A5 카카오페이 저장(101) → 마지막 확인', async ({ page, request }) => {
    await injectLogin(page, request, 101, { draft: true });
    await page.goto('/new/receiver');
    const before = await page.evaluate(() => document.body.innerText);
    log({ id: 'A5-before', saved: before.split('\n').filter((s) => /저장된 받을 곳/.test(s)), checkedLink: await page.getByRole('radio', { name: /카카오페이 송금 링크/ }).getAttribute('aria-checked') });
    await page.getByRole('radio', { name: /카카오페이 송금 링크/ }).click();
    const linkBox = page.getByRole('textbox', { name: '카카오페이 송금 링크' });
    await linkBox.fill('https://qr.kakaopay.com/guardian-iter3');
    const [pop] = await Promise.all([page.waitForEvent('popup'), page.getByRole('link', { name: /직접 열어 보기/ }).click()]);
    await pop.close();
    await page.getByRole('checkbox').check();
    await shot(page, '10-receiver-kakaopay-filled');
    const put = page.waitForResponse((res) => res.url().endsWith('/receiver') && res.request().method() === 'PUT');
    await page.getByRole('button', { name: '다음' }).click();
    const res = await put;
    log({ id: 'A5-put', status: res.status() });
    await expect(page).toHaveURL(/\/new\/rules$/);
    await page.goto('/new/receiver');
    await page.waitForTimeout(500);
    await shot(page, '10b-receiver-kakaopay-saved');
    await page.goto('/new/review');
    await expect(page.getByText(/카카오페이 송금 링크 \(확인함\)/)).toBeVisible();
    const t = await page.evaluate(() => document.body.innerText);
    log({ id: 'A5-review', lines: t.split('\n').filter((s) => /받을 곳|송금|계좌/.test(s)) });
    await inspect(page, 'x3-review');
    await shotFull(page, '11-review');
  });

  test('A6 멈춤 화면 문구(106)', async ({ page, request }) => {
    const r = await injectLogin(page, request, 106);
    log({ id: 'A6-login', nextRoute: r.nextRoute, fundingId: r.fundingId ?? null });
    if (!r.fundingId) await page.evaluate((id) => localStorage.setItem('wishmoa.owner', JSON.stringify({ nickname: '지안', fundingId: id })), fundingId(106));
    await page.goto('/funding');
    await expect(page.getByText('운영자가 확인하는 중이에요.', { exact: false })).toBeVisible();
    const t = await page.evaluate(() => document.body.innerText);
    log({ id: 'A6', hasOldPhrase: /아래 안내줄로/.test(t), hasMenuPhrase: /메뉴의 '문의하기'/.test(t), lines: t.split('\n').filter((s) => /멈|운영자|문의/.test(s)) });
    await shot(page, '12-paused-106');
  });

  test('A7 친구 상태 화면(설문 링크 없음) · 금액 노출 0', async ({ browser }) => {
    const results: Record<string, unknown>[] = [];
    // 끝난 펀딩(105) 친구 화면
    {
      const { ctx, page } = await friendCtx(browser);
      const bodies = watchFriendResponses(page);
      await page.goto(`/i/${TOKENS['105']}`);
      await page.waitForLoadState('networkidle');
      const survey = await page.getByRole('link', { name: /설문/ }).count();
      const surveyText = await page.getByText('설문', { exact: false }).count();
      const shortAnswer = await page.getByText('주소 미정').count();
      results.push({ screen: 'friend-105-ended', url: page.url(), survey, surveyText, shortAnswer, money: await moneyLines(page), forbiddenKeys: bodies.filter((b) => FORBIDDEN_KEYS.test(b.body)).map((b) => b.url) });
      await inspect(page, 'x3-friend-status-105');
      await shotFull(page, '14-friend-status-105');
      await ctx.close();
    }
    // 진행 중(102) 친구 전체 화면: 초대 → 금액 → 보내기 전 → (보냈어요) → 상태
    {
      const { ctx, page } = await friendCtx(browser);
      const bodies = watchFriendResponses(page);
      await page.goto(`/i/${TOKENS['102']}`);
      await expect(page.getByRole('heading', { name: '미니 블렌더' })).toBeVisible();
      results.push({ screen: 'friend-102-invite', money: await moneyLines(page) });
      await shot(page, '15-friend-invite-102');
      await page.getByRole('button', { name: '보태기' }).click();
      await page.waitForURL(/\/invite\/amount$/);
      results.push({ screen: 'friend-102-amount', money: await moneyLines(page) });
      await shotFull(page, '16-friend-amount-102');
      await page.getByRole('radio').first().click();
      await page.getByRole('button', { name: /보태기$/ }).click();
      const confirm = page.getByRole('dialog');
      if (await confirm.isVisible().catch(() => false)) await confirm.getByRole('button', { name: '맞아요' }).click();
      await page.waitForURL(/\/invite\/send$/);
      await expect(page.getByRole("button", { name: /보냈으면 알려|보내기/ }).first()).toBeVisible({ timeout: 15000 });
      results.push({ screen: 'friend-102-send', money: await moneyLines(page), sendBtn: await page.getByRole('button', { name: /보내기/ }).allInnerTexts() });
      await shotFull(page, '17-friend-send-102');
      results.push({ screen: 'friend-102-bodies', count: bodies.length, forbiddenKeys: bodies.filter((b) => FORBIDDEN_KEYS.test(b.body)).map((b) => b.url) });
      await ctx.close();
    }
    // 끝난 펀딩(103 · 104) 친구 화면
    for (const no of ['103', '104']) {
      const { ctx, page } = await friendCtx(browser);
      const bodies = watchFriendResponses(page);
      await page.goto(`/i/${TOKENS[no]}`);
      await page.waitForLoadState('networkidle');
      results.push({ screen: `friend-${no}`, url: page.url(), survey: await page.getByRole('link', { name: /설문/ }).count(), money: await moneyLines(page), forbiddenKeys: bodies.filter((b) => FORBIDDEN_KEYS.test(b.body)).map((b) => b.url) });
      await shotFull(page, `18-friend-status-${no}`);
      await ctx.close();
    }
    for (const r of results) log({ id: 'A7', ...r });
  });
});

// ======================================================================================
test.describe('B. 잘못된 입력 탐색', () => {
  const LINK_CASES: { key: string; value: string }[] = [
    { key: 'L01 앞뒤 공백', value: '   https://qr.kakaopay.com/guardian-sp   ' },
    { key: 'L02 대문자 호스트', value: 'https://QR.KAKAOPAY.COM/guardian-up' },
    { key: 'L03 끝 점', value: 'https://qr.kakaopay.com./guardian-dot' },
    { key: 'L04 사용자정보', value: 'https://guardian@qr.kakaopay.com/x' },
    { key: 'L05 포트 443', value: 'https://qr.kakaopay.com:443/x' },
    { key: 'L06 빈 포트', value: 'https://qr.kakaopay.com:/x' },
    { key: 'L07 http', value: 'http://qr.kakaopay.com/x' },
    { key: 'L08 긴 주소 2100자', value: 'https://qr.kakaopay.com/' + 'a'.repeat(2100 - 24) },
    { key: 'L09 2048자 경계', value: 'https://qr.kakaopay.com/' + 'b'.repeat(2048 - 24) },
    { key: 'L10 역슬래시 위장', value: 'https://qr.kakaopay.com\\@evil.example.net/x' },
    { key: 'L11 전각 점', value: 'https://qr．kakaopay．com/x' },
    { key: 'L12 하위 도메인 위장', value: 'https://qr.kakaopay.com.evil.com/x' },
    { key: 'L13 javascript', value: 'javascript:alert(1)' },
    { key: 'L14 탭 포함', value: 'https://qr.kakaopay.com/a\tb' },
    { key: 'L15 프래그먼트 @', value: 'https://qr.kakaopay.com/#@evil.com' },
  ];

  test('B1 링크 칸 화면 미리 검사 + 서버 판정 비교 (107 초안)', async ({ page, request }) => {
    const r = await injectLogin(page, request, 107, { draft: true });
    const tok = await tokenOf(page);
    for (const c of LINK_CASES) {
      await page.goto('/new/receiver');
      await page.getByRole('radio', { name: /카카오페이 송금 링크/ }).click();
      const linkBox = page.getByRole('textbox', { name: '카카오페이 송금 링크' });
      await linkBox.fill(c.value);
      await page.waitForTimeout(150);
      const actual = await linkBox.inputValue();
      const errs = await page.locator('.error').allInnerTexts();
      const openLink = page.getByRole('link', { name: /직접 열어 보기/ });
      const openable = (await openLink.count()) > 0;
      const href = openable ? await openLink.getAttribute('href') : null;
      // 화면 흐름으로 저장 시도(열기 가능할 때만)
      let uiSave: Record<string, unknown> = { tried: false };
      if (openable) {
        const pop = await Promise.all([page.waitForEvent('popup', { timeout: 5000 }), openLink.click()]).then(([p]) => p).catch(() => null);
        const popupUrl = pop ? pop.url() : null;
        if (pop) await pop.close();
        const cb = page.getByRole('checkbox');
        if (await cb.isEnabled()) await cb.check();
        const putP = page.waitForResponse((res) => res.url().endsWith('/receiver') && res.request().method() === 'PUT', { timeout: 5000 }).catch(() => null);
        await page.getByRole('button', { name: '다음' }).click();
        const put = await putP;
        await page.waitForTimeout(300);
        let reqBody = '';
        if (put) { try { reqBody = put.request().postData() ?? ''; } catch { /* */ } }
        uiSave = {
          tried: true, popupUrl, putStatus: put ? put.status() : null, putCode: put && put.status() >= 400 ? (await put.json()).code : null,
          sentLink: reqBody ? JSON.parse(reqBody).transferLink : null, urlAfter: new URL(page.url()).pathname,
          errsAfter: await page.locator('.error').allInnerTexts(),
        };
      }
      // 서버 직접(화면 우회)
      const api = await request.put(`${GW}/api/v1/fundings/${r.fundingId}/receiver`, { headers: authHeader(tok), data: { type: 'TRANSFER_LINK', transferLink: c.value, ownerConfirmed: true } });
      const apiBody = await api.text();
      log({ id: 'B1', key: c.key, inputLen: c.value.length, actualLen: actual.length, actualHead: actual.slice(0, 60), errs, openable, href: href?.slice(0, 60) ?? null, uiSave, api: { status: api.status(), body: apiBody.slice(0, 160) } });
      if (['L02 대문자 호스트', 'L03 끝 점', 'L06 빈 포트', 'L10 역슬래시 위장', 'L11 전각 점'].includes(c.key)) await shot(page, `20-link-${c.key.split(' ')[0]}`);
    }
    // 저장된 값이 대문자 · 공백 그대로인지 확인(복호화는 못 하므로 화면 가림값만)
    const mine = await (await request.get(`${GW}/api/v1/fundings/${r.fundingId}`, { headers: authHeader(tok) })).json();
    log({ id: 'B1-final', receiver: mine.receiver });
  });

  test('B2 붙여넣기 줄바꿈', async ({ page, request, context }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await injectLogin(page, request, 107, { draft: true });
    await page.goto('/new/receiver');
    await page.getByRole('radio', { name: /카카오페이 송금 링크/ }).click();
    const linkBox = page.getByRole('textbox', { name: '카카오페이 송금 링크' });
    const out: Record<string, unknown>[] = [];
    for (const [k, v] of [
      ['P1 끝 줄바꿈', 'https://qr.kakaopay.com/guardian-nl\n'],
      ['P2 가운데 줄바꿈', 'https://qr.kakaopay.com/guar\ndian'],
      ['P3 앞 줄바꿈 + CRLF', '\r\nhttps://qr.kakaopay.com/guardian-crlf\r\n'],
      ['P4 안내문 + 링크(카카오페이 공유 문구 흉내)', '카카오페이로 송금받기\nhttps://qr.kakaopay.com/guardian-msg'],
    ] as const) {
      await linkBox.fill('');
      await linkBox.focus();
      await page.evaluate((t) => navigator.clipboard.writeText(t), v);
      await page.keyboard.press('Control+V');
      await page.waitForTimeout(150);
      const actual = await linkBox.inputValue();
      const errs = await page.locator('.error').allInnerTexts();
      const openable = (await page.getByRole('link', { name: /직접 열어 보기/ }).count()) > 0;
      out.push({ key: k, actual, errs, openable });
      if (k.startsWith('P4')) await shot(page, '21-paste-message');
    }
    for (const o of out) log({ id: 'B2', ...o });
  });

  test('B3 기록 화면 로그인 없이 직접 접근', async ({ browser }) => {
    const { ctx, page } = await friendCtx(browser);
    const calls: string[] = [];
    page.on('request', (q: Request) => { if (q.url().includes('/api/v1/fundings')) calls.push(`${q.method()} ${q.url()}`); });
    await page.goto('/funding/history');
    await page.waitForTimeout(1500);
    const t = await page.evaluate(() => document.body.innerText);
    log({ id: 'B3', url: page.url(), calls, heading: t.split('\n').slice(0, 4) });
    await shot(page, '22-history-no-login');
    // 만료 · 가짜 토큰
    await page.evaluate(() => { localStorage.setItem('wishmoa.token', 'eyJhbGciOiJIUzI1NiJ9.e30.fake'); localStorage.setItem('wishmoa.owner', JSON.stringify({ nickname: 'x', fundingId: null })); });
    const resP = page.waitForResponse((res) => /\/api\/v1\/fundings$/.test(new URL(res.url()).pathname), { timeout: 8000 }).catch(() => null);
    await page.goto('/funding/history');
    const res = await resP;
    await page.waitForTimeout(1500);
    log({ id: 'B3-fake-token', status: res ? res.status() : null, url: page.url(), token: await page.evaluate(() => localStorage.getItem('wishmoa.token')) });
    await shot(page, '23-history-fake-token');
    await ctx.close();
  });

  test('B4 API: 머리글 위조 · 남의 기록 · 가짜 토큰', async ({ request }) => {
    const noAuth = await request.get(`${GW}/api/v1/fundings`);
    const spoof = await request.get(`${GW}/api/v1/fundings`, { headers: { 'X-Member-Id': memberId(108) } });
    const fake = await request.get(`${GW}/api/v1/fundings`, { headers: { Authorization: 'Bearer abc.def.ghi' } });
    const t101 = (await apiLogin(request, 101)).accessToken;
    const mix = await request.get(`${GW}/api/v1/fundings`, { headers: { ...authHeader(t101), 'X-Member-Id': memberId(108) } });
    const mixBody = await mix.json();
    const t108 = (await apiLogin(request, 108)).accessToken;
    const own = await request.get(`${GW}/api/v1/fundings`, { headers: authHeader(t108) });
    const ownBody = await own.json();
    const directSpoof = await request.get(`http://127.0.0.1:8082/api/v1/fundings`, { headers: { 'X-Member-Id': memberId(108) } });
    log({
      id: 'B4',
      noAuth: noAuth.status(), spoof: spoof.status(), spoofBody: (await spoof.text()).slice(0, 120), fake: fake.status(),
      mix: { status: mix.status(), ids: mixBody.items?.map((i: { fundingId: string }) => i.fundingId) },
      own108: { status: own.status(), cache: own.headers()['cache-control'], items: ownBody.items, forbidden: FORBIDDEN_KEYS.test(JSON.stringify(ownBody)) },
      directFundingPort: directSpoof.status(),
    });
    // 메서드 장난
    const del = await request.delete(`${GW}/api/v1/fundings`, { headers: authHeader(t108) });
    const patch = await request.patch(`${GW}/api/v1/fundings`, { headers: authHeader(t108), data: {} });
    log({ id: 'B4-methods', del: del.status(), delBody: (await del.text()).slice(0, 120), patch: patch.status() });
  });

  test('B5 남의 펀딩 ID 로 기록 카드 경로 접근(108 로그인, 102 · 105 ID 주입)', async ({ page, request }) => {
    await injectLogin(page, request, 108);
    const out: Record<string, unknown>[] = [];
    for (const [victim, path_] of [[102, '/funding'], [105, '/funding/closed'], [105, '/funding/card'], [103, '/funding/invite']] as const) {
      await page.evaluate((id) => localStorage.setItem('wishmoa.owner', JSON.stringify({ nickname: '태오', fundingId: id })), fundingId(victim));
      const statuses: string[] = [];
      const h = (res: import('@playwright/test').Response) => { if (res.url().includes(`/api/v1/fundings/${fundingId(victim)}`)) statuses.push(`${res.request().method()} ${res.status()}`); };
      page.on('response', h);
      await page.goto(path_);
      await page.waitForTimeout(2000);
      page.off('response', h);
      const t = await page.evaluate(() => document.body.innerText);
      out.push({ victim, path: path_, url: new URL(page.url()).pathname, statuses, leak: /미니 블렌더|유나|하린/.test(t), head: t.split('\n').filter(Boolean).slice(0, 5) });
      await shot(page, `24-foreign-${victim}-${path_.replace(/\//g, '_')}`);
    }
    // URL 조작: 기록 화면에 쿼리로 다른 ID
    await page.goto(`/funding/history?fundingId=${fundingId(102)}`);
    await page.waitForTimeout(1000);
    out.push({ victim: 'query', url: page.url(), leak: /미니 블렌더/.test(await page.evaluate(() => document.body.innerText)) });
    for (const o of out) log({ id: 'B5', ...o });
  });

  test('B6 탈퇴 창 열고 닫기 반복(108, 실제 탈퇴 안 함)', async ({ page, request }) => {
    await injectLogin(page, request, 108);
    let deletes = 0;
    page.on('request', (q) => { if (q.method() === 'DELETE' && q.url().includes('/members/me')) deletes++; });
    await page.goto('/start');
    const menuBtn = page.getByRole('button', { name: '메뉴' });
    const steps: Record<string, unknown>[] = [];
    for (let i = 0; i < 6; i++) {
      await menuBtn.click();
      const menu = page.getByRole('dialog', { name: '메뉴' });
      await expect(menu).toBeVisible();
      await menu.getByRole('button', { name: '탈퇴하기' }).click();
      const w = page.getByRole('dialog').filter({ hasText: '탈퇴할까요?' });
      await expect(w).toBeVisible();
      const how = ['아니요', 'Escape', '바깥 누름'][i % 3];
      if (how === '아니요') await w.getByRole('button', { name: '아니요' }).click();
      else if (how === 'Escape') await page.keyboard.press('Escape');
      else await page.mouse.click(187, 40);
      await page.waitForTimeout(300);
      const dialogs = await page.getByRole('dialog').count();
      const focused = await page.evaluate(() => { const a = document.activeElement as HTMLElement | null; return a ? `${a.tagName} ${a.getAttribute('aria-label') ?? a.innerText?.slice(0, 20)}` : null; });
      const scrollLock = await page.evaluate(() => getComputedStyle(document.body).overflow);
      steps.push({ i, how, dialogsAfter: dialogs, focused, scrollLock, url: new URL(page.url()).pathname });
      if (dialogs > 0) await page.keyboard.press('Escape');
    }
    // 메뉴 창 자체 열고 닫기 반복
    for (let i = 0; i < 4; i++) { await menuBtn.click(); await page.keyboard.press('Escape'); }
    const dialogsEnd = await page.getByRole('dialog').count();
    const token = await tokenOf(page);
    log({ id: 'B6', steps, deletes, dialogsEnd, tokenKept: token.length > 0, memberRow: sql(`select count(*) from member.member where member_id='${memberId(108)}'`) });
    await shot(page, '25-withdraw-repeat-end');
  });

  test('B7 탈퇴 확정 빠른 두 번 누름(107, 시드로 복구)', async ({ page, request }) => {
    await injectLogin(page, request, 107);
    const deletes: number[] = [];
    page.on('response', (res) => { if (res.request().method() === 'DELETE' && res.url().includes('/members/me')) deletes.push(res.status()); });
    await page.goto('/start');
    await page.getByRole('button', { name: '메뉴' }).click();
    await page.getByRole('dialog', { name: '메뉴' }).getByRole('button', { name: '탈퇴하기' }).click();
    const w = page.getByRole('dialog').filter({ hasText: '탈퇴할까요?' });
    await w.getByRole('button', { name: '탈퇴하기' }).dblclick();
    await page.waitForTimeout(2500);
    log({ id: 'B7', deletes, url: new URL(page.url()).pathname, token: await tokenOf(page), memberRow: sql(`select count(*) from member.member where member_id='${memberId(107)}'`) });
    await shot(page, '26-withdraw-double');
    // 탈퇴 뒤 뒤로 가기 → 기록 화면
    await page.goto('/funding/history');
    await page.waitForTimeout(1000);
    log({ id: 'B7-after', url: new URL(page.url()).pathname });
  });
});

// ======================================================================================
test.describe('C. 추가 확인', () => {
  test('C1 붙여넣기 공백 변환 뒤 열기 · 다음 누름 결과', async ({ page, request, context }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await injectLogin(page, request, 107, { draft: true });
    for (const [k, v] of [
      ['P2 가운데 줄바꿈', 'https://qr.kakaopay.com/guar\ndian'],
      ['P4 안내문 + 링크', '카카오페이로 송금받기\nhttps://qr.kakaopay.com/guardian-msg'],
    ] as const) {
      await page.goto('/new/receiver');
      await page.getByRole('radio', { name: /카카오페이 송금 링크/ }).click();
      const linkBox = page.getByRole('textbox', { name: '카카오페이 송금 링크' });
      await linkBox.focus();
      await page.evaluate((t) => navigator.clipboard.writeText(t), v);
      await page.keyboard.press('Control+V');
      let popup = false;
      page.once('popup', () => { popup = true; });
      await page.getByRole('link', { name: /직접 열어 보기/ }).click();
      await page.waitForTimeout(500);
      const errs = await page.locator('.error').allInnerTexts();
      const cbEnabled = await page.getByRole('checkbox').isEnabled();
      log({ id: 'C1', key: k, value: await linkBox.inputValue(), popup, errs, cbEnabled });
      if (k.startsWith('P4')) await shot(page, '21b-paste-message-open');
    }
  });

  test('C2 탈퇴 창 바깥 누른 뒤 Tab 포커스 위치', async ({ page, request }) => {
    await injectLogin(page, request, 108);
    await page.goto('/start');
    await page.getByRole('button', { name: '메뉴' }).click();
    await page.getByRole('dialog', { name: '메뉴' }).getByRole('button', { name: '탈퇴하기' }).click();
    await page.mouse.click(187, 40);
    const seq: string[] = [];
    for (let i = 0; i < 4; i++) {
      await page.keyboard.press('Tab');
      seq.push(await page.evaluate(() => {
        const a = document.activeElement as HTMLElement | null;
        if (!a) return 'null';
        const inDialog = !!a.closest('[role="dialog"]');
        return `${a.tagName}:${a.getAttribute('aria-label') ?? a.innerText?.slice(0, 12)}:${inDialog ? '창 안' : '창 밖'}`;
      }));
    }
    log({ id: 'C2', seq });
    await shot(page, '27-withdraw-outside-tab');
    await page.keyboard.press('Escape');
  });

  test('C3 친구 보내기 전 단추 이름(102 시드 링크)', async ({ browser }) => {
    const { ctx, page } = await friendCtx(browser);
    await page.goto(`/i/${TOKENS['102']}`);
    await page.getByRole('button', { name: '보태기' }).click();
    await page.getByRole('radio').first().click();
    await page.getByRole('button', { name: /보태기$/ }).click();
    const confirm = page.getByRole('dialog');
    if (await confirm.isVisible().catch(() => false)) await confirm.getByRole('button', { name: '맞아요' }).click();
    await page.waitForURL(/\/invite\/send$/);
    await expect(page.getByRole("button", { name: /보냈으면 알려|보내기/ }).first()).toBeVisible({ timeout: 15000 });
    const buttons = await page.getByRole('button').allInnerTexts();
    const links = await page.getByRole('link').allInnerTexts();
    log({ id: 'C3', buttons, links, text: (await page.evaluate(() => document.body.innerText)).split('\n').filter(Boolean) });
    await ctx.close();
  });
});

test.describe('D. 메뉴 창 겹침 확인', () => {
  test('D1 메뉴 창 위에 아래 막대 단추가 겹치는지(애니메이션 끝난 뒤)', async ({ page, request }) => {
    const out: Record<string, unknown>[] = [];
    for (const [no, route] of [[108, '/start'], [105, '/funding/closed'], [106, '/funding']] as const) {
      const r = await injectLogin(page, request, no);
      if (no === 105) await page.evaluate((id) => localStorage.setItem('wishmoa.owner', JSON.stringify({ nickname: '유나', fundingId: id })), fundingId(105));
      await page.goto(route);
      await page.getByRole('button', { name: '메뉴' }).click();
      const menu = page.getByRole('dialog', { name: '메뉴' });
      await expect(menu).toBeVisible();
      await page.waitForTimeout(1200);
      const probe = await page.evaluate(() => {
        const dlg = document.querySelector('[role="dialog"]') as HTMLElement;
        const panel = dlg.querySelector('.sheet') as HTMLElement;
        const pr = panel.getBoundingClientRect();
        const dr = dlg.getBoundingClientRect();
        const pts: Record<string, string> = {};
        for (const y of [pr.top + 60, pr.top + 120, pr.bottom - 40, pr.bottom - 10, 790]) {
          const el = document.elementFromPoint(187, y) as HTMLElement | null;
          pts[`y${Math.round(y)}`] = el ? `${el.tagName}.${(el.className || '').toString().slice(0, 30)}:${(el.innerText || '').slice(0, 14)}:${dlg.contains(el) ? '창 안' : '창 밖'}` : 'null';
        }
        const withdraw = [...dlg.querySelectorAll('button')].find((b) => b.textContent?.includes('탈퇴하기')) as HTMLElement;
        const wr = withdraw.getBoundingClientRect();
        const hitW = document.elementFromPoint(wr.left + wr.width / 2, wr.top + wr.height / 2) as HTMLElement | null;
        return { dialogRect: [dr.top, dr.bottom], panelRect: [pr.top, pr.bottom], viewport: innerHeight, pts, withdrawHit: hitW ? `${hitW.tagName}:${(hitW.innerText || '').slice(0, 14)}:${dlg.contains(hitW) ? '창 안' : '창 밖'}` : 'null' };
      });
      out.push({ no, route, nextRoute: r.nextRoute, ...probe });
      await shot(page, `28-menu-overlap-${no}`);
      await page.keyboard.press('Escape');
    }
    for (const o of out) log({ id: 'D1', ...o });
  });
});

test.describe('E. 기록에서 고른 끝난 펀딩이 초안으로 착각되지 않음(명세 2.3 주의)', () => {
  test('E1 105 기록 → 마무리 → 시작 화면 "선물 올리러 가기"', async ({ page, request }) => {
    await injectLogin(page, request, 105);
    await page.goto('/funding/history');
    await page.getByRole('button', { name: /받기 마무리함/ }).first().click();
    await expect(page).toHaveURL(/\/funding\/closed$/);
    const stored = await page.evaluate(() => localStorage.getItem('wishmoa.owner'));
    const calls: string[] = [];
    page.on('response', (res) => { if (/\/api\/v1\/fundings/.test(res.url())) calls.push(`${res.request().method()} ${new URL(res.url()).pathname} ${res.status()}`); });
    await page.goto('/start');
    await page.getByRole('button', { name: /선물 올리러 가기/ }).click();
    await page.waitForTimeout(2000);
    const errs = await page.locator('.error, [role="alert"]').allInnerTexts();
    log({ id: 'E1', stored, calls, url: new URL(page.url()).pathname, errs });
    await shot(page, '29-start-after-history-105');
  });
});
