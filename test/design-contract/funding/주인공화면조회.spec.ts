/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-주인공화면조회.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   GET /internal/v1/fundings/active (S1-a, 내부), GET /api/v1/fundings/{fundingId}
 * 변환 규칙: alt · else 분기 = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 표기: 분기(alt · else · opt · loop)는 it, 분기가 하나도 없는 구간의 기본 흐름은 test 로 구분함
 * 호출 대상: funding 서비스 직접(BASE_URL). 공개 경로는 X-Member-Id, 내부 경로는 X-Internal-Token을 테스트가 붙임
 * 내부 호출 토큰 · 시험 데이터는 환경변수로 받음. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const INTERNAL_TOKEN = process.env.INTERNAL_TOKEN || 'contract-internal-token';

const OWNER_MEMBER_ID = process.env.CONTRACT_OWNER_MEMBER_ID || 'contract-owner-member';
const OTHER_MEMBER_ID = process.env.CONTRACT_OTHER_MEMBER_ID || 'contract-other-member';
const OPEN_FUNDING_ID = process.env.CONTRACT_OPEN_FUNDING_ID || '00000000-0000-4000-8000-000000000004';

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

describe('funding - 주인공 화면 조회 · 진행 중 펀딩 조회(S1-a) (내부 시퀀스) UFR-MEM-020 · UFR-JOIN-020 · UFR-FUND-070', () => {
  /**
   * member가 로그인 직후 호출. 내부 호출 토큰 불일치 시 401 INTERNAL_TOKEN_INVALID (라우터 검증, 분기 아님).
   * 이동 대상 판단:
   * - 진행 중 -> 주인공 펀딩 화면 (FUNDING_HOME)
   * - 종료 + 정정 기간(종료 뒤 7일) 안 -> 정정 입구가 있는 종료 화면 (CLOSED_CORRECTION)
   * - 그 밖 · 없음 -> 선물 올리기 화면 (GIFT_CREATE, fundingId null)
   * member 쪽 시간 제한 2초, 실패 시 member가 선물 올리기 화면으로 보냄.
   */
  describe('1. 로그인 직후 진행 중 펀딩 조회 (S1-a, 내부 호출)', () => {
    test('회원 ID로 조회하면 이동 대상(fundingId · status · nextRoute)과 200 반환', async () => {
      const res = await request(BASE_URL)
        .get('/internal/v1/fundings/active')
        .query({ memberId: OWNER_MEMBER_ID })
        .set('X-Internal-Token', INTERNAL_TOKEN)
        .expect(200);

      expect(res.body).toHaveProperty('fundingId');
      expect(res.body).toHaveProperty('status');
      expect(res.body).toHaveProperty('nextRoute');
      expect(['FUNDING_HOME', 'CLOSED_CORRECTION', 'GIFT_CREATE']).toContain(res.body.nextRoute);
      if (res.body.nextRoute === 'GIFT_CREATE') {
        expect(res.body.fundingId).toBeNull();
      }
    });
  });

  describe('2. 주인공 펀딩 화면 조회', () => {
    /** 다른 사람 펀딩의 존재를 알려 주지 않음 */
    it('없음 · 주인공 아님 시 404 FUNDING_NOT_FOUND 반환', async () => {
      const res = await request(BASE_URL)
        .get(`/api/v1/fundings/${OPEN_FUNDING_ID}`)
        .set('X-Member-Id', OTHER_MEMBER_ID)
        .expect(404);

      expectError(res, ['FUNDING_NOT_FOUND']);
    });

    /**
     * 주인공 화면 값 계산
     * - 모인 % = 합계 ÷ 목표 (100% 초과 그대로). 주인공 응답이므로 progressPercent 유지(D-04는 친구용만 제거)
     * - 정정 가능 여부 = 종료 + 7일 안 + "다 받았어요" 전
     * - 1인당 예상 부담액 · 목표 금액 포함(주인공 전용)
     * - 개별 금액은 넣지 않음(정정 화면에서만). 별명 목록은 친구 신고 · 확인 안 됨 제외
     * - 받을 곳 요약은 복호화하지 않은 종류 · 가림값. 미입력 · 삭제 뒤엔 receiver null
     */
    it('주인공 시 주인공용 화면 값과 200 반환 (no-store)', async () => {
      const res = await request(BASE_URL)
        .get(`/api/v1/fundings/${OPEN_FUNDING_ID}`)
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .expect(200);

      const fields = [
        'fundingId', 'status', 'gift', 'targetAmount', 'expectedFriendCount', 'perPersonAmount',
        'totalReported', 'progressPercent', 'ownerContribution', 'cheerCount', 'cheererNicknames',
        'rules', 'birthday', 'deadlineAt', 'grade', 'inviteUrl', 'receiver', 'missingItems',
        'closedAt', 'correctionUntil', 'correctable', 'receiptConfirmedAt',
      ];
      fields.forEach((field) => expect(res.body).toHaveProperty(field));
      expect(res.body.fundingId).toBe(OPEN_FUNDING_ID);
      expect(typeof res.body.totalReported).toBe('number');
      expect(typeof res.body.progressPercent).toBe('number');
      expect(typeof res.body.cheerCount).toBe('number');
      expect(Array.isArray(res.body.cheererNicknames)).toBe(true);
      expect(typeof res.body.correctable).toBe('boolean');
      expect(res.headers['cache-control']).toContain('no-store');
    });
  });
});
