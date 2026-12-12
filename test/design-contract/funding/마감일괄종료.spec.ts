/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-마감일괄종료.puml
 * API 명세: docs/design/api/funding-api.yaml (POST /internal/v1/fundings/jobs/close-expired)
 * 변환 규칙: opt = it 1개, 중첩 loop = describe 안의 it 1개, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 호출자는 5분 간격 주기 작업 트리거(X-Internal-Token)
 * 내부 호출 토큰은 환경변수로 받는 시험값. 실제 비밀값을 적지 않음
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'contract-internal-token';
/** 마감 시각이 지난 진행 중 펀딩의 초대 토큰 (종료 뒤 친구 화면이 마감으로 보이는지 확인용) */
const EXPIRED_OPEN_INVITE_TOKEN = process.env.CONTRACT_EXPIRED_OPEN_INVITE_TOKEN || 'contractExpiredOpenInvite01';

const closeExpiredPath = '/internal/v1/fundings/jobs/close-expired';

/**
 * 5분 간격 단일 트리거. 내부망 호출 + 내부 호출 토큰. 외부 비공개 경로.
 * 내부 호출 토큰 불일치 시 401 INTERNAL_TOKEN_INVALID (라우터 검증, 분기 아님).
 * 조건부 갱신이라 여러 번 실행 · 겹쳐 실행해도 결과가 같음(멱등).
 * 서비스가 멈춘 동안 지난 마감도 재기동 뒤 다음 주기에 모두 처리 (10분 이내, NFR-03).
 * 조건부 종료: 상태 "진행 중" 이고 마감 시각 <= 기준 시각인 펀딩만 "종료(마감)".
 * "보냈어요" 트랜잭션이 행을 잠그고 있으면 기다리고, 그 사이 목표 도달로 종료됐으면 건너뜀
 * -> 목표 도달 · 마감 종료가 겹쳐도 종료는 1번만 기록.
 * 실패 시 트리거는 재시도하지 않고 다음 주기에 남은 건을 다시 처리함. 처리 건수 · 실패는 운영 로그(개인정보 없음).
 */
describe('funding - 마감 시각 일괄 종료 (내부 시퀀스) UFR-FUND-110', () => {
  /** 종료된 펀딩들의 받을 곳 숨김 + 삭제 기한(종료 + 7일) 기록 */
  describe('종료된 펀딩 있음', () => {
    it('종료된 펀딩 있음 옵션 활성화 시 마감 지난 펀딩을 종료하고 closedCount 1 이상과 200 반환', async () => {
      const res = await request(BASE_URL)
        .post(closeExpiredPath)
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);

      expect(res.body).toHaveProperty('closedCount');
      expect(typeof res.body.closedCount).toBe('number');
      expect(res.body.closedCount).toBeGreaterThanOrEqual(1);

      // 종료 뒤 친구 화면은 마감 상태로 보임(받을 곳 숨김 반영)
      const after = await request(BASE_URL).get(`/api/v1/invitations/${EXPIRED_OPEN_INVITE_TOKEN}/receiver`);
      expect(after.status).toBe(409);
    });

    /**
     * 측정 기록(종료 시각, 종료 이유 "마감", 마지막 모인 %)을 종료된 펀딩마다 1건씩 남김.
     * API 응답으로는 건수만 보이므로 종료 건수 = 시드한 마감 지난 진행 중 펀딩 수로 확인.
     * 측정 기록 건수 자체는 구현 단계 단위 시험에서 확인함.
     */
    it('종료된 펀딩마다 측정 기록 반복 시나리오 시 시드한 마감 지난 펀딩 수만큼 closedCount와 200 반환', async () => {
      const seededExpiredCount = Number(process.env.CONTRACT_EXPIRED_OPEN_COUNT || '3');

      const res = await request(BASE_URL)
        .post(closeExpiredPath)
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);

      expect(res.body).toHaveProperty('closedCount', seededExpiredCount);
    });
  });
});
