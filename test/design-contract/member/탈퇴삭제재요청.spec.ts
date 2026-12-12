/**
 * 원본 시퀀스: docs/design/sequence/inner/member-탈퇴삭제재요청.puml
 * API 명세: docs/design/api/member-api.yaml (POST /internal/v1/members/jobs/deletion-retry)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 전제: funding(E)은 테스트 대역(stub). 삭제 대기 기록(회원 ID, 시도 횟수)이 미리 들어 있음.
 * 규칙: 내부 호출 토큰 불일치 시 401 {code: INTERNAL_TOKEN_INVALID}
 *       (시퀀스의 검증 문장이며 alt가 아니라서 분기 수에 넣지 않음)
 * 규칙: 시도 횟수 상한으로 포기하지 않음(개인정보 삭제 의무). 알림 기준 12회 · 한 번에 100건은 설정값.
 */
import request from 'supertest';

const BASE_URL = process.env.MEMBER_SERVICE_URL || 'http://localhost:8081';
const JOB_PATH = '/internal/v1/members/jobs/deletion-retry';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'test-internal-token';

const runJob = () => request(BASE_URL).post(JOB_PATH).set('X-Internal-Token', INTERNAL_TOKEN);

describe('member - 삭제 대기 펀딩 데이터 삭제 재요청 (주기 작업, NFR-SYS-070, S1-b)', () => {
  describe('삭제 대기 1건마다 funding에 삭제 요청', () => {
    it('삭제 대기 여러 건 반복 시 응답이 {succeeded, failed, remaining} 정수이고 처리 건수는 최대 100건', async () => {
      const res = await runJob().expect(200);

      expect(Number.isInteger(res.body.succeeded)).toBe(true);
      expect(Number.isInteger(res.body.failed)).toBe(true);
      expect(Number.isInteger(res.body.remaining)).toBe(true);
      expect(res.body.succeeded + res.body.failed).toBeLessThanOrEqual(100);
    });

    it('삭제 성공(이미 지워진 경우 포함) 시 삭제 대기 기록을 제거하고 succeeded에 반영', async () => {
      // funding 대역: 200 {deletedFundingIds, deletedCount}
      const res = await runJob().expect(200);

      expect(res.body.succeeded).toBeGreaterThanOrEqual(1);
      expect(res.body).toHaveProperty('remaining');
    });

    describe('삭제 실패(시간 초과 · 5xx)', () => {
      it('실패 시 시도 횟수 +1 · 마지막 실패 시각을 기록하고 failed · remaining에 반영', async () => {
        // funding 대역: 시간 초과 · 5xx. 포기하지 않고 다음 주기(5분 뒤)에 다시 처리
        const res = await runJob().expect(200);

        expect(res.body.failed).toBeGreaterThanOrEqual(1);
        expect(res.body.remaining).toBeGreaterThanOrEqual(res.body.failed);
      });

      it('시도 횟수 12회 이상(약 1시간 실패) 시 "탈퇴 삭제 지연" 오류 로그(회원 ID만)를 남기고 계속 재시도', async () => {
        // 삭제 대기 기록의 시도 횟수를 12로 준비. 로그 수집기로 "탈퇴 삭제 지연" 1줄 확인(개인정보 없음)
        const res = await runJob().expect(200);

        expect(res.body.failed).toBeGreaterThanOrEqual(1);
        // 포기하지 않음: 처리 뒤에도 남은 건수에 포함
        expect(res.body.remaining).toBeGreaterThanOrEqual(1);
      });
    });
  });
});
