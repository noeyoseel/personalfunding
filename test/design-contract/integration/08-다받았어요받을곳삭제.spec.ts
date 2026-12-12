/**
 * 원본 시퀀스: docs/design/sequence/outer/08-다받았어요받을곳삭제.puml
 * API 명세: docs/design/api/funding-api.yaml (receipt-confirmation, jobs/purge-receivers, fundings/{fundingId})
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: funding을 직접 호출하며 주인공 요청은 X-Member-Id 헤더로 대신함.
 * 규칙: 확인 시각을 기록한 뒤 송금 앱 링크 · 계좌번호를 즉시 삭제함(복구 불가). 삭제 사실만 기록하고 지운 값은 기록하지 않음.
 * 규칙: 확인이 없으면 종료 뒤 7일이 지난 받을 곳을 5분마다 지움(멈춤 펀딩 포함, 멱등).
 *       보관본(백업)은 7일 자동 만료로 함께 사라짐(NFR-06 · 08).
 * 규칙: 친구별 확인 메시지는 발송하지 않음.
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'test-internal-token';
const OWNER_ID = '3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11';
const OTHER_MEMBER_ID = '5a4b3c2d-1e0f-4a9b-8c7d-6e5f4a3b2c1d';
const CLOSED_FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';
const OPEN_FUNDING_ID = '1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f';
const EXPIRED_CORRECTION_FUNDING_ID = '2d3e4f5a-6b7c-4d8e-9f0a-1b2c3d4e5f6a';

const confirmReceipt = (fundingId: string, memberId = OWNER_ID) =>
  request(FUNDING_URL)
    .post(`/api/v1/fundings/${fundingId}/receipt-confirmation`)
    .set('X-Member-Id', memberId)
    .set('Idempotency-Key', randomUUID());

describe('F8 다 받았다고 확인 · 받을 곳 삭제 - 외부 시퀀스 (UFR-FUND-120, UFR-RECV-030)', () => {
  describe('"다 받았어요" 확인 (UFR-FUND-120 -> UFR-RECV-030 시나리오 1)', () => {
    it('진행 중 펀딩 시 409 FUNDING_NOT_CLOSED 반환', async () => {
      const res = await confirmReceipt(OPEN_FUNDING_ID).expect(409);

      expect(res.body).toHaveProperty('code', 'FUNDING_NOT_CLOSED');
    });

    it('정정 기간(종료 뒤 7일) 끝남 시 409 CORRECTION_CLOSED 반환(받을 곳은 주기 작업이 지움)', async () => {
      const res = await confirmReceipt(EXPIRED_CORRECTION_FUNDING_ID).expect(409);

      expect(res.body).toHaveProperty('code', 'CORRECTION_CLOSED');
    });

    it('남의 펀딩 · 없음 시 404 FUNDING_NOT_FOUND 반환', async () => {
      const res = await confirmReceipt(CLOSED_FUNDING_ID, OTHER_MEMBER_ID).expect(404);

      expect(res.body).toHaveProperty('code', 'FUNDING_NOT_FOUND');
    });

    it('처리 시 200 {receiptConfirmedAt, receiverDeleted: true, rules, surveyLinkCode} 반환하며 이미 확인했어도 같은 결과', async () => {
      const first = await confirmReceipt(CLOSED_FUNDING_ID).expect(200);

      expect(first.body).toHaveProperty('receiptConfirmedAt');
      expect(first.body.receiverDeleted).toBe(true);
      expect(first.body).toHaveProperty('rules');
      expect(first.body).toHaveProperty('surveyLinkCode');

      const second = await confirmReceipt(CLOSED_FUNDING_ID).expect(200);
      expect(second.body.receiptConfirmedAt).toBe(first.body.receiptConfirmedAt);
      expect(second.body.receiverDeleted).toBe(true);

      // 삭제 뒤 확인: 주인공 조회에 받을 곳이 없고 확인 시각이 있음
      const owner = await request(FUNDING_URL)
        .get(`/api/v1/fundings/${CLOSED_FUNDING_ID}`)
        .set('X-Member-Id', OWNER_ID)
        .expect(200);
      expect(owner.body.receiver).toBeNull();
      expect(owner.body).toHaveProperty('receiptConfirmedAt');
    });
  });

  describe('확인이 없을 때 보관 기한 삭제 (UFR-RECV-030 시나리오 2)', () => {
    it('5분마다 종료 뒤 7일 지난 받을 곳을 삭제하고 200 {deletedCount} 반환하며 다시 불러도 멱등', async () => {
      // 준비: 종료 뒤 7일이 지났지만 "다 받았어요" 확인이 없는 펀딩 1건
      const first = await request(FUNDING_URL)
        .post('/internal/v1/fundings/jobs/purge-receivers')
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);
      expect(typeof first.body.deletedCount).toBe('number');
      expect(first.body.deletedCount).toBeGreaterThanOrEqual(1);

      const second = await request(FUNDING_URL)
        .post('/internal/v1/fundings/jobs/purge-receivers')
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);
      expect(second.body.deletedCount).toBe(0);
    });
  });
});
