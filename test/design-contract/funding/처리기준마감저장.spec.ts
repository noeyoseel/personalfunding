/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-처리기준마감저장.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   PATCH /api/v1/fundings/{fundingId}/rules, PATCH /api/v1/fundings/{fundingId}/deadline
 * 변환 규칙: alt · else 분기 = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). Gateway가 JWT 검증 후 넣는 X-Member-Id 헤더를 테스트가 직접 붙임
 * 시험 데이터는 시드 데이터로 준비하고 환경변수로 넘김. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OWNER_MEMBER_ID = process.env.CONTRACT_OWNER_MEMBER_ID || 'contract-owner-member';
const DRAFT_FUNDING_ID = process.env.CONTRACT_DRAFT_FUNDING_ID || '00000000-0000-4000-8000-000000000011';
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

/** 오늘(UTC) 기준 날짜 문자열(YYYY-MM-DD) */
function dateAfterDays(days: number): string {
  const d = new Date(Date.now() + days * 24 * 60 * 60 * 1000);
  return d.toISOString().slice(0, 10);
}

/**
 * 두 요청 모두 주인공 전용(Gateway가 토큰 검증 후 회원 ID 전달), 작성 중 펀딩에만 허용.
 * 연 뒤에는 처리 기준 · 마감 시각을 바꿀 수 없음 (409).
 */
describe('funding - 처리 기준 · 마감 시각 저장 (내부 시퀀스) UFR-FUND-050 · 060', () => {
  /** 요청 모델 검증(두 값 모두 필수, 정해진 선택지 값만) 실패 시 422 VALIDATION_FAILED (라우터 검증, 분기 아님) */
  describe('1. 모자랄 때 · 남을 때 처리 기준 (UFR-FUND-050)', () => {
    const rulesBody = { shortfallRule: 'OWNER_COVERS', surplusRule: 'SPEND_ON_GIFT' };

    it('주인공 아님 · 작성 중 아님 시 404 FUNDING_NOT_FOUND 또는 409 FUNDING_ALREADY_OPEN 반환', async () => {
      const res = await request(BASE_URL)
        .patch(`/api/v1/fundings/${OPEN_FUNDING_ID}/rules`)
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send(rulesBody);

      expect([404, 409]).toContain(res.status);
      expectError(res, ['FUNDING_NOT_FOUND', 'FUNDING_ALREADY_OPEN']);
    });

    /** 측정 기록에 고른 기준 두 값을 남김 */
    it('통과 시 두 기준 값과 200 반환', async () => {
      const res = await request(BASE_URL)
        .patch(`/api/v1/fundings/${DRAFT_FUNDING_ID}/rules`)
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send(rulesBody)
        .expect(200);

      expect(res.body).toHaveProperty('shortfallRule', 'OWNER_COVERS');
      expect(res.body).toHaveProperty('surplusRule', 'SPEND_ON_GIFT');
    });
  });

  /**
   * 30일 상한 검사에 생일 날짜가 필요해 요청에 birthday를 둠.
   * 펀딩 없음 · 주인공 아님 -> 404 FUNDING_NOT_FOUND, 작성 중 아님 -> 409 FUNDING_ALREADY_OPEN
   * (시퀀스에 alt 없이 저장소 응답 메시지로만 표기됨).
   * 마감 검증:
   * - 생일 날짜: 오늘(한국 시간) 이후 · 30일째까지 (생일까지 최대 일수는 설정, 기본 30일)
   * - 마감 시각: 지금보다 뒤 · 생일 날짜보다 앞
   * - 기본 마감 = 생일 전날 23:59(한국 시간) [아키 판단, 화면 기본값]. 저장은 UTC
   */
  describe('2. 생일 날짜 · 마감 시각 (UFR-FUND-060)', () => {
    it('생일이 지남 · 30일 넘게 남음 · 마감이 지금보다 앞 · 마감이 생일 00:00 이후 시 422 입력 오류 반환', async () => {
      const res = await request(BASE_URL)
        .patch(`/api/v1/fundings/${DRAFT_FUNDING_ID}/deadline`)
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ birthday: dateAfterDays(45), deadlineAt: `${dateAfterDays(44)}T14:59:00Z` })
        .expect(422);

      expectError(res, ['BIRTHDAY_PASSED', 'BIRTHDAY_TOO_FAR', 'DEADLINE_IN_PAST', 'DEADLINE_AFTER_BIRTHDAY']);
    });

    it('통과 시 생일 날짜 · 마감 시각(UTC)과 200 반환', async () => {
      const birthday = dateAfterDays(10);
      const deadlineAt = `${dateAfterDays(9)}T14:59:00Z`;
      const res = await request(BASE_URL)
        .patch(`/api/v1/fundings/${DRAFT_FUNDING_ID}/deadline`)
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ birthday, deadlineAt })
        .expect(200);

      expect(res.body).toHaveProperty('birthday', birthday);
      expect(res.body).toHaveProperty('deadlineAt');
      expect(typeof res.body.deadlineAt).toBe('string');
    });
  });
});
