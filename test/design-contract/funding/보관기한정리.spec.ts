/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-보관기한정리.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   POST /internal/v1/fundings/jobs/purge-receivers, POST /internal/v1/fundings/jobs/purge-expired
 * 변환 규칙: loop · opt = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 호출자는 5분 주기 작업 트리거(X-Internal-Token)
 * 내부 호출 토큰은 환경변수로 받는 시험값. 실제 비밀값을 적지 않음
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'contract-internal-token';

/**
 * 마감 종료와 같은 5분 주기 트리거 틀을 다시 씀 (UFR-FUND-110 틀, AR-10). 조건부 삭제라 멱등.
 * 내부 호출 토큰 확인 (라우터 검증, 분기 아님).
 * "종료 뒤 7일" 기준(날짜 vs 168시간)은 담당자 판단 대기 -> 삭제 기한 값만 바꾸면 되도록 기한 열로 둠.
 * 멈춘 펀딩의 받을 곳 삭제 보류 여부는 법률 자문 대기. 지금은 종료 펀딩과 같은 규칙 [검증 전 가설].
 * funding은 share를 호출하지 않음. share가 자기 주기 작업에서 photo-key-status(S2)로 사진 · 카드를 지움.
 */
describe('funding - 받을 곳 기한 삭제 · 보관 기간 정리 (내부 시퀀스) UFR-RECV-030 · NFR-SYS-070', () => {
  /** 외부 시퀀스 08. 삭제 기한 <= 기준 시각인 받을 곳 행 삭제(최대 건수) */
  describe('1. 받을 곳 기한 삭제 (외부 시퀀스 08)', () => {
    /** 삭제된 펀딩마다 측정 기록(받을 곳 기한 삭제 사실만, 값 제외) 1건 */
    it('삭제된 펀딩마다 측정 기록 반복 시나리오 시 삭제 건수 deletedCount와 200 반환', async () => {
      const res = await request(BASE_URL)
        .post('/internal/v1/fundings/jobs/purge-receivers')
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);

      expect(res.body).toHaveProperty('deletedCount');
      expect(typeof res.body.deletedCount).toBe('number');
      expect(res.body.deletedCount).toBeGreaterThanOrEqual(0);
    });
  });

  /**
   * 외부 시퀀스 10. 보관 기간(신고 기록 보관 기간, 값 미정 · 종료 뒤 1년 안)은 설정 저장소 값.
   * 대상: 보관 기간 지난 종료 펀딩(최대 건수).
   */
  describe('2. 보관 기간 지난 신고 기록 · 펀딩 정리 (외부 시퀀스 10)', () => {
    /**
     * 신고 · 정정 이력 삭제(별명 · 금액 원기록). 펀딩 개인 식별 항목(선물 이름 · 사진 키 · 쇼핑몰 주소 · 회원 ID) 삭제,
     * 상태 PURGED(정리됨). 통계용 금액 · 상태 · 시각만 남김 [아키 판단].
     */
    it('대상 있음 옵션 활성화 시 신고 기록 삭제 · 펀딩 PURGED 처리 후 purgedCount와 200 반환', async () => {
      const res = await request(BASE_URL)
        .post('/internal/v1/fundings/jobs/purge-expired')
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);

      expect(res.body).toHaveProperty('purgedCount');
      expect(typeof res.body.purgedCount).toBe('number');
      expect(res.body.purgedCount).toBeGreaterThanOrEqual(0);
    });
  });
});
