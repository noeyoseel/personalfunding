/**
 * 원본 시퀀스: docs/design/sequence/inner/member-회원탈퇴.puml
 * API 명세: docs/design/api/member-api.yaml (DELETE /api/v1/members/me)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 전제: Gateway가 JWT를 검증한 뒤 X-Member-Id를 넣어 준다고 보고 직접 헤더로 보냄.
 *       funding(E) · 카카오 로그인(E)은 테스트 대역(stub).
 * 규칙: 회원 삭제 + 삭제 대기 기록 추가는 한 트랜잭션. 삭제 대기 기록은 회원 ID만 가짐(개인정보 없음).
 * 규칙: funding 삭제 실패 · 카카오 연결 끊기 실패여도 탈퇴 응답은 204.
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const BASE_URL = process.env.MEMBER_SERVICE_URL || 'http://localhost:8081';
const WITHDRAW_PATH = '/api/v1/members/me';

const withdraw = (memberId: string) => request(BASE_URL).delete(WITHDRAW_PATH).set('X-Member-Id', memberId);

describe('member - 회원 탈퇴 · 펀딩 데이터 삭제 요청 (NFR-SYS-070, NFR-23, S1-b)', () => {
  describe('회원 삭제 + 삭제 대기 기록 (한 트랜잭션)', () => {
    it('회원 없음(이미 탈퇴) 시 멱등으로 204 반환', async () => {
      const res = await withdraw(randomUUID()).expect(204);

      expect(res.body).toEqual({});
    });

    describe('회원 있음', () => {
      // 준비: 카카오 로그인으로 회원을 만들고 그 회원 ID(sub)를 X-Member-Id로 사용

      describe('펀딩 데이터 삭제 요청 (S1-b)', () => {
        it('funding 삭제 성공 시 삭제 대기 기록을 제거하고 204 반환', async () => {
          // funding 대역: 200 {deletedFundingIds, deletedCount}
          const res = await withdraw(randomUUID()).expect(204);

          expect(res.text).toBe('');
          // 이후 deletion-retry 주기 작업 응답의 remaining에 이 회원이 남지 않아야 함
        });

        it('funding 시간 초과 · 오류(재시도 뒤에도) 시 삭제 대기 기록(시도 횟수 +1)을 남기고도 204 반환', async () => {
          // funding 대역: 시간 초과 · 5xx. 남은 삭제는 주기 작업이 다시 요청함
          const res = await withdraw(randomUUID()).expect(204);

          expect(res.text).toBe('');
        });
      });

      /**
       * 카카오 연결 끊기는 최선 노력. 실패해도 탈퇴는 완료 처리하고 경고 로그만 남김.
       * 다시 로그인하면 새 회원으로 만듦(카카오 회원 번호 · 닉네임은 즉시 삭제됨).
       */
      it('카카오 연결 끊기 실패 시에도 탈퇴는 완료되어 204 반환', async () => {
        // 카카오 대역: 연결 끊기 시간 초과 또는 실패
        const memberId = randomUUID();
        const res = await withdraw(memberId).expect(204);

        expect(res.text).toBe('');
        // 같은 회원 ID로 다시 탈퇴해도 멱등 204 (회원은 이미 삭제됨)
        await withdraw(memberId).expect(204);
      });
    });
  });
});
