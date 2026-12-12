/**
 * 원본 시퀀스: docs/design/sequence/outer/10-탈퇴보관기간삭제.puml
 * API 명세: docs/design/api/member-api.yaml, docs/design/api/funding-api.yaml, docs/design/api/share-api.yaml
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: Gateway를 거치지 않고 각 서비스를 직접 호출하며 X-Member-Id 헤더로 대신함.
 *       주기 작업 트리거(5분마다, 단일 트리거, 모두 멱등)는 테스트가 직접 호출함.
 * 규칙: 탈퇴 때 회원은 즉시 삭제하고 삭제 대기 기록을 같은 트랜잭션으로 남김(S1-b). 응답은 funding 결과와 무관하게 204.
 * 규칙: 보관 기간(값은 설정, PRD 16장 22번)이 지난 신고 기록은 삭제하고 펀딩 식별 항목도 지워 상태는 PURGED.
 * 규칙: 사진 · 카드 정리(S2)는 funding이 확인해 준 결과만 믿고 지우며, 실패하면 아무것도 지우지 않고 skipped: true.
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const MEMBER_URL = process.env.MEMBER_SERVICE_URL || 'http://localhost:8081';
const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const SHARE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'test-internal-token';

const withdraw = (memberId: string) => request(MEMBER_URL).delete('/api/v1/members/me').set('X-Member-Id', memberId);
const job = (baseUrl: string, path: string) => request(baseUrl).post(path).set('X-Internal-Token', INTERNAL_TOKEN);

describe('F10 탈퇴 · 보관 기간 삭제 - 외부 시퀀스 (NFR-SYS-070, NFR-23)', () => {
  describe('탈퇴 (서비스 간 호출 S1-b)', () => {
    it('삭제 성공(이미 지웠으면 deletedCount 0) 시 삭제 대기 기록을 제거하고 204 반환', async () => {
      // funding 대역 또는 실제 funding: 200 {deletedFundingIds, deletedCount}
      const memberId = randomUUID();
      await withdraw(memberId).expect(204);
      // 이미 지운 회원이 다시 탈퇴 요청해도 멱등
      await withdraw(memberId).expect(204);
    });

    it('funding 호출 실패(시간 초과 · 오류) 시 삭제 대기 기록을 남기고도 204 반환', async () => {
      // funding 대역: 시간 초과 또는 5xx. 이 기록은 아래 주기 작업이 다시 요청함
      await withdraw(randomUUID()).expect(204);
    });
  });

  describe('주기 작업 (5분마다, 단일 트리거, 모두 멱등)', () => {
    it('5분 주기마다 탈퇴 삭제 재요청 · 보관 기간 정리 · 사진 · 카드 정리를 차례로 처리하고 각각 정해진 응답을 반환', async () => {
      // 탈퇴 삭제 재요청
      const retry = await job(MEMBER_URL, '/internal/v1/members/jobs/deletion-retry').expect(200);
      for (const key of ['succeeded', 'failed', 'remaining']) {
        expect(Number.isInteger(retry.body[key])).toBe(true);
      }

      // 보관 기간 지난 신고 · 별명 정리
      const purge = await job(FUNDING_URL, '/internal/v1/fundings/jobs/purge-expired').expect(200);
      expect(Number.isInteger(purge.body.purgedCount)).toBe(true);

      // 사진 · 카드 정리 (결과 형태는 아래 두 분기에서 자세히 확인함)
      const cleanup = await job(SHARE_URL, '/internal/v1/share/jobs/photo-cleanup').expect(200);
      for (const key of ['deletedCards', 'deletedPhotos', 'failed']) {
        expect(Number.isInteger(cleanup.body[key])).toBe(true);
      }
      expect(typeof cleanup.body.skipped).toBe('boolean');
    });

    describe('사진 · 카드 정리 (서비스 간 호출 S2)', () => {
      it('조회 성공 시 exists = false 펀딩의 카드와 쓰이지 않는 사진을 지우고 {deletedCards, deletedPhotos, failed, skipped: false} 반환', async () => {
        // funding 대역: 200 {items[{photoKey, referenced, fundingIds, fundingStatus, deleted}], fundings[{fundingId, exists, status}]}
        const res = await job(SHARE_URL, '/internal/v1/share/jobs/photo-cleanup').expect(200);

        expect(res.body.skipped).toBe(false);
        expect(res.body.deletedCards).toBeGreaterThanOrEqual(1);
        expect(res.body.deletedPhotos).toBeGreaterThanOrEqual(1);
        // 삭제된 펀딩의 마무리 카드는 친구용 카드 조회에서 404 CLOSING_CARD_NOT_FOUND
      });

      it('실패(시간 초과 · 오류) 시 아무것도 지우지 않고 {deletedCards: 0, deletedPhotos: 0, failed: 0, skipped: true}로 200 반환', async () => {
        // funding 대역: 시간 초과 또는 5xx. 다음 주기에 다시 시도
        const res = await job(SHARE_URL, '/internal/v1/share/jobs/photo-cleanup').expect(200);

        expect(res.body).toEqual({ deletedCards: 0, deletedPhotos: 0, failed: 0, skipped: true });
      });
    });
  });
});
