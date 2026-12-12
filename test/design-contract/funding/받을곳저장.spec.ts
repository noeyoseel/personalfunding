/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-받을곳저장.puml
 * API 명세: docs/design/api/funding-api.yaml (PUT /api/v1/fundings/{fundingId}/receiver)
 * 변환 규칙: alt · else 분기 = it 1개, 중첩 alt = describe, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). Gateway가 JWT 검증 후 넣는 X-Member-Id 헤더를 테스트가 직접 붙임
 * 계좌번호 · 링크는 가짜 시험값만 씀. 시험 데이터는 시드 데이터로 준비하고 환경변수로 넘김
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

const receiverPath = (fundingId: string): string => `/api/v1/fundings/${fundingId}/receiver`;

const validLinkBody = {
  type: 'TRANSFER_LINK',
  transferLink: 'https://qr.kakaopay.com/contract-test',
  ownerConfirmed: true,
};

/**
 * 받을 곳 = 카카오페이 송금 링크(qr.kakaopay.com, D-12) 또는 계좌번호(은행 · 계좌번호 · 받는 사람 이름).
 * 서비스는 돈을 받거나 보관하지 않음. 문자열만 암호화해 보관함 (NFR-09, NFR-13).
 * 공통 로깅 필터가 계좌번호 패턴 · 송금 링크를 가림. 요청 본문 로그 기록 금지.
 * 요청 모델 검증(종류별 필수 항목) 실패 시 422 VALIDATION_FAILED (라우터 검증, 분기 아님).
 */
describe('funding - 받을 곳 저장 (내부 시퀀스) UFR-RECV-010 · 020', () => {
  it('주인공 아님 · 작성 중 아님 시 404 FUNDING_NOT_FOUND 또는 409 FUNDING_ALREADY_OPEN 반환', async () => {
    const res = await request(BASE_URL)
      .put(receiverPath(OPEN_FUNDING_ID))
      .set('X-Member-Id', OWNER_MEMBER_ID)
      .send(validLinkBody);

    expect([404, 409]).toContain(res.status);
    expectError(res, ['FUNDING_NOT_FOUND', 'FUNDING_ALREADY_OPEN']);
  });

  /**
   * 받을 곳 검증
   * - 링크: 인터넷 주소 형식, 직접 확인 표시 = 참 필수 (AR-19)
   * - 계좌: 은행 목록 값, 계좌번호 숫자와 "-"만, 받는 사람 이름 필수
   */
  describe('작성 중 펀딩의 주인공', () => {
    it('작성 중 펀딩의 주인공 시 받을 곳 검증을 거쳐 200 또는 422 반환', async () => {
      const res = await request(BASE_URL)
        .put(receiverPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send(validLinkBody);

      expect([200, 422]).toContain(res.status);
    });

    it('형식 오류 또는 직접 확인 없음 시 422 INVALID_LINK · SELF_CHECK_REQUIRED · INVALID_ACCOUNT 반환', async () => {
      const res = await request(BASE_URL)
        .put(receiverPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ type: 'TRANSFER_LINK', transferLink: 'https://qr.kakaopay.com/contract-test', ownerConfirmed: false })
        .expect(422);

      expectError(res, ['INVALID_LINK', 'SELF_CHECK_REQUIRED', 'INVALID_ACCOUNT']);
    });

    /**
     * 허용 호스트 검사(D-12): https 형식은 맞지만 호스트가 ALLOWED_TRANSFER_LINK_HOSTS = ("qr.kakaopay.com",)과
     * 정확히 같지 않으면(toss.me 등, 끝 일치 · 하위 도메인 없음) 또는 사용자 정보 · 포트가 붙으면 거절.
     * 검사 순서: 형식(INVALID_LINK) → 호스트(UNSUPPORTED_LINK_HOST) → 직접 확인(SELF_CHECK_REQUIRED)
     */
    it('허용 목록에 없는 호스트(toss.me 등) 시 422 UNSUPPORTED_LINK_HOST 반환', async () => {
      const res = await request(BASE_URL)
        .put(receiverPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ type: 'TRANSFER_LINK', transferLink: 'https://toss.me/contract-test', ownerConfirmed: true })
        .expect(422);

      expectError(res, ['UNSUPPORTED_LINK_HOST']);
    });

    /**
     * 수취정보 전용 KMS 키로 암호화 후 펀딩 ID 기준 저장 또는 교체(링크 · 계좌 각 1건).
     * 측정 기록에는 받을 곳 종류만 남김(값 제외).
     * 응답용 가림값: 링크 "연결됨", 계좌 끝 4자리. Cache-Control: no-store.
     */
    it('통과 시 종류 · 가림값과 200 반환 (no-store)', async () => {
      const res = await request(BASE_URL)
        .put(receiverPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ type: 'BANK_ACCOUNT', bankCode: '088', accountNumber: '000-000-000000', holderName: '시험' })
        .expect(200);

      expect(res.body).toHaveProperty('type');
      expect(res.body).toHaveProperty('maskedValue');
      expect(['TRANSFER_LINK', 'BANK_ACCOUNT']).toContain(res.body.type);
      expect(typeof res.body.maskedValue).toBe('string');
      expect(res.headers['cache-control']).toContain('no-store');
    });
  });
});
