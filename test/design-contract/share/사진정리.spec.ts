/**
 * 원본 시퀀스: docs/design/sequence/inner/share-사진정리.puml
 * API 명세: docs/design/api/share-api.yaml (POST /internal/v1/share/jobs/photo-cleanup)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 전제: funding(E) photo-key-status(S2) · 객체 저장소(E) · CDN(E)은 테스트 대역(stub).
 * 규칙: 내부 호출 토큰 불일치 시 401 {code: INTERNAL_TOKEN_INVALID}
 *       (시퀀스의 검증 문장이며 alt가 아니라서 분기 수에 넣지 않음)
 * 규칙: 삭제 대상 = GIFT 사진(어느 펀딩도 참조하지 않고 업로드 24시간 지남),
 *       카드(fundings에서 exists=false), PURCHASE 사진(어느 카드에도 연결되지 않고 24시간 지남).
 *       확인 결과에 없는 키는 지우지 않음(모를 땐 남김).
 * 규칙: 사진 1장 · 카드 1건 단위로 독립 처리. 사진 · 카드가 모두 없으면 S2 호출 없이 0건 응답.
 */
import request from 'supertest';

const BASE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const JOB_PATH = '/internal/v1/share/jobs/photo-cleanup';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'test-internal-token';

const runJob = () => request(BASE_URL).post(JOB_PATH).set('X-Internal-Token', INTERNAL_TOKEN);

describe('share - 쓰이지 않은 사진 · 삭제된 펀딩의 사진 · 카드 정리 (주기 작업, NFR-SYS-070, NFR-23, S2)', () => {
  describe('참조 · 상태 확인 (S2 일괄)', () => {
    it('funding 시간 초과 · 오류(재시도 뒤에도) 시 아무것도 지우지 않고 skipped: true 반환', async () => {
      // funding 대역: 시간 초과 또는 5xx
      const res = await runJob().expect(200);

      expect(res.body).toEqual({ deletedCards: 0, deletedPhotos: 0, failed: 0, skipped: true });
    });

    describe('funding 200', () => {
      it('funding 200 시 삭제 대상을 골라 정리하고 {deletedCards, deletedPhotos, failed, skipped: false} 반환', async () => {
        // funding 대역: 200 {items[{photoKey, referenced, fundingIds, fundingStatus, deleted}], fundings[{fundingId, exists, status}]}
        const res = await runJob().expect(200);

        expect(res.body.skipped).toBe(false);
        for (const key of ['deletedCards', 'deletedPhotos', 'failed']) {
          expect(Number.isInteger(res.body[key])).toBe(true);
        }
      });

      describe('삭제 (사진 1장 · 카드 1건 단위로 독립 처리)', () => {
        it('삭제할 카드마다 카드를 삭제하고 deletedCards에 반영(exists=false 펀딩의 카드)', async () => {
          // 준비: funding이 exists=false로 답하는 펀딩의 마무리 카드 N건
          const res = await runJob().expect(200);

          expect(res.body.deletedCards).toBeGreaterThanOrEqual(1);
        });

        it('삭제할 사진마다 객체 삭제를 시도하고 deletedPhotos에 반영', async () => {
          // 준비: 24시간 지난 미연결 사진 N장
          const res = await runJob().expect(200);

          expect(res.body.deletedPhotos).toBeGreaterThanOrEqual(1);
        });

        describe('사진 객체 삭제 결과', () => {
          it('객체 삭제 성공 시 사진 메타를 삭제', async () => {
            // 객체 저장소 대역: 삭제 성공(없어도 성공). 이후 같은 사진 키는 메타에도 없어야 함
            const res = await runJob().expect(200);

            expect(res.body.failed).toBe(0);
          });

          it('객체 삭제 실패 시 메타를 남겨 다음 주기에 다시 시도하고 failed에 반영', async () => {
            // 객체 저장소 대역: 삭제 실패. 경고 로그에는 사진 키만 남김
            const res = await runJob().expect(200);

            expect(res.body.failed).toBeGreaterThanOrEqual(1);
          });
        });
      });

      it('지운 사진이 있으면 CDN 캐시 무효화를 1회 요청하고, 무효화가 실패해도 200 반환', async () => {
        // CDN 대역: 무효화 시간 초과 · 실패. 원본은 이미 지워졌고 캐시 만료(최대 1일) 뒤 사라짐
        const res = await runJob().expect(200);

        expect(res.body.deletedPhotos).toBeGreaterThanOrEqual(1);
        expect(res.body.skipped).toBe(false);
      });
    });
  });
});
