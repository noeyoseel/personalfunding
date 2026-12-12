/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-받을곳조회.puml
 * API 명세: docs/design/api/funding-api.yaml (GET /api/v1/invitations/{inviteToken}/receiver)
 * 변환 규칙: alt · else 분기 = it 1개, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 친구는 로그인 없음(초대 토큰만)
 * 시험 데이터(초대 토큰)는 시드 데이터로 준비하고 환경변수로 넘김. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

/** 진행 중 · 마감 전 · 받을 곳 있음 */
const OPEN_INVITE_TOKEN = process.env.CONTRACT_OPEN_INVITE_TOKEN || 'contractOpenInviteToken0001';
/** 멈춤(PAUSED) 펀딩의 초대 토큰 */
const PAUSED_INVITE_TOKEN = process.env.CONTRACT_PAUSED_INVITE_TOKEN || 'contractPausedInviteToken01';
/** 종료(CLOSED_GOAL 또는 CLOSED_DEADLINE) 펀딩의 초대 토큰 */
const CLOSED_INVITE_TOKEN = process.env.CONTRACT_CLOSED_INVITE_TOKEN || 'contractClosedInviteToken01';
/** 친구 신고 수가 인원 상한(시범 50명)에 닿은 펀딩의 초대 토큰 */
const FULL_INVITE_TOKEN = process.env.CONTRACT_FULL_INVITE_TOKEN || 'contractFullInviteToken0001';

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

const receiverPath = (inviteToken: string): string => `/api/v1/invitations/${inviteToken}/receiver`;

/**
 * Gateway가 IP + 초대 토큰 단위 요청 횟수 제한을 먼저 적용함 (NFR-09 ⑥, 값은 설정).
 * "송금 앱으로 보내기" · "계좌번호 복사"를 누르는 순간마다 호출해 상태를 다시 확인함 (DE-04).
 * 송금 자체는 친구의 송금 앱 -> 주인공 계좌. 서비스 미경유 (NFR-13).
 * 공개 가능 판단: 진행 중 + 마감 시각 전 + 받을 곳 숨김 아님 + 친구 신고 수 < 인원 상한.
 */
describe('funding - 송금 앱으로 보내기용 받을 곳 조회 (내부 시퀀스) UFR-JOIN-050', () => {
  it('없음 · 작성 중 · 멈춤 · 정리됨(구분하지 않음) 시 404 FUNDING_UNAVAILABLE 반환', async () => {
    const res = await request(BASE_URL).get(receiverPath(PAUSED_INVITE_TOKEN)).expect(404);

    expectError(res, ['FUNDING_UNAVAILABLE']);
  });

  it('종료 · 마감 시각 지남 시 받을 곳 값 없이 409 FUNDING_CLOSED 반환', async () => {
    const res = await request(BASE_URL).get(receiverPath(CLOSED_INVITE_TOKEN)).expect(409);

    expectError(res, ['FUNDING_CLOSED']);
    expect(res.body).not.toHaveProperty('accountNumber');
    expect(res.body).not.toHaveProperty('transferLink');
  });

  it('인원 상한 도달 시 409 PARTICIPANT_LIMIT 반환', async () => {
    const res = await request(BASE_URL).get(receiverPath(FULL_INVITE_TOKEN)).expect(409);

    expectError(res, ['PARTICIPANT_LIMIT']);
  });

  /**
   * 복호화는 우선순위 1개: 링크가 있으면 링크, 없으면 계좌.
   * 측정 기록에는 열람 사실과 종류만 남김(값 제외). Cache-Control: no-store, 로그 본문 기록 금지.
   */
  it('공개 가능 시 받을 곳 평문 · 안내 코드와 200 반환 (no-store)', async () => {
    const res = await request(BASE_URL).get(receiverPath(OPEN_INVITE_TOKEN)).expect(200);

    expect(res.body).toHaveProperty('type');
    expect(res.body).toHaveProperty('guideCode', 'CHECK_BEFORE_TRANSFER');
    expect(['TRANSFER_LINK', 'BANK_ACCOUNT']).toContain(res.body.type);
    if (res.body.type === 'TRANSFER_LINK') {
      expect(typeof res.body.transferLink).toBe('string');
    } else {
      expect(typeof res.body.bankCode).toBe('string');
      expect(typeof res.body.bankName).toBe('string');
      expect(typeof res.body.accountNumber).toBe('string');
      expect(typeof res.body.holderName).toBe('string');
      expect(res.body).toHaveProperty('holderNameNoticeCode', 'OWNER_ENTERED_NAME');
    }
    expect(res.headers['cache-control']).toContain('no-store');
  });
});
