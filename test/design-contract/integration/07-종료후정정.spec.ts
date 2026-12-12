/**
 * 원본 시퀀스: docs/design/sequence/outer/07-종료후정정.puml
 * API 명세: docs/design/api/funding-api.yaml (reports, corrections, manual-deposits)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: funding을 직접 호출하며 주인공 요청은 X-Member-Id 헤더로 대신함. 서비스 간 호출 없음.
 * 규칙: 정정 가능 기간은 종료 뒤 7일. 펀딩 종료 상태는 그대로 유지됨.
 * 규칙: 개별 신고 목록은 종료 뒤 주인공에게만 응답(NFR-10). 정정 이력은 추가 전용이며 합계를 다시 계산함.
 *       측정 기록은 건수만 남김(이름 없음).
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const OWNER_ID = '3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11';
const OTHER_MEMBER_ID = '5a4b3c2d-1e0f-4a9b-8c7d-6e5f4a3b2c1d';
const CLOSED_FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';
const OPEN_FUNDING_ID = '1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f';
const EXPIRED_CORRECTION_FUNDING_ID = '2d3e4f5a-6b7c-4d8e-9f0a-1b2c3d4e5f6a';
const REPORT_ID = '7e6d5c4b-3a29-4180-9f7e-6d5c4b3a2918';

const listReports = (fundingId: string, memberId = OWNER_ID) =>
  request(FUNDING_URL).get(`/api/v1/fundings/${fundingId}/reports`).set('X-Member-Id', memberId);
const correct = (fundingId: string, reportId: string, body: Record<string, unknown>) =>
  request(FUNDING_URL)
    .post(`/api/v1/fundings/${fundingId}/reports/${reportId}/corrections`)
    .set('X-Member-Id', OWNER_ID)
    .send(body);
const manualDeposit = (fundingId: string, body: Record<string, unknown>) =>
  request(FUNDING_URL).post(`/api/v1/fundings/${fundingId}/manual-deposits`).set('X-Member-Id', OWNER_ID).send(body);

describe('F7 종료 후 송금 신고 정정 - 외부 시퀀스 (UFR-JOIN-110, UFR-JOIN-120)', () => {
  describe('이름별 신고 보기 (UFR-JOIN-110)', () => {
    it('남의 펀딩 · 없음 시 404 FUNDING_NOT_FOUND 반환', async () => {
      const res = await listReports(CLOSED_FUNDING_ID, OTHER_MEMBER_ID).expect(404);

      expect(res.body).toHaveProperty('code', 'FUNDING_NOT_FOUND');
    });

    it('아직 진행 중 시 409 FUNDING_NOT_CLOSED 반환', async () => {
      const res = await listReports(OPEN_FUNDING_ID).expect(409);

      expect(res.body).toHaveProperty('code', 'FUNDING_NOT_CLOSED');
    });

    it('조회 시 200 {items[], totalReported, targetAmount, progressPercent, unconfirmedCount, correctable, correctionUntil, rules} 반환', async () => {
      const res = await listReports(CLOSED_FUNDING_ID).expect(200);

      expect(res.headers['cache-control']).toContain('no-store');
      for (const key of ['items', 'totalReported', 'targetAmount', 'progressPercent', 'unconfirmedCount', 'correctable', 'correctionUntil', 'rules']) {
        expect(res.body).toHaveProperty(key);
      }
      expect(Array.isArray(res.body.items)).toBe(true);
      for (const key of ['reportId', 'nickname', 'amount', 'originalAmount', 'kind', 'status']) {
        expect(res.body.items[0]).toHaveProperty(key);
      }
      expect(['FRIEND', 'OWNER_SHARE', 'MANUAL']).toContain(res.body.items[0].kind);
      expect(['ACTIVE', 'UNCONFIRMED']).toContain(res.body.items[0].status);
    });
  });

  describe('바로잡기', () => {
    it('정정 기간 지남 · "다 받았어요" 뒤 시 409 CORRECTION_CLOSED 반환', async () => {
      const res = await correct(EXPIRED_CORRECTION_FUNDING_ID, REPORT_ID, { type: 'AMOUNT_FIX', amount: 12000 }).expect(409);

      expect(res.body).toHaveProperty('code', 'CORRECTION_CLOSED');
    });

    it('신고 없음 시 404 REPORT_NOT_FOUND 반환', async () => {
      const res = await correct(CLOSED_FUNDING_ID, randomUUID(), { type: 'UNCONFIRMED' }).expect(404);

      expect(res.body).toHaveProperty('code', 'REPORT_NOT_FOUND');
    });

    it('금액 형식 · 범위 오류(AMOUNT_FIX에 amount 없음 포함) 시 422 VALIDATION_FAILED | INVALID_AMOUNT 반환', async () => {
      const res = await correct(CLOSED_FUNDING_ID, REPORT_ID, { type: 'AMOUNT_FIX' }).expect(422);

      expect(['VALIDATION_FAILED', 'INVALID_AMOUNT']).toContain(res.body.code);
    });

    it('반영 시 200 {report, totalReported, progressPercent, rules} 반환', async () => {
      const res = await correct(CLOSED_FUNDING_ID, REPORT_ID, { type: 'AMOUNT_FIX', amount: 12000 }).expect(200);

      for (const key of ['report', 'totalReported', 'progressPercent', 'rules']) {
        expect(res.body).toHaveProperty(key);
      }
      expect(res.body.report.amount).toBe(12000);
      // 정정 이력은 추가 전용: 원래 금액은 originalAmount로 남음
      expect(res.body.report).toHaveProperty('originalAmount');
    });
  });

  describe('신고 없이 들어온 입금 더하기 (UFR-JOIN-120)', () => {
    it('정정 기간 지남 · "다 받았어요" 뒤 시 409 CORRECTION_CLOSED 반환', async () => {
      const res = await manualDeposit(EXPIRED_CORRECTION_FUNDING_ID, { nickname: '서연', amount: 10000 }).expect(409);

      expect(res.body).toHaveProperty('code', 'CORRECTION_CLOSED');
    });

    it('별명 없음 · 금액 오류 시 422 NICKNAME_REQUIRED | INVALID_AMOUNT 반환', async () => {
      const res = await manualDeposit(CLOSED_FUNDING_ID, { nickname: '', amount: 0 }).expect(422);

      expect(['NICKNAME_REQUIRED', 'INVALID_AMOUNT']).toContain(res.body.code);
    });

    it('저장 시 201 {reportId, kind: MANUAL, totalReported, progressPercent, rules} 반환', async () => {
      const res = await manualDeposit(CLOSED_FUNDING_ID, { nickname: '서연', amount: 10000 }).expect(201);

      expect(typeof res.body.reportId).toBe('string');
      expect(res.body.kind).toBe('MANUAL');
      for (const key of ['totalReported', 'progressPercent', 'rules']) {
        expect(res.body).toHaveProperty(key);
      }
    });
  });
});
