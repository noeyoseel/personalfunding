/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-펀딩열기.puml
 * API 명세: docs/design/api/funding-api.yaml (POST /api/v1/fundings/{fundingId}/open)
 * 변환 규칙: alt · else 분기 = it 1개, 중첩 alt = describe, opt · loop = it 1개, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). Gateway가 JWT 검증 후 넣는 X-Member-Id 헤더를 테스트가 직접 붙임
 * 시험 데이터(펀딩 ID 등)는 시드 데이터로 준비하고 환경변수로 넘김. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OWNER_MEMBER_ID = process.env.CONTRACT_OWNER_MEMBER_ID || 'contract-owner-member';
const OTHER_MEMBER_ID = process.env.CONTRACT_OTHER_MEMBER_ID || 'contract-other-member';
/** 작성 중(DRAFT) · 다섯 가지 내용이 모두 있는 펀딩 */
const READY_DRAFT_FUNDING_ID = process.env.CONTRACT_READY_DRAFT_FUNDING_ID || '00000000-0000-4000-8000-000000000001';
/** 작성 중이지만 받을 곳 등 빠진 항목이 있는 펀딩 */
const INCOMPLETE_DRAFT_FUNDING_ID = process.env.CONTRACT_INCOMPLETE_DRAFT_FUNDING_ID || '00000000-0000-4000-8000-000000000002';
/** 같은 회원에게 이미 진행 중 펀딩이 있는 상태의 작성 중 펀딩 */
const BLOCKED_DRAFT_FUNDING_ID = process.env.CONTRACT_BLOCKED_DRAFT_FUNDING_ID || '00000000-0000-4000-8000-000000000003';
/** 이미 진행 중(OPEN)인 펀딩 */
const OPEN_FUNDING_ID = process.env.CONTRACT_OPEN_FUNDING_ID || '00000000-0000-4000-8000-000000000004';

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

function expectOpenResponse(res: HttpResult): void {
  expect(res.body).toHaveProperty('fundingId');
  expect(res.body).toHaveProperty('status', 'OPEN');
  expect(res.body).toHaveProperty('inviteToken');
  expect(res.body).toHaveProperty('inviteUrl');
  expect(res.body).toHaveProperty('grade');
  expect(res.body).toHaveProperty('openedAt');
  expect(typeof res.body.fundingId).toBe('string');
  expect(typeof res.body.inviteToken).toBe('string');
  expect(typeof res.body.inviteUrl).toBe('string');
  expect(['NORMAL', 'HIGH', 'PREMIUM']).toContain(res.body.grade);
  expect(typeof res.body.openedAt).toBe('string');
}

const openPath = (fundingId: string): string => `/api/v1/fundings/${fundingId}/open`;

/**
 * 마지막 확인 화면은 주인공 화면 조회(GET /api/v1/fundings/{fundingId})로 다섯 가지 내용을 받음.
 * "고른 기준은 내가 직접 지켜요" 확인 체크(ruleAcknowledged)가 참이 아니면 열지 않음 (NFR-22 ②).
 * 요청 모델 검증 단계에서 ruleAcknowledged ≠ true 이면 422 {code: RULE_ACK_REQUIRED} (분기 아님, 라우터 검증).
 * 열기 처리는 펀딩 행 잠금 트랜잭션 안에서 수행함.
 */
describe('funding - 펀딩 열기 (내부 시퀀스) UFR-FUND-070 · 090', () => {
  it('주인공 아님 시 404 FUNDING_NOT_FOUND 반환', async () => {
    const res = await request(BASE_URL)
      .post(openPath(READY_DRAFT_FUNDING_ID))
      .set('X-Member-Id', OTHER_MEMBER_ID)
      .send({ ruleAcknowledged: true })
      .expect(404);

    expectError(res, ['FUNDING_NOT_FOUND']);
  });

  it('이미 진행 중(열기를 두 번 누름) 시 기존 열기 결과와 200 반환', async () => {
    const res = await request(BASE_URL)
      .post(openPath(OPEN_FUNDING_ID))
      .set('X-Member-Id', OWNER_MEMBER_ID)
      .set('Idempotency-Key', 'contract-open-repeat-0001')
      .send({ ruleAcknowledged: true })
      .expect(200);

    // 펀딩은 1건만 열리고 기존 초대 토큰을 그대로 돌려줌
    expectOpenResponse(res);
  });

  /**
   * 열기 전 재검사 (FR-03 열기 직전 재검사)
   * - 다섯 가지 내용(선물 · 목표 · 받을 곳 · 처리 기준 · 마감) 모두 있음
   * - 목표 금액 5만 원 이상 · 상한 이하
   * - 마감 시각 > 현재 시각
   * 개설 한도: 회원별 진행 중 1건, 마지막 생일 펀딩 개설 + 365일.
   * DB에 회원별 진행 중 1건 유일 제약을 두 번째 방어선으로 둠 [아키 판단].
   */
  describe('작성 중', () => {
    it('작성 중 시 받을 곳 · 다섯 가지 내용 재검사와 개설 한도 판단을 거쳐 200 · 409 · 422 중 하나 반환', async () => {
      const res = await request(BASE_URL)
        .post(openPath(INCOMPLETE_DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ ruleAcknowledged: true });

      expect([200, 409, 422]).toContain(res.status);
    });

    it('빠진 항목 있음 · 목표 범위 위반 시 422 MISSING_ITEMS 또는 TARGET_OUT_OF_RANGE 반환', async () => {
      const res = await request(BASE_URL)
        .post(openPath(INCOMPLETE_DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ ruleAcknowledged: true })
        .expect(422);

      expectError(res, ['MISSING_ITEMS', 'TARGET_OUT_OF_RANGE']);
      if (res.body.code === 'MISSING_ITEMS') {
        expect(Array.isArray(res.body.missingFields)).toBe(true);
        const fields: unknown[] = res.body.missingFields;
        fields.forEach((field) => {
          expect(['GIFT', 'TARGET', 'RECEIVER', 'RULES', 'DEADLINE']).toContain(field);
        });
      }
    });

    it('진행 중 펀딩 있음 · 1년 안에 이미 엶 · 마감 시각 지남 시 409 상태 오류 반환', async () => {
      const res = await request(BASE_URL)
        .post(openPath(BLOCKED_DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ ruleAcknowledged: true })
        .expect(409);

      expectError(res, ['ACTIVE_FUNDING_EXISTS', 'YEARLY_LIMIT', 'DEADLINE_PASSED']);
    });

    /**
     * 초대 토큰은 무작위 128비트 이상. 펀딩 등급(일반 · 고액 · 프리미엄) 계산 후 상태 "진행 중"으로 저장.
     * 측정 기록(개설 시각, 목표 금액, 등급) 추가 후 커밋. 초대 링크는 noindex 대상.
     */
    it('열 수 있음 시 상태 OPEN · 초대 토큰 · 등급과 200 반환', async () => {
      const res = await request(BASE_URL)
        .post(openPath(READY_DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .set('Idempotency-Key', 'contract-open-first-0001')
        .send({ ruleAcknowledged: true })
        .expect(200);

      expectOpenResponse(res);
      expect(res.body.fundingId).toBe(READY_DRAFT_FUNDING_ID);
    });
  });
});
