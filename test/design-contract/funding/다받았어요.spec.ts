/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-다받았어요.puml
 * API 명세: docs/design/api/funding-api.yaml (POST /api/v1/fundings/{fundingId}/receipt-confirmation)
 * 변환 규칙: alt · else 분기 = it 1개, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). Gateway가 JWT 검증 후 넣는 X-Member-Id 헤더를 테스트가 직접 붙임
 * 시험 데이터는 시드 데이터로 준비하고 환경변수로 넘김. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OWNER_MEMBER_ID = process.env.CONTRACT_OWNER_MEMBER_ID || 'contract-owner-member';
const OTHER_MEMBER_ID = process.env.CONTRACT_OTHER_MEMBER_ID || 'contract-other-member';
/** 종료 뒤 7일 안 · 확인 전 */
const CLOSED_FUNDING_ID = process.env.CONTRACT_CLOSED_FUNDING_ID || '00000000-0000-4000-8000-000000000021';
/** 이미 "다 받았어요"를 누른 펀딩 */
const CONFIRMED_FUNDING_ID = process.env.CONTRACT_CONFIRMED_FUNDING_ID || '00000000-0000-4000-8000-000000000023';
/** 종료 뒤 7일이 지난 펀딩(확인 전) */
const EXPIRED_CORRECTION_FUNDING_ID =
  process.env.CONTRACT_EXPIRED_CORRECTION_FUNDING_ID || '00000000-0000-4000-8000-000000000024';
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

function expectReceiptConfirmation(res: HttpResult): void {
  expect(res.body).toHaveProperty('receiptConfirmedAt');
  expect(res.body).toHaveProperty('receiverDeleted');
  expect(res.body).toHaveProperty('rules');
  expect(res.body).toHaveProperty('surveyLinkCode');
  expect(typeof res.body.receiptConfirmedAt).toBe('string');
  expect(typeof res.body.receiverDeleted).toBe('boolean');
  expect(res.body.rules).toHaveProperty('shortfallRule');
  expect(res.body.rules).toHaveProperty('surplusRule');
}

const confirmPath = (fundingId: string): string => `/api/v1/fundings/${fundingId}/receipt-confirmation`;

/**
 * "확인 안 됨 n건이 합계에서 빠져요" 재확인 안내는 정정 화면 응답(funding-정정)의 목록으로 웹 앱이 보여 줌.
 * 누른 뒤에는 정정 불가. 친구별 확인 메시지는 보내지 않음.
 * 확인 가능 판단: 주인공, 종료 상태, 확인 전, 종료 뒤 7일 안. 펀딩 행 잠금 트랜잭션 안에서 처리.
 * 운영 기록(로그)에는 처음부터 받을 곳 값이 가려져 남지 않음. DB 보관본은 자동 백업 7일 보존으로 사라짐 (NFR-08).
 */
describe('funding - "다 받았어요" 확인 · 받을 곳 즉시 삭제 (내부 시퀀스) UFR-FUND-120 · UFR-RECV-030', () => {
  it('주인공 아님 시 404 FUNDING_NOT_FOUND 반환', async () => {
    const res = await request(BASE_URL)
      .post(confirmPath(CLOSED_FUNDING_ID))
      .set('X-Member-Id', OTHER_MEMBER_ID)
      .expect(404);

    expectError(res, ['FUNDING_NOT_FOUND']);
  });

  it('이미 확인함(두 번 누름) 시 기존 확인 결과와 200 반환', async () => {
    const res = await request(BASE_URL)
      .post(confirmPath(CONFIRMED_FUNDING_ID))
      .set('X-Member-Id', OWNER_MEMBER_ID)
      .set('Idempotency-Key', 'contract-receipt-repeat-0001')
      .expect(200);

    expectReceiptConfirmation(res);
  });

  it('종료 전 시 409 FUNDING_NOT_CLOSED 반환', async () => {
    const res = await request(BASE_URL)
      .post(confirmPath(OPEN_FUNDING_ID))
      .set('X-Member-Id', OWNER_MEMBER_ID)
      .expect(409);

    expectError(res, ['FUNDING_NOT_CLOSED']);
  });

  /** 웹 앱은 마무리 화면으로 바로 감 */
  it('정정 기간 끝남 시 409 CORRECTION_CLOSED 반환', async () => {
    const res = await request(BASE_URL)
      .post(confirmPath(EXPIRED_CORRECTION_FUNDING_ID))
      .set('X-Member-Id', OWNER_MEMBER_ID)
      .expect(409);

    expectError(res, ['CORRECTION_CLOSED']);
  });

  /**
   * 받을 곳 행 삭제(링크 · 계좌번호 모두, 암호문까지 제거, 다시 꺼낼 수 없음).
   * 측정 기록에는 "다 받았어요" 시각과 받을 곳 삭제 사실만 남김(값 제외).
   */
  it('확인 가능 시 받을 곳 삭제와 receiverDeleted true로 200 반환', async () => {
    const res = await request(BASE_URL)
      .post(confirmPath(CLOSED_FUNDING_ID))
      .set('X-Member-Id', OWNER_MEMBER_ID)
      .set('Idempotency-Key', 'contract-receipt-first-0001')
      .expect(200);

    expectReceiptConfirmation(res);
    expect(res.body.receiverDeleted).toBe(true);
  });
});
