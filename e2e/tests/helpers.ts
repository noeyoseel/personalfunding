import { expect, type APIRequestContext, type BrowserContext, type Page, type Response } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

export const ROOT = path.resolve(__dirname, '../..');
export const SHOT_DIR = path.join(ROOT, '.temp', process.env.E2E_ITER ? 'iter-' + process.env.E2E_ITER : 'iter-1');
export const GW = 'http://localhost:8080';
export const FUNDING = 'http://127.0.0.1:8082';
export const MEMBER = 'http://127.0.0.1:8081';
export const SHARE = 'http://127.0.0.1:8083';
fs.mkdirSync(SHOT_DIR, { recursive: true });

export const memberId = (no: number) => `00000000-0000-0000-0001-000000000${no}`;
export const fundingId = (no: number) => `00000000-0000-0000-0002-000000000${no}`;

/** 시드 초대 토큰(docs/develop/test-data.md 2장) */
export const TOKENS: Record<string, string> = {
  '102': 'wmtest-invite-102-open-0000000001',
  '103': 'wmtest-invite-103-goal-0000000001',
  '104': 'wmtest-invite-104-ended-000000001',
  '105': 'wmtest-invite-105-done-0000000001',
  '106': 'wmtest-invite-106-paused-00000001',
  '109': 'wmtest-invite-109-max-00000000001',
  '110': 'wmtest-invite-110-min-00000000001',
  '111': 'wmtest-invite-111-soon-0000000001',
  '112': 'wmtest-invite-112-late-0000000001',
  '113': 'wmtest-invite-113-withdrawn-0001',
  '114': 'wmtest-invite-114-withdrawn-0002',
};

export function internalToken(): string {
  const raw = fs.readFileSync(path.join(ROOT, '.temp', 'local-secrets.env'), 'utf8');
  const m = raw.match(/^INTERNAL_TOKEN=(.*)$/m);
  if (!m) throw new Error('INTERNAL_TOKEN 없음');
  return m[1].trim();
}

/** DB 질의(읽기 전용 용도). 값은 psql -At 형식 문자열 */
export function sql(query: string): string {
  return execFileSync(
    'docker',
    ['exec', 'personalfunding-postgres-1', 'sh', '-c', 'psql -U $POSTGRES_USER -d $POSTGRES_DB -At -c "$0"', query],
    { encoding: 'utf8' },
  ).trim();
}

// ---- 결과 기록(리포트 작성용) ----
export interface Finding { tc: string; sev: 'Critical' | 'Major' | 'Minor' | 'Info'; owner: string; title: string; detail: string }
export const findings: Finding[] = [];
export function note(tc: string, text: string) {
  fs.appendFileSync(path.join(SHOT_DIR, 'notes.log'), `[${tc}] ${text}\n`);
}

export async function shot(page: Page, name: string) {
  await page.screenshot({ path: path.join(SHOT_DIR, `${name}.png`), fullPage: false });
}

// ---- 화면 공통 점검: 가로 넘침 · 이상 문자열 · axe ----
const seenAxe = new Set<string>();
export const axeResults: { key: string; url: string; violations: { id: string; impact: string; help: string; nodes: number; target: string }[] }[] = [];
export const layoutIssues: { key: string; url: string; scrollWidth: number }[] = [];
export const textIssues: { key: string; url: string; match: string }[] = [];

export async function inspect(page: Page, key: string) {
  await page.waitForLoadState('domcontentloaded');
  const sw = await page.evaluate(() => document.documentElement.scrollWidth);
  const log = (o: object) => fs.appendFileSync(path.join(SHOT_DIR, 'inspect.jsonl'), JSON.stringify(o) + '\n');
  if (sw > 376) { layoutIssues.push({ key, url: page.url(), scrollWidth: sw }); log({ kind: 'layout', key, url: page.url(), scrollWidth: sw }); }
  const text = await page.evaluate(() => document.body.innerText);
  const bad = text.match(/NaN|undefined|Invalid Date|\[object|null원|0시 60|24:[0-9]{2}/);
  if (bad) { textIssues.push({ key, url: page.url(), match: bad[0] }); log({ kind: 'text', key, url: page.url(), match: bad[0] }); }
  if (!seenAxe.has(key)) {
    seenAxe.add(key);
    const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
    log({ kind: 'axe', key, url: page.url(), violations: r.violations.map((v) => ({ id: v.id, impact: v.impact ?? 'n/a', help: v.help, nodes: v.nodes.length, target: String(v.nodes[0]?.target ?? '') })) });
    axeResults.push({
      key,
      url: page.url(),
      violations: r.violations.map((v) => ({
        id: v.id, impact: v.impact ?? 'n/a', help: v.help, nodes: v.nodes.length, target: String(v.nodes[0]?.target ?? ''),
      })),
    });
  }
  return text;
}

// ---- 로그인 ----
/** 화면에서 카카오 대역 로그인(member 값을 바꿔 원하는 시드 계정으로) */
export async function loginUI(page: Page, no: number) {
  await page.route('**/127.0.0.1:8090/oauth/authorize*', (route) => {
    const u = new URL(route.request().url());
    u.searchParams.set('member', `test-kakao-0${no}`);
    return route.continue({ url: u.toString() });
  });
  await page.goto('/');
  await page.getByRole('button', { name: /카카오로 시작하기/ }).click();
  await page.waitForURL(/\/(start|funding)$/, { timeout: 20000 });
}

export async function apiLogin(request: APIRequestContext, no: number) {
  const res = await request.post(`${GW}/api/v1/members/auth/kakao`, {
    data: { code: `local-test-kakao-0${no}`, redirectUri: 'http://localhost:3000/auth/kakao/callback' },
  });
  expect(res.status(), `API 로그인 ${no}`).toBe(200);
  return (await res.json()) as { accessToken: string; nickname: string; fundingId?: string | null; nextRoute: string };
}

/** API로 로그인한 토큰을 브라우저 저장소에 넣음(화면 로그인 대신 쓰는 빠른 경로) */
export async function injectLogin(page: Page, request: APIRequestContext, no: number, opts: { draft?: boolean } = {}) {
  const r = await apiLogin(request, no);
  // 작성 중(DRAFT)은 로그인 응답에 펀딩 번호가 없음 → 화면의 "선물 올리러 가기"와 같이 초안을 불러옴
  if (opts.draft && !r.fundingId) {
    const d = await request.post(`${GW}/api/v1/fundings`, { headers: authHeader(r.accessToken), data: { occasion: 'BIRTHDAY', ownerNickname: r.nickname } });
    r.fundingId = (await d.json()).fundingId;
  }
  await page.goto('/auth/kakao/callback?error=e2e');
  await page.evaluate((v) => {
    localStorage.setItem('wishmoa.token', v.accessToken);
    localStorage.setItem('wishmoa.owner', JSON.stringify({ nickname: v.nickname, fundingId: v.fundingId ?? null }));
  }, r);
  return r;
}

export const authHeader = (token: string) => ({ Authorization: `Bearer ${token}` });
export const internalHeader = () => ({ 'X-Internal-Token': internalToken() });

export async function tokenOf(page: Page): Promise<string> {
  return (await page.evaluate(() => localStorage.getItem('wishmoa.token'))) ?? '';
}

/** 친구(비로그인) 화면에서 오가는 응답 본문을 모아 금지 단어를 찾음 */
export function watchFriendResponses(page: Page) {
  const bodies: { url: string; body: string }[] = [];
  page.on('response', async (res: Response) => {
    const u = res.url();
    if (!u.startsWith(GW) || !/\/(invitations|share\/(previews|invitations))/.test(u)) return;
    try { bodies.push({ url: u.replace(GW, ''), body: await res.text() }); } catch { /* 닫힌 응답 */ }
  });
  return bodies;
}

export const FORBIDDEN_KEYS = /"(targetAmount|price|progressPercent|totalReported|remaining|remainingAmount|goalAmount|perPersonAmount|expectedFriendCount|percent)"/i;

// 1x1 PNG
export const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64',
);

export function isoDateAfter(days: number): string {
  const d = new Date(Date.now() + days * 86400000);
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export async function newFriend(context: BrowserContext) {
  return context.newPage();
}
