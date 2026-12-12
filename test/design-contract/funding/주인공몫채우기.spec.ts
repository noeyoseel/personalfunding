/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-주인공몫채우기.puml
 * API 명세: docs/design/api/funding-api.yaml (PUT /api/v1/fundings/{fundingId}/owner-contribution)
 * 변환 규칙: alt · else 분기 = it 1개, 중첩 alt = describe(재귀), opt = it 1개, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). Gateway가 JWT 검증 후 넣는 X-Member-Id 헤더를 테스트가 직접 붙임
 * 범위 참고: putOwnerContribution은 dev-plan 0장 · 1.1에서 이번 개발 범위 제외(UFR-FUND-080, US S5).
 *   시퀀스 설계가 있으므로 계약은 설계대로 옮겨 두되, 이번 스프린트 1 ~ 4 구현 대상 아님
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OWNER_MEMBER_ID = process.env.CONTRACT_OWNER_MEMBER_ID || 'contract-owner-member';
const OTHER_MEMBER_ID = process.env.CONTRACT_OTHER_MEMBER_ID || 'contract-other-member';
const OPEN_FUNDING_ID = process.env.CONTRACT_OPEN_FUNDING_ID || '00000000-0000-4000-8000-000000000004';
const DRAFT_FUNDING_ID = process.env.CONTRACT_DRAFT_FUNDING_ID || '00000000-0000-4000-8000-000000000011';
/** 친구 신고가 이미 있어 주인공 몫을 더하면 목표에 닿는 진행 중 펀딩 */
const NEAR_GOAL_FUNDING_ID = process.env.CONTRACT_NEAR_GOAL_FUNDING_ID || '00000000-0000-4000-8000-000000000031';
/** OPEN_FUNDING_ID 펀딩의 목표 금액 */
const OPEN_TARGET_AMOUNT = Number(process.env.CONTRACT_OPEN_TARGET_AMOUNT || '150000');

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

/** OwnerContributionResponse. 주인공용 응답이므로 progressPercent 유지 */
function expectOwnerContribution(res: HttpResult): void {
  expect(typeof res.body.ownerContribution).toBe('number');
  expect(typeof res.body.totalReported).toBe('number');
  expect(typeof res.body.progressPercent).toBe('number');
  expect(res.body).toHaveProperty('status');
}

const contributionPath = (fundingId: string): string => `/api/v1/fundings/${fundingId}/owner-contribution`;

/**
 * 주인공 몫은 신고 합계에 "주인공 몫" 종류 1건으로 들어감. 축하 인원 수에는 넣지 않음.
 * 합계 갱신 · 목표 도달 판단은 "보냈어요"와 같은 펀딩 행 잠금 트랜잭션 규칙을 따름.
 */
describe('funding - 주인공 몫 먼저 채우기 (내부 시퀀스) UFR-FUND-080 · UFR-JOIN-090', () => {
  it('주인공 아님 시 404 FUNDING_NOT_FOUND 반환', async () => {
    const res = await request(BASE_URL)
      .put(contributionPath(OPEN_FUNDING_ID))
      .set('X-Member-Id', OTHER_MEMBER_ID)
      .send({ amount: 30000 })
      .expect(404);

    expectError(res, ['FUNDING_NOT_FOUND']);
  });

  it('진행 중 아님(작성 중 · 멈춤) 또는 종료 · 마감 시각 지남 시 409 FUNDING_NOT_OPEN 또는 FUNDING_CLOSED 반환', async () => {
    const res = await request(BASE_URL)
      .put(contributionPath(DRAFT_FUNDING_ID))
      .set('X-Member-Id', OWNER_MEMBER_ID)
      .send({ amount: 30000 })
      .expect(409);

    expectError(res, ['FUNDING_NOT_OPEN', 'FUNDING_CLOSED']);
  });

  /** 주인공 몫 검증: 1원 이상 · 목표 금액 미만 */
  describe('진행 중', () => {
    it('진행 중 시 주인공 몫 검증을 거쳐 200 또는 422 반환', async () => {
      const res = await request(BASE_URL)
        .put(contributionPath(OPEN_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ amount: 30000 });

      expect([200, 422]).toContain(res.status);
    });

    it('1원 미만 · 목표 금액 이상 시 422 INVALID_AMOUNT 또는 OWNER_SHARE_TOO_LARGE 반환', async () => {
      const res = await request(BASE_URL)
        .put(contributionPath(OPEN_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ amount: OPEN_TARGET_AMOUNT })
        .expect(422);

      expectError(res, ['INVALID_AMOUNT', 'OWNER_SHARE_TOO_LARGE']);
    });

    /** 주인공 몫 항목 저장 또는 금액 교체(펀딩당 1건). 새 합계 = 합계 - 이전 금액 + 새 금액 */
    describe('통과', () => {
      it('통과 시 주인공 몫 · 합계 · 모인 % · 상태와 200 반환', async () => {
        const res = await request(BASE_URL)
          .put(contributionPath(OPEN_FUNDING_ID))
          .set('X-Member-Id', OWNER_MEMBER_ID)
          .send({ amount: 30000 })
          .expect(200);

        expectOwnerContribution(res);
        expect(res.body.ownerContribution).toBe(30000);
      });

      /** 상태 "종료(목표 도달)", 종료 시각 기록, 받을 곳 숨김 + 삭제 기한(종료 + 7일) 기록 */
      it('합계 >= 목표(친구 신고가 이미 있어 도달) 옵션 활성화 시 상태 CLOSED_GOAL로 200 반환', async () => {
        const res = await request(BASE_URL)
          .put(contributionPath(NEAR_GOAL_FUNDING_ID))
          .set('X-Member-Id', OWNER_MEMBER_ID)
          .send({ amount: 30000 })
          .expect(200);

        expectOwnerContribution(res);
        expect(res.body.status).toBe('CLOSED_GOAL');
      });
    });
  });
});
