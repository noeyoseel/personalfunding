/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-펀딩멈춤.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   POST /internal/v1/fundings/{fundingId}/pause, POST /internal/v1/fundings/{fundingId}/resume
 * 변환 규칙: alt · else 분기 = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 운영자 내부 절차(X-Internal-Token + X-Operator-Id)
 * 내부 호출 토큰 · 시험 데이터는 환경변수로 받음. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'contract-internal-token';
const OPERATOR_ID = process.env.CONTRACT_OPERATOR_ID || 'op-contract';

const UNKNOWN_FUNDING_ID = '00000000-0000-4000-8000-0000000000fe';
const OPEN_FUNDING_ID = process.env.CONTRACT_OPEN_FUNDING_ID || '00000000-0000-4000-8000-000000000004';
const PAUSED_FUNDING_ID = process.env.CONTRACT_PAUSED_FUNDING_ID || '00000000-0000-4000-8000-000000000041';
const DRAFT_FUNDING_ID = process.env.CONTRACT_DRAFT_FUNDING_ID || '00000000-0000-4000-8000-000000000011';
/** 멈춘 사이 마감 시각이 지난 펀딩 */
const PAUSED_EXPIRED_FUNDING_ID =
  process.env.CONTRACT_PAUSED_EXPIRED_FUNDING_ID || '00000000-0000-4000-8000-000000000042';

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

function expectStatusChange(res: HttpResult, status: string): void {
  expect(res.body).toHaveProperty('fundingId');
  expect(res.body).toHaveProperty('status', status);
  expect(res.body).toHaveProperty('changedAt');
  expect(typeof res.body.changedAt).toBe('string');
}

const pausePath = (fundingId: string): string => `/internal/v1/fundings/${fundingId}/pause`;
const resumePath = (fundingId: string): string => `/internal/v1/fundings/${fundingId}/resume`;

/**
 * v0.1은 화면 없음. 문의 · 신고 창구로 알림을 받은 운영자가 내부 절차(NFR-SYS-040)로 호출. 화면은 스프린트 5.
 * 내부 호출 토큰 · 운영자 권한 확인 (라우터 검증, 분기 아님). 펀딩 행 잠금 트랜잭션 안에서 상태 전이.
 */
describe('funding - 신고 받은 펀딩 멈추기 · 되돌리기 (내부 시퀀스) AFR-FUND-010', () => {
  /** 상태 전이: 진행 중 -> 멈춤만 허용 */
  describe('1. 멈추기', () => {
    const body = { reasonCode: 'FRAUD_REPORTED', memo: '계약 시험' };

    it('없음 시 404 FUNDING_NOT_FOUND 반환', async () => {
      const res = await request(BASE_URL)
        .post(pausePath(UNKNOWN_FUNDING_ID))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .set('X-Operator-Id', OPERATOR_ID)
        .send(body)
        .expect(404);

      expectError(res, ['FUNDING_NOT_FOUND']);
    });

    it('이미 멈춤 시 기존 결과(PAUSED)와 200 반환', async () => {
      const res = await request(BASE_URL)
        .post(pausePath(PAUSED_FUNDING_ID))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .set('X-Operator-Id', OPERATOR_ID)
        .send(body)
        .expect(200);

      expectStatusChange(res, 'PAUSED');
    });

    it('진행 중 아님(작성 중 · 종료 · 정리됨) 시 409 FUNDING_NOT_OPEN 반환', async () => {
      const res = await request(BASE_URL)
        .post(pausePath(DRAFT_FUNDING_ID))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .set('X-Operator-Id', OPERATOR_ID)
        .send(body)
        .expect(409);

      expectError(res, ['FUNDING_NOT_OPEN']);
    });

    /**
     * 상태 "멈춤", 멈춘 시각 · 이유 기록. 받을 곳 숨김(삭제 기한은 법률 자문 전까지 종료 규칙과 같게 둠).
     * 운영 기록에 계좌번호 값 제외.
     */
    it('진행 중 시 상태 PAUSED 전환 · 받을 곳 숨김과 200 반환', async () => {
      const res = await request(BASE_URL)
        .post(pausePath(OPEN_FUNDING_ID))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .set('X-Operator-Id', OPERATOR_ID)
        .send(body)
        .expect(200);

      expectStatusChange(res, 'PAUSED');
      expect(res.body.fundingId).toBe(OPEN_FUNDING_ID);
    });
  });

  /** 상태 전이: 멈춤 -> 진행 중, 마감 시각 전일 때만 */
  describe('2. 잘못 멈춘 경우 되돌리기', () => {
    const body = { reasonCode: 'MISTAKEN_PAUSE', memo: '계약 시험' };

    it('되돌릴 수 없음(멈춤 아님 · 마감 지남) 시 409 FUNDING_NOT_PAUSED 또는 DEADLINE_PASSED 반환', async () => {
      const res = await request(BASE_URL)
        .post(resumePath(PAUSED_EXPIRED_FUNDING_ID))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .set('X-Operator-Id', OPERATOR_ID)
        .send(body)
        .expect(409);

      expectError(res, ['FUNDING_NOT_PAUSED', 'DEADLINE_PASSED']);
    });

    /** 상태 "진행 중", 되돌린 시각 기록, 받을 곳 다시 보이기, 운영 기록(되돌린 시각 · 이유) */
    it('되돌릴 수 있음 시 상태 OPEN 복귀와 200 반환', async () => {
      const res = await request(BASE_URL)
        .post(resumePath(PAUSED_FUNDING_ID))
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .set('X-Operator-Id', OPERATOR_ID)
        .send(body)
        .expect(200);

      expectStatusChange(res, 'OPEN');
    });
  });
});
