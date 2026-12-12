/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-탈퇴삭제.puml
 * API 명세: docs/design/api/funding-api.yaml (POST /internal/v1/fundings/member-deletions)
 * 변환 규칙: alt · else 분기 = it 1개, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 호출자는 member(S1-b, X-Internal-Token)
 * 내부 호출 토큰 · 시험 데이터는 환경변수로 받음. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'contract-internal-token';

/** 펀딩을 만든 적이 없는 회원 */
const NO_FUNDING_MEMBER_ID = process.env.CONTRACT_NO_FUNDING_MEMBER_ID || 'contract-no-funding-member';
/** 펀딩이 1건 이상 있는 탈퇴 회원 */
const WITHDRAWN_MEMBER_ID = process.env.CONTRACT_WITHDRAWN_MEMBER_ID || 'contract-withdrawn-member';
/** WITHDRAWN_MEMBER_ID 펀딩의 초대 토큰 (삭제 뒤 친구 링크 확인용) */
const WITHDRAWN_INVITE_TOKEN = process.env.CONTRACT_WITHDRAWN_INVITE_TOKEN || 'contractWithdrawnInvite0001';

const deletionPath = '/internal/v1/fundings/member-deletions';

/**
 * member가 탈퇴 직후 호출(2초, Retry 1회). 실패하면 member가 "삭제 대기"로 남기고 주기 작업에서 다시 요청.
 * 내부 호출 토큰 확인 (라우터 검증, 분기 아님).
 * 같은 회원으로 여러 번 와도 결과가 같음(멱등). 대상이 없어도 성공 응답.
 * 진행 중 펀딩이 있을 때 친구 링크 처리 방식은 유저스토리 14장 확인 대기
 * -> 지금은 즉시 삭제 후 링크는 "찾을 수 없어요" [검증 전 가설].
 * share의 사진 · 카드는 share 주기 작업이 S2(photo-key-status)로 삭제된 펀딩을 확인해 지움(결과적 일관성).
 * 측정 기록의 펀딩 ID는 개인 식별 정보가 아니므로 통계용으로 남김 [아키 판단].
 */
describe('funding - 탈퇴 회원 펀딩 데이터 삭제 요청 처리 (S1-b, 내부 시퀀스) NFR-SYS-070 · NFR-23', () => {
  it('펀딩 없음(이미 삭제됨 · 만든 적 없음) 시 빈 목록 · 삭제 건수 0과 200 반환', async () => {
    const res = await request(BASE_URL)
      .post(deletionPath)
      .set('X-Internal-Token', INTERNAL_TOKEN)
      .send({ memberId: NO_FUNDING_MEMBER_ID })
      .expect(200);

    expect(res.body).toHaveProperty('deletedFundingIds', []);
    expect(res.body).toHaveProperty('deletedCount', 0);
  });

  /**
   * 회원의 모든 상태 펀딩을 행 잠금 후 받을 곳 -> 신고 · 정정 이력 -> 펀딩 순으로 행 삭제(초대 토큰도 함께 사라짐).
   * 측정 기록에는 탈퇴 삭제 건수만 남김(회원 ID 제외).
   */
  it('펀딩 있음 시 받을 곳 · 신고 · 펀딩 삭제 후 삭제한 펀딩 ID 목록 · 건수와 200 반환', async () => {
    const res = await request(BASE_URL)
      .post(deletionPath)
      .set('X-Internal-Token', INTERNAL_TOKEN)
      .send({ memberId: WITHDRAWN_MEMBER_ID })
      .expect(200);

    expect(Array.isArray(res.body.deletedFundingIds)).toBe(true);
    expect(typeof res.body.deletedCount).toBe('number');
    expect(res.body.deletedCount).toBeGreaterThanOrEqual(1);
    expect(res.body.deletedFundingIds).toHaveLength(res.body.deletedCount);

    // 삭제 뒤 친구 링크는 볼 수 없음
    await request(BASE_URL).get(`/api/v1/invitations/${WITHDRAWN_INVITE_TOKEN}`).expect(404);
  });
});
