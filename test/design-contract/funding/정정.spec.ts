/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-정정.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   GET /api/v1/fundings/{fundingId}/reports, POST /api/v1/fundings/{fundingId}/reports/{reportId}/corrections,
 *   POST /api/v1/fundings/{fundingId}/manual-deposits
 * 변환 규칙: alt · else 분기 = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). Gateway가 JWT 검증 후 넣는 X-Member-Id 헤더를 테스트가 직접 붙임
 * 시험 데이터는 시드 데이터로 준비하고 환경변수로 넘김. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OWNER_MEMBER_ID = process.env.CONTRACT_OWNER_MEMBER_ID || 'contract-owner-member';
const OTHER_MEMBER_ID = process.env.CONTRACT_OTHER_MEMBER_ID || 'contract-other-member';
/** 종료 뒤 7일 안 · "다 받았어요" 전 펀딩 */
const CLOSED_FUNDING_ID = process.env.CONTRACT_CLOSED_FUNDING_ID || '00000000-0000-4000-8000-000000000021';
/** 진행 중(종료 전) 펀딩 */
const OPEN_FUNDING_ID = process.env.CONTRACT_OPEN_FUNDING_ID || '00000000-0000-4000-8000-000000000004';
/** 종료 뒤 7일이 지났거나 "다 받았어요"를 누른 펀딩 */
const CORRECTION_CLOSED_FUNDING_ID =
  process.env.CONTRACT_CORRECTION_CLOSED_FUNDING_ID || '00000000-0000-4000-8000-000000000022';
/** CLOSED_FUNDING_ID 펀딩의 친구 신고 */
const CLOSED_REPORT_ID = process.env.CONTRACT_CLOSED_FUNDING_REPORT_ID || '00000000-0000-4000-8000-0000000000c1';

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

function expectRulesSummary(rules: unknown): void {
  expect(rules).toHaveProperty('shortfallRule');
  expect(rules).toHaveProperty('surplusRule');
}

function expectReportItem(item: unknown): void {
  expect(item).toHaveProperty('reportId');
  expect(item).toHaveProperty('nickname');
  expect(item).toHaveProperty('amount');
  expect(item).toHaveProperty('kind');
  expect(item).toHaveProperty('status');
  expect(item).toHaveProperty('reportedAt');
}

/**
 * 주인공 전용(Gateway 토큰 검증). 정정 가능 조건 = 종료 상태 + 종료 뒤 7일 안 + "다 받았어요" 전.
 * 7일이 지나면 목록은 읽기만 됨. 정정으로 합계가 바뀌어도 종료 상태는 그대로 (FR-22).
 * 개별 금액 · 이름 목록은 이 화면 응답에만 있음 (NFR-10). 주인공 응답이므로 progressPercent 유지.
 */
describe('funding - 종료 후 신고 정정 · 입금 더하기 (내부 시퀀스) UFR-JOIN-110 · 120 · 090', () => {
  describe('1. 이름별 신고 목록 조회', () => {
    const listPath = (fundingId: string): string => `/api/v1/fundings/${fundingId}/reports`;

    it('없음 · 주인공 아님 시 404 FUNDING_NOT_FOUND 반환', async () => {
      const res = await request(BASE_URL)
        .get(listPath(CLOSED_FUNDING_ID))
        .set('X-Member-Id', OTHER_MEMBER_ID)
        .expect(404);

      expectError(res, ['FUNDING_NOT_FOUND']);
    });

    it('종료 전 시 409 FUNDING_NOT_CLOSED 반환', async () => {
      const res = await request(BASE_URL)
        .get(listPath(OPEN_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .expect(409);

      expectError(res, ['FUNDING_NOT_CLOSED']);
    });

    /**
     * 목록: 친구 신고 · 주인공 몫 · 더한 입금, 확인 안 됨 표시를 종류별로 구분.
     * 처리 기준 표시: 합계 < 목표면 "모자랄 때", 넘으면 "남을 때". Cache-Control: no-store.
     */
    it('종료됨 시 종류별 신고 목록 · 합계 · 모인 % · 정정 가능 여부 · 기준과 200 반환 (no-store)', async () => {
      const res = await request(BASE_URL)
        .get(listPath(CLOSED_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .expect(200);

      expect(Array.isArray(res.body.items)).toBe(true);
      const items: unknown[] = res.body.items;
      items.forEach((item) => expectReportItem(item));
      expect(typeof res.body.totalReported).toBe('number');
      expect(typeof res.body.targetAmount).toBe('number');
      expect(typeof res.body.progressPercent).toBe('number');
      expect(typeof res.body.unconfirmedCount).toBe('number');
      expect(typeof res.body.correctable).toBe('boolean');
      expect(res.body).toHaveProperty('correctionUntil');
      expectRulesSummary(res.body.rules);
      expect(res.headers['cache-control']).toContain('no-store');
    });
  });

  /**
   * 요청 모델 검증: 형식 오류 · AMOUNT_FIX 금액 없음 -> 422 VALIDATION_FAILED | INVALID_AMOUNT (라우터 검증, 분기 아님).
   * 정정 이력 종류 "금액 고침" | "확인 안 됨". 합계 = 친구 신고(확인 안 됨 제외) + 주인공 몫 + 더한 입금.
   * 상태는 바꾸지 않음. 측정 기록에 이름 제외.
   */
  describe('2. 금액 바로잡기 · 확인 안 됨', () => {
    const correctionPath = (fundingId: string, reportId: string): string =>
      `/api/v1/fundings/${fundingId}/reports/${reportId}/corrections`;

    it('없음 · 주인공 아님 · 신고 없음 시 404 FUNDING_NOT_FOUND 또는 REPORT_NOT_FOUND 반환', async () => {
      const res = await request(BASE_URL)
        .post(correctionPath(CLOSED_FUNDING_ID, CLOSED_REPORT_ID))
        .set('X-Member-Id', OTHER_MEMBER_ID)
        .send({ type: 'AMOUNT_FIX', amount: 20000 })
        .expect(404);

      expectError(res, ['FUNDING_NOT_FOUND', 'REPORT_NOT_FOUND']);
    });

    it('종료 전 · 정정 기간 끝남 · "다 받았어요" 뒤 시 409 FUNDING_NOT_CLOSED 또는 CORRECTION_CLOSED 반환', async () => {
      const res = await request(BASE_URL)
        .post(correctionPath(CORRECTION_CLOSED_FUNDING_ID, CLOSED_REPORT_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ type: 'UNCONFIRMED' })
        .expect(409);

      expectError(res, ['FUNDING_NOT_CLOSED', 'CORRECTION_CLOSED']);
    });

    it('정정 가능 시 바뀐 신고 · 합계 · 모인 % · 기준과 200 반환', async () => {
      const res = await request(BASE_URL)
        .post(correctionPath(CLOSED_FUNDING_ID, CLOSED_REPORT_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ type: 'AMOUNT_FIX', amount: 20000 })
        .expect(200);

      expectReportItem(res.body.report);
      expect(typeof res.body.totalReported).toBe('number');
      expect(typeof res.body.progressPercent).toBe('number');
      expectRulesSummary(res.body.rules);
    });
  });

  /**
   * 요청 모델 검증(별명 필수, 금액 1원 이상) 실패 시 422 NICKNAME_REQUIRED | INVALID_AMOUNT (라우터 검증, 분기 아님).
   * 신고 추가(종류 "주인공이 더한 입금") + 정정 이력. 합계 · 축하 인원 갱신(더한 입금 포함), 상태는 바꾸지 않음.
   */
  describe('3. 신고 없이 들어온 입금 더하기', () => {
    const depositPath = (fundingId: string): string => `/api/v1/fundings/${fundingId}/manual-deposits`;

    it('없음 · 주인공 아님 시 404 FUNDING_NOT_FOUND 반환', async () => {
      const res = await request(BASE_URL)
        .post(depositPath(CLOSED_FUNDING_ID))
        .set('X-Member-Id', OTHER_MEMBER_ID)
        .send({ nickname: '현우', amount: 30000 })
        .expect(404);

      expectError(res, ['FUNDING_NOT_FOUND']);
    });

    it('종료 전 · 정정 기간 끝남 · "다 받았어요" 뒤 시 409 FUNDING_NOT_CLOSED 또는 CORRECTION_CLOSED 반환', async () => {
      const res = await request(BASE_URL)
        .post(depositPath(OPEN_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ nickname: '현우', amount: 30000 })
        .expect(409);

      expectError(res, ['FUNDING_NOT_CLOSED', 'CORRECTION_CLOSED']);
    });

    /** 목표 초과 시 "남을 때" 기준을 함께 돌려줌 */
    it('정정 가능 시 종류 MANUAL 신고 추가와 합계 · 모인 % · 기준 201 반환', async () => {
      const res = await request(BASE_URL)
        .post(depositPath(CLOSED_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ nickname: '현우', amount: 30000 })
        .expect(201);

      expect(typeof res.body.reportId).toBe('string');
      expect(res.body).toHaveProperty('kind', 'MANUAL');
      expect(typeof res.body.totalReported).toBe('number');
      expect(typeof res.body.progressPercent).toBe('number');
      expectRulesSummary(res.body.rules);
    });
  });
});
