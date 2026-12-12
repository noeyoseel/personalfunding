/**
 * 원본 시퀀스: docs/design/sequence/outer/06-모으기끝내기.puml
 * API 명세: docs/design/api/funding-api.yaml (jobs/close-expired, invitations/{inviteToken}, fundings/{fundingId})
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: funding을 직접 호출하며 주인공 요청은 X-Member-Id 헤더로 대신함. 주기 작업 트리거는 테스트가 직접 호출함.
 * 규칙: 목표 도달 종료(UFR-FUND-100)는 별도 호출 없이 F5 신고(POST .../reports) 트랜잭션 안에서 처리됨.
 *       응답 closed=true이면 "다 모였어요"를 보이고, 종료 기록 뒤 도착한 신고는 409 FUNDING_CLOSED.
 * 규칙: 마감 시각 종료는 5분마다 단일 트리거, 멱등. 서비스가 멈춘 동안 지난 것도 다음 주기에 따라잡음(10분 이내 목표).
 * 규칙: 종료 화면에서는 받을 곳 · 보태기 버튼을 숨김. 친구용 응답에는 %가 없고 주인공용 응답에는 %가 있음(D-04).
 */
import request from 'supertest';

const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'test-internal-token';
const OWNER_ID = '3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11';
const EXPIRED_FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';
const EXPIRED_INVITE_TOKEN = 'expiredTokenAbcdefghij1';

const closeExpired = (token?: string) => {
  const req = request(FUNDING_URL).post('/internal/v1/fundings/jobs/close-expired');
  return token ? req.set('X-Internal-Token', token) : req;
};

describe('F6 모으기 끝내기 - 외부 시퀀스 (UFR-FUND-100, UFR-FUND-110)', () => {
  describe('마감 시각 종료 (UFR-FUND-110)', () => {
    it('5분마다 마감 지난 진행 중 펀딩을 일괄 종료하고 200 {closedCount}를 반환하며 종료 뒤 친구 · 주인공 화면이 바뀜', async () => {
      // 준비: 마감 시각이 지난 "진행 중" 펀딩 1건
      const job = await closeExpired(INTERNAL_TOKEN).expect(200);
      expect(typeof job.body.closedCount).toBe('number');
      expect(job.body.closedCount).toBeGreaterThanOrEqual(1);

      // 멱등: 다시 불러도 이미 종료된 것은 다시 세지 않음
      const again = await closeExpired(INTERNAL_TOKEN).expect(200);
      expect(again.body.closedCount).toBe(0);

      // 종료 뒤 확인 - 친구용 요약: 받을 곳 · 보태기 숨김, 추천 금액 없음, % 없음
      const friend = await request(FUNDING_URL).get(`/api/v1/invitations/${EXPIRED_INVITE_TOKEN}`).expect(200);
      expect(friend.headers['cache-control']).toContain('no-store');
      expect(['CLOSED_DEADLINE', 'CLOSED_GOAL']).toContain(friend.body.status);
      expect(friend.body).toHaveProperty('cheerCount');
      expect(friend.body.rules).toHaveProperty('shortfallRule');
      expect(friend.body.rules).toHaveProperty('surplusRule');
      expect(friend.body.rules).toHaveProperty('appliedRule');
      expect(friend.body.recommendedAmounts).toEqual([]);
      expect(friend.body).not.toHaveProperty('progressPercent');

      // 종료 뒤 확인 - 주인공용 조회: 처리 기준 · 정정 입구
      const owner = await request(FUNDING_URL)
        .get(`/api/v1/fundings/${EXPIRED_FUNDING_ID}`)
        .set('X-Member-Id', OWNER_ID)
        .expect(200);
      for (const key of ['status', 'totalReported', 'targetAmount', 'progressPercent', 'rules', 'closedAt', 'correctionUntil', 'correctable']) {
        expect(owner.body).toHaveProperty(key);
      }
    });

    it('내부 호출 토큰 불일치 시 401 INTERNAL_TOKEN_INVALID 반환', async () => {
      const res = await closeExpired('wrong-token').expect(401);

      expect(res.body).toHaveProperty('code', 'INTERNAL_TOKEN_INVALID');
    });

    it('실패(5xx) 시 다음 주기에 남은 것을 다시 처리해도 멱등으로 정상 응답', async () => {
      // 준비: 첫 호출에서 저장소 장애 주입(5xx). 장애 해제 뒤 다음 주기 호출이 남은 건을 따라잡음
      const failed = await closeExpired(INTERNAL_TOKEN);
      expect(failed.status).toBeGreaterThanOrEqual(500);

      const retried = await closeExpired(INTERNAL_TOKEN).expect(200);
      expect(retried.body).toHaveProperty('closedCount');
    });
  });
});
