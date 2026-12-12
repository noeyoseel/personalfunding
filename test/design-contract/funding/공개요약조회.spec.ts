/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-공개요약조회.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   GET /internal/v1/fundings/invitations/{inviteToken}/public-summary,
 *   GET /internal/v1/fundings/{fundingId}/public-summary, POST /internal/v1/fundings/photo-key-status
 * 변환 규칙: alt · else 분기 = it 1개, opt = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 호출자는 share뿐(내부망 + X-Internal-Token)
 * 내부 호출 토큰은 환경변수로 받는 시험값. 실제 비밀값을 적지 않음
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'contract-internal-token';

const OPEN_INVITE_TOKEN = process.env.CONTRACT_OPEN_INVITE_TOKEN || 'contractOpenInviteToken0001';
const PAUSED_INVITE_TOKEN = process.env.CONTRACT_PAUSED_INVITE_TOKEN || 'contractPausedInviteToken01';
/** 작성 중 펀딩의 초대 토큰 자리(작성 중에는 초대 토큰이 없으므로 없는 토큰과 같게 취급) */
const UNKNOWN_INVITE_TOKEN = 'contractUnknownInviteToken1';
const CLOSED_FUNDING_ID = process.env.CONTRACT_CLOSED_FUNDING_ID || '00000000-0000-4000-8000-000000000021';
const DRAFT_FUNDING_ID = process.env.CONTRACT_DRAFT_FUNDING_ID || '00000000-0000-4000-8000-000000000011';
const PHOTO_KEY = process.env.CONTRACT_PHOTO_KEY || 'gift/contract/photo-0001.jpg';

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

/**
 * PublicSummaryResponse.
 * 응답 모델에 목표 금액 · 선물 가격 · 개별 금액 · 받을 곳 필드 자체가 없음 (P6).
 * 주인공 ID · 초대 토큰은 share의 카드 저장 권한 확인 · 카드 링크용 내부 전용 필드.
 */
function expectPublicSummary(res: HttpResult): void {
  expect(res.body).toHaveProperty('fundingId');
  expect(res.body).toHaveProperty('ownerMemberId');
  expect(res.body).toHaveProperty('inviteToken');
  expect(res.body).toHaveProperty('giftName');
  expect(res.body).toHaveProperty('photoKey');
  expect(res.body).toHaveProperty('status');
  expect(res.body).toHaveProperty('appliedRule');
  expect(typeof res.body.fundingId).toBe('string');
  expect([null, 'OWNER_COVERS', 'SWITCH_GIFT', 'SPEND_ON_GIFT', 'OWNER_RETURNS']).toContain(res.body.appliedRule);
  expect(res.body).not.toHaveProperty('targetAmount');
  expect(res.body).not.toHaveProperty('price');
  expect(res.body).not.toHaveProperty('receiver');
}

/**
 * 내부망 + 내부 호출 토큰. Gateway 미경유, 외부 비공개.
 * 내부 호출 토큰 불일치 시 401 INTERNAL_TOKEN_INVALID (라우터 검증, 분기 아님).
 * share 쪽 시간 제한 2초, Retry 1회. 실패 시 미리보기는 기본 카드로 대체.
 */
describe('funding - 공개 요약 · 사진 키 상태 내부 조회 (S2, 내부 시퀀스) UFR-SHAR-020 · 050, NFR-SYS-070', () => {
  /**
   * 처리 결과 = 처리 기준 중 적용된 한 줄
   * (합계 < 목표: "모자랄 때" 선택값, 합계 > 목표: "남을 때" 선택값, 진행 중: 없음)
   */
  describe('1. 초대 토큰으로 공개 요약 (링크 미리보기, SHAR-020)', () => {
    const summaryPath = (inviteToken: string): string =>
      `/internal/v1/fundings/invitations/${inviteToken}/public-summary`;

    it('없음 · 작성 중 · 정리됨 시 404 FUNDING_NOT_FOUND 반환 (share는 기본 카드로 대체)', async () => {
      const res = await request(BASE_URL)
        .get(summaryPath(UNKNOWN_INVITE_TOKEN))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(404);

      expectError(res, ['FUNDING_NOT_FOUND']);
    });

    it('멈춤 시 상태 PAUSED만 담고 선물 정보는 비운 200 반환', async () => {
      const res = await request(BASE_URL)
        .get(summaryPath(PAUSED_INVITE_TOKEN))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);

      expect(res.body).toHaveProperty('fundingId');
      expect(res.body).toHaveProperty('status', 'PAUSED');
      expect(res.body.giftName ?? null).toBeNull();
      expect(res.body.photoKey ?? null).toBeNull();
    });

    it('진행 중 · 종료 시 공개 요약(선물 이름 · 사진 키 · 상태 · 처리 결과)과 200 반환', async () => {
      const res = await request(BASE_URL)
        .get(summaryPath(OPEN_INVITE_TOKEN))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);

      expectPublicSummary(res);
      expect(['OPEN', 'CLOSED_GOAL', 'CLOSED_DEADLINE']).toContain(res.body.status);
    });
  });

  /** 주인공 일치 · 종료 여부 판단은 share가 함 */
  describe('2. 펀딩 ID로 공개 요약 (마무리 카드 저장, SHAR-050)', () => {
    const summaryPath = (fundingId: string): string => `/internal/v1/fundings/${fundingId}/public-summary`;

    it('없음 · 작성 중 · 정리됨 시 404 FUNDING_NOT_FOUND 반환', async () => {
      const res = await request(BASE_URL)
        .get(summaryPath(DRAFT_FUNDING_ID))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(404);

      expectError(res, ['FUNDING_NOT_FOUND']);
    });

    it('있음 시 1과 같은 규칙의 공개 요약과 200 반환', async () => {
      const res = await request(BASE_URL)
        .get(summaryPath(CLOSED_FUNDING_ID))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);

      expectPublicSummary(res);
      expect(res.body.fundingId).toBe(CLOSED_FUNDING_ID);
    });
  });

  /**
   * 사진 정리 주기 작업용. photoKeys · fundingIds 각 0 ~ 500개.
   * 둘 다 비거나 범위 밖이면 422 VALIDATION_FAILED (라우터 검증, 분기 아님).
   * 키별 상태: 참조 중 / 참조 없음(삭제 · 정리됨 · 미사용). 펀딩별 존재 여부: 행 있고 PURGED 아님 = exists.
   * 참조 없음 키 · exists=false 펀딩의 카드는 share가 삭제함.
   */
  describe('3. 사진 키 참조 상태 일괄 조회 (사진 정리 주기 작업)', () => {
    /** 탈퇴 삭제된 펀딩은 행이 없으므로 exists=false */
    it('펀딩 ID 목록이 있음 옵션 활성화 시 사진 키별 결과와 펀딩별 존재 여부를 함께 200 반환', async () => {
      const missingFundingId = '00000000-0000-4000-8000-0000000000ff';
      const res = await request(BASE_URL)
        .post('/internal/v1/fundings/photo-key-status')
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .send({ photoKeys: [PHOTO_KEY], fundingIds: [CLOSED_FUNDING_ID, missingFundingId] })
        .expect(200);

      expect(Array.isArray(res.body.items)).toBe(true);
      expect(Array.isArray(res.body.fundings)).toBe(true);
      const items: unknown[] = res.body.items;
      items.forEach((item) => {
        expect(item).toHaveProperty('photoKey');
        expect(item).toHaveProperty('referenced');
        expect(item).toHaveProperty('fundingIds');
      });
      expect(res.body.fundings).toHaveLength(2);
      const fundings: unknown[] = res.body.fundings;
      fundings.forEach((funding) => {
        expect(funding).toHaveProperty('fundingId');
        expect(funding).toHaveProperty('exists');
      });
    });
  });
});
