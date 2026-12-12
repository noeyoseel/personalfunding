/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-보냈어요신고.puml
 * API 명세: docs/design/api/funding-api.yaml (POST /api/v1/invitations/{inviteToken}/reports)
 * 변환 규칙: alt · else 분기 = it 1개, 중첩 alt = describe(재귀), opt = it 1개, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 친구는 로그인 없음(초대 토큰만)
 * 시험 데이터(초대 토큰 · 신고 ID)는 시드 데이터로 준비하고 환경변수로 넘김. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OPEN_INVITE_TOKEN = process.env.CONTRACT_OPEN_INVITE_TOKEN || 'contractOpenInviteToken0001';
const PAUSED_INVITE_TOKEN = process.env.CONTRACT_PAUSED_INVITE_TOKEN || 'contractPausedInviteToken01';
const CLOSED_INVITE_TOKEN = process.env.CONTRACT_CLOSED_INVITE_TOKEN || 'contractClosedInviteToken01';
/** 남은 금액이 작아 다음 신고로 목표에 닿는 진행 중 펀딩 */
const NEAR_GOAL_INVITE_TOKEN = process.env.CONTRACT_NEAR_GOAL_INVITE_TOKEN || 'contractNearGoalInviteTok01';
/** 종료 전에 이미 저장된 신고 ID (CLOSED_INVITE_TOKEN 펀딩 소속) */
const SAVED_BEFORE_CLOSE_REPORT_ID =
  process.env.CONTRACT_SAVED_BEFORE_CLOSE_REPORT_ID || '00000000-0000-4000-8000-0000000000a1';
/** 진행 중 펀딩에 이미 저장된 신고 ID (OPEN_INVITE_TOKEN 펀딩 소속) */
const EXISTING_REPORT_ID = process.env.CONTRACT_EXISTING_REPORT_ID || '00000000-0000-4000-8000-0000000000a2';
const NEW_REPORT_ID = process.env.CONTRACT_NEW_REPORT_ID || '00000000-0000-4000-8000-0000000000a3';

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

/** ReportCreateResponse. 모인 %는 넣지 않음 (FR-27 미승인, review D6 · D7 담당자 결정 2026-12-11) */
function expectReportCreateResponse(res: HttpResult): void {
  expect(res.body).toHaveProperty('reportId');
  expect(res.body).toHaveProperty('editToken');
  expect(res.body).toHaveProperty('cheerCount');
  expect(res.body).toHaveProperty('closed');
  expect(typeof res.body.reportId).toBe('string');
  expect(typeof res.body.editToken).toBe('string');
  expect(typeof res.body.cheerCount).toBe('number');
  expect(typeof res.body.closed).toBe('boolean');
  expect(res.body).not.toHaveProperty('progressPercent');
}

const reportsPath = (inviteToken: string): string => `/api/v1/invitations/${inviteToken}/reports`;

/**
 * 웹 앱이 신고 ID(UUID)를 만들어 브라우저 저장소에 먼저 보관한 뒤 보냄(재시도 시 같은 ID).
 * 수정 토큰 = HMAC(서버 비밀키, 신고 ID). 저장하지 않고 매번 같은 값으로 다시 만들 수 있어
 * 응답이 유실되어 다시 보내도 같은 신고 ID면 같은 수정 토큰을 돌려줌 [아키 판단].
 * Gateway: 신고 경로 요청 횟수 제한 적용.
 * 요청 모델 검증(신고 ID 형식, 별명 1 ~ 10자, 금액 숫자) 실패 시 422 VALIDATION_FAILED. 연락처 등 다른 항목은 받지 않음 (NFR-11).
 * 단일 트랜잭션 + 펀딩 행 잠금 (NFR-03, 패턴 정의서 6.3): 같은 펀딩의 다른 신고 · 마감 작업은 대기.
 * 동시 신고가 와도 합계 누락 · 중복 0건, 종료는 1번.
 */
describe('funding - "보냈어요" 신고 -> 합계 -> 목표 도달 자동 종료 (내부 시퀀스) UFR-JOIN-060 · 070 · 090, UFR-FUND-100', () => {
  it('펀딩 없음 · 작성 중 · 멈춤 · 정리됨 시 404 FUNDING_UNAVAILABLE 반환', async () => {
    const res = await request(BASE_URL)
      .post(reportsPath(PAUSED_INVITE_TOKEN))
      .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 30000 })
      .expect(404);

    expectError(res, ['FUNDING_UNAVAILABLE']);
  });

  /** 종료 기록 뒤 도착한 신고. 같은 신고 ID 조회 후 트랜잭션은 되돌림 */
  describe('종료 · 마감 시각 지남 (종료 기록 뒤 도착)', () => {
    it('종료 · 마감 시각 지남 시 같은 신고 ID 조회를 거쳐 200(재전송) 또는 409 반환', async () => {
      const res = await request(BASE_URL)
        .post(reportsPath(CLOSED_INVITE_TOKEN))
        .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 30000 });

      expect([200, 409]).toContain(res.status);
    });

    it('같은 신고 ID가 종료 전에 이미 저장됨(재전송) 시 기존 결과("저장됨" 유지)와 200 반환', async () => {
      const res = await request(BASE_URL)
        .post(reportsPath(CLOSED_INVITE_TOKEN))
        .send({ reportId: SAVED_BEFORE_CLOSE_REPORT_ID, nickname: '지수', amount: 30000 })
        .expect(200);

      expectReportCreateResponse(res);
      expect(res.body.reportId).toBe(SAVED_BEFORE_CLOSE_REPORT_ID);
    });

    /** 저장하지 않음 (FR-17 · DE-03). 안내: "펀딩은 끝났어요. 이미 보냈다면 주인공에게 직접 알려 주세요" */
    it('새 신고 시 저장하지 않고 409 FUNDING_CLOSED 반환', async () => {
      const res = await request(BASE_URL)
        .post(reportsPath(CLOSED_INVITE_TOKEN))
        .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 30000 })
        .expect(409);

      expectError(res, ['FUNDING_CLOSED']);
    });
  });

  describe('진행 중 + 마감 전', () => {
    it('진행 중 + 마감 전 시 같은 신고 ID 조회를 거쳐 200 · 201 · 409 · 422 · 503 중 하나 반환', async () => {
      const res = await request(BASE_URL)
        .post(reportsPath(OPEN_INVITE_TOKEN))
        .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 30000 });

      expect([200, 201, 409, 422, 503]).toContain(res.status);
    });

    it('같은 신고 ID 있음(두 번 누름 · 재전송) 시 합계를 두 번 더하지 않고 첫 응답과 같은 수정 토큰과 200 반환', async () => {
      const first = await request(BASE_URL)
        .post(reportsPath(OPEN_INVITE_TOKEN))
        .send({ reportId: EXISTING_REPORT_ID, nickname: '지수', amount: 30000 });

      const res = await request(BASE_URL)
        .post(reportsPath(OPEN_INVITE_TOKEN))
        .send({ reportId: EXISTING_REPORT_ID, nickname: '지수', amount: 30000 })
        .expect(200);

      expectReportCreateResponse(res);
      expect(res.body.editToken).toBe(first.body.editToken);
    });

    /**
     * 신고 검증: 별명 필수, 1원 이상 · 공통 상한 이하(목표 금액 기준 아님, ADR-017),
     * 친구 신고 수 < 인원 상한.
     */
    describe('새 신고', () => {
      it('새 신고 시 신고 검증을 거쳐 201 · 409 · 422 · 503 중 하나 반환', async () => {
        const res = await request(BASE_URL)
          .post(reportsPath(OPEN_INVITE_TOKEN))
          .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 30000 });

        expect([201, 409, 422, 503]).toContain(res.status);
      });

      it('검증 실패 시 422 NICKNAME_REQUIRED · INVALID_AMOUNT 또는 409 PARTICIPANT_LIMIT 반환', async () => {
        const res = await request(BASE_URL)
          .post(reportsPath(OPEN_INVITE_TOKEN))
          .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 0 });

        expect([409, 422]).toContain(res.status);
        expectError(res, ['NICKNAME_REQUIRED', 'INVALID_AMOUNT', 'PARTICIPANT_LIMIT']);
      });

      /**
       * 신고 저장(처음 신고 금액 = 금액, 종류 "친구 신고"). 신고 ID 유일 제약 = 두 번째 방어선.
       * 합계 + 금액, 친구 신고 수 + 1, 목표 도달 판단(합계 >= 목표).
       * 측정 기록: 신고 시각, 신고 금액 ÷ 1인 부담 비율. 별명 · 금액 원래 값 제외 (NFR-21).
       */
      describe('통과', () => {
        it('통과 시 신고 저장 · 합계 갱신 후 커밋 결과에 따라 201 또는 503 반환', async () => {
          const res = await request(BASE_URL)
            .post(reportsPath(OPEN_INVITE_TOKEN))
            .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 30000 });

          expect([201, 503]).toContain(res.status);
        });

        /**
         * UFR-FUND-100. 상태 "종료(목표 도달)"는 진행 중일 때만 1번 기록.
         * 받을 곳 숨김 + 삭제 기한(종료 + 7일) 기록. 측정 기록: 종료 시각, 종료 이유 "목표 도달", 마지막 모인 %.
         * 목표 도달 여부는 closed로만 알림.
         */
        it('목표 도달 옵션 활성화 시 펀딩 종료와 closed true로 201 반환', async () => {
          const res = await request(BASE_URL)
            .post(reportsPath(NEAR_GOAL_INVITE_TOKEN))
            .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 100000 })
            .expect(201);

          expectReportCreateResponse(res);
          expect(res.body.closed).toBe(true);
        });

        /** 같은 신고 ID로 다시 보내면 멱등. 안내: "저장되지 않았어요. 다시 눌러 주세요" */
        it('커밋 실패 시 503 SAVE_FAILED 반환', async () => {
          // DB 커밋 실패 상황은 구현 단계에서 저장소 장애 주입으로 재현함
          const res = await request(BASE_URL)
            .post(reportsPath(OPEN_INVITE_TOKEN))
            .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 30000 })
            .expect(503);

          expectError(res, ['SAVE_FAILED']);
        });

        it('커밋 성공 시 신고 ID · 수정 토큰 · 축하 인원 · 종료 여부와 201 반환 (no-store)', async () => {
          const res = await request(BASE_URL)
            .post(reportsPath(OPEN_INVITE_TOKEN))
            .send({ reportId: NEW_REPORT_ID, nickname: '지수', amount: 30000 })
            .expect(201);

          expectReportCreateResponse(res);
          expect(res.body.reportId).toBe(NEW_REPORT_ID);
          expect(res.headers['cache-control']).toContain('no-store');
        });
      });
    });
  });
});
