/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-친구용요약조회.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   GET /api/v1/invitations/{inviteToken}, POST /api/v1/invitations/{inviteToken}/amount-check,
 *   POST /api/v1/invitations/{inviteToken}/events
 * 변환 규칙: alt · else 분기 = it 1개, opt = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 친구는 로그인 없음(초대 토큰만)
 * D-04(2026-12-11): 친구용 응답에서 progressPercent 제거. 친구용 응답에 % assertion을 넣지 않음(없음만 확인)
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OPEN_INVITE_TOKEN = process.env.CONTRACT_OPEN_INVITE_TOKEN || 'contractOpenInviteToken0001';
const PAUSED_INVITE_TOKEN = process.env.CONTRACT_PAUSED_INVITE_TOKEN || 'contractPausedInviteToken01';
const CLOSED_INVITE_TOKEN = process.env.CONTRACT_CLOSED_INVITE_TOKEN || 'contractClosedInviteToken01';
const UNKNOWN_INVITE_TOKEN = 'contractUnknownInviteToken1';
/** 공통 상한(설정값)보다 큰 금액 */
const OVER_PUBLIC_MAX_AMOUNT = Number(process.env.CONTRACT_OVER_PUBLIC_MAX_AMOUNT || '10000001');

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

/**
 * 친구는 로그인 없음. 초대 토큰으로만 펀딩을 찾음 (FR-18, AR-06).
 * 친구용 응답 모델에는 목표 금액 · 선물 가격 · 1인당 예상 부담액 · 개별 금액 · 친구 이름 필드 자체가 없음 (NFR-10, P6).
 * 응답은 캐시 금지(no-store) + noindex. 종료 직후 상태가 바로 보여야 함.
 */
describe('funding - 친구용 초대 요약 조회 · 보탤 금액 확인 (내부 시퀀스) UFR-JOIN-010 · 020 · 030 · 040', () => {
  describe('1. 초대 요약 조회 (JOIN-010 · 020 · 030)', () => {
    /** 외부 시퀀스 05와 같게 없음 · 멈춤을 구분하지 않음. 지급정지 안내는 웹 앱 고정 문구 */
    it('없음 · 작성 중 · 멈춤 · 정리됨 시 404 FUNDING_UNAVAILABLE 반환', async () => {
      const res = await request(BASE_URL).get(`/api/v1/invitations/${PAUSED_INVITE_TOKEN}`).expect(404);

      expectError(res, ['FUNDING_UNAVAILABLE']);
    });

    /**
     * 친구용 화면 값 계산
     * - 표시 상태: 진행 중이라도 마감 시각이 지났으면 "마감됐어요"로 봄(주기 작업 반영 전 틈을 화면에서 막음)
     * - 모인 %(progressPercent)는 넣지 않음 (FR-27 미승인, review D6 · D7 담당자 결정 2026-12-11)
     * - 축하 인원 = 친구 신고 수(주인공 몫 제외)
     * - 추천 금액(FR-14, AI 아님): 1인 부담 원래 값의 1/4 · 1/2 · 1배를 1만 원 단위 반올림, 최소 1만 원,
     *   목표 초과분은 목표로 낮춤, 같은 값 1개만. 진행 중일 때만 넣고 종료면 빈 배열
     */
    it('진행 중 · 종료 시 친구용 요약(목표 · 가격 · % 없음)과 200 반환 (no-store)', async () => {
      const res = await request(BASE_URL).get(`/api/v1/invitations/${OPEN_INVITE_TOKEN}`).expect(200);

      expect(['OPEN', 'CLOSED_GOAL', 'CLOSED_DEADLINE']).toContain(res.body.status);
      expect(typeof res.body.ownerNickname).toBe('string');
      expect(res.body.gift).toHaveProperty('name');
      expect(res.body.gift).toHaveProperty('photoUrl');
      expect(res.body.gift).toHaveProperty('shopUrl');
      expect(res.body.gift).not.toHaveProperty('price');
      expect(typeof res.body.cheerCount).toBe('number');
      expect(res.body.rules).toHaveProperty('shortfallRule');
      expect(res.body.rules).toHaveProperty('surplusRule');
      expect(typeof res.body.deadlineAt).toBe('string');
      expect(Array.isArray(res.body.recommendedAmounts)).toBe(true);
      // 친구용 응답에 없어야 하는 필드 (P6, NFR-10, D-04)
      ['targetAmount', 'progressPercent', 'perPersonAmount', 'totalReported', 'cheererNicknames'].forEach((field) => {
        expect(res.body).not.toHaveProperty(field);
      });
      expect(res.headers['cache-control']).toContain('no-store');

      const closed = await request(BASE_URL).get(`/api/v1/invitations/${CLOSED_INVITE_TOKEN}`).expect(200);
      expect(closed.body.recommendedAmounts).toEqual([]);
    });
  });

  /**
   * 형식 오류는 422 VALIDATION_FAILED, 펀딩 없음 · 작성 중 · 멈춤 · 정리됨은 404 FUNDING_UNAVAILABLE
   * (시퀀스에 alt 없이 메시지로만 표기됨).
   * 한도 설정(공통 상한, 공통 확인 금액, 펀딩별 하루 확인 상한)은 60초 메모리 보관.
   */
  describe('2. 보탤 금액 확인 (JOIN-040)', () => {
    const checkPath = (inviteToken: string): string => `/api/v1/invitations/${inviteToken}/amount-check`;

    it('진행 중 아님 시 409 FUNDING_CLOSED 반환', async () => {
      const res = await request(BASE_URL)
        .post(checkPath(CLOSED_INVITE_TOKEN))
        .send({ amount: 30000, method: 'CUSTOM' })
        .expect(409);

      expectError(res, ['FUNDING_CLOSED']);
    });

    /** 목표 금액과 무관한 공개 상수 기준 */
    it('금액이 공개 범위 밖(1원 미만 · 공통 상한 초과) 시 422 INVALID_AMOUNT 반환', async () => {
      const res = await request(BASE_URL)
        .post(checkPath(OPEN_INVITE_TOKEN))
        .send({ amount: OVER_PUBLIC_MAX_AMOUNT, method: 'CUSTOM' })
        .expect(422);

      expectError(res, ['INVALID_AMOUNT']);
    });

    /**
     * ADR-017 목표 금액 역산 방지. 결과는 한 비트(needsConfirm)뿐.
     * true 조건(하나라도): 금액 > 목표의 50% (FR-15, 딱 50%는 묻지 않음) / 금액 >= 공통 확인 금액(기본 10만 원)
     * / 하루 확인 횟수 > 상한(기본 150회) - 이때는 판단 없이 true.
     * 남은 금액 초과 안내는 남은 금액을 드러내므로 넣지 않음(담당자 확인 필요).
     * 가능 · 불가 · 남은 금액 초과를 구분해 알리지 않음. 측정 기록(금액 확인, 고른 방법 순서)은 횟수 집계에도 씀.
     */
    it('진행 중 시 확인 필요 여부 한 비트만 담아 200 반환 (no-store)', async () => {
      const res = await request(BASE_URL)
        .post(checkPath(OPEN_INVITE_TOKEN))
        .send({ amount: 30000, method: 'RECOMMENDED_2' })
        .expect(200);

      expect(typeof res.body.needsConfirm).toBe('boolean');
      expect(Object.keys(res.body)).toEqual(['needsConfirm']);
      expect(res.headers['cache-control']).toContain('no-store');
    });
  });

  /** v0.1 허용 목록 이벤트만. 허용 목록 밖이면 422 VALIDATION_FAILED (라우터 검증, 분기 아님) */
  describe('3. 화면 이벤트 기록 (UFR-JOIN-100 문의 창구 열람 등)', () => {
    /** 측정 기록(이벤트 이름, 시각, 펀딩 ID), 개인정보 없음. 펀딩 유무와 관계없이 같은 응답 */
    it('펀딩 있음 옵션 활성화 시 측정 기록 후 202 반환 (없는 펀딩도 같은 202)', async () => {
      await request(BASE_URL)
        .post(`/api/v1/invitations/${OPEN_INVITE_TOKEN}/events`)
        .send({ event: 'ABUSE_CONTACT_OPENED' })
        .expect(202);

      await request(BASE_URL)
        .post(`/api/v1/invitations/${UNKNOWN_INVITE_TOKEN}/events`)
        .send({ event: 'ABUSE_CONTACT_OPENED' })
        .expect(202);
    });
  });
});
