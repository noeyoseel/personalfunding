/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-신고수정.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   GET /api/v1/invitations/{inviteToken}/reports/{reportId}, PATCH /api/v1/invitations/{inviteToken}/reports/{reportId}
 * 변환 규칙: alt · else 분기 = it 1개, 중첩 alt = describe(재귀), opt = it 1개, 비즈니스 규칙 note = JSDoc
 * 호출 대상: funding 서비스 직접(BASE_URL). 친구는 로그인 없음(초대 토큰 + X-Edit-Token)
 * 수정 토큰은 신고 응답으로 받는 값. 테스트에서는 환경변수 또는 지역 변수의 시험값만 씀(실제 비밀값 아님)
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

const OPEN_INVITE_TOKEN = process.env.CONTRACT_OPEN_INVITE_TOKEN || 'contractOpenInviteToken0001';
const PAUSED_INVITE_TOKEN = process.env.CONTRACT_PAUSED_INVITE_TOKEN || 'contractPausedInviteToken01';
const CLOSED_INVITE_TOKEN = process.env.CONTRACT_CLOSED_INVITE_TOKEN || 'contractClosedInviteToken01';
const NEAR_GOAL_INVITE_TOKEN = process.env.CONTRACT_NEAR_GOAL_INVITE_TOKEN || 'contractNearGoalInviteTok01';
/** OPEN_INVITE_TOKEN 펀딩의 내 신고와 그 수정 토큰 */
const MY_REPORT_ID = process.env.CONTRACT_MY_REPORT_ID || '00000000-0000-4000-8000-0000000000b1';
const MY_EDIT_TOKEN = process.env.CONTRACT_MY_EDIT_TOKEN || 'contract-edit-token-b1';
/** 수정 횟수가 상한(기본 3회)에 닿은 신고와 그 수정 토큰 */
const EDIT_LIMIT_REPORT_ID = process.env.CONTRACT_EDIT_LIMIT_REPORT_ID || '00000000-0000-4000-8000-0000000000b2';
const EDIT_LIMIT_EDIT_TOKEN = process.env.CONTRACT_EDIT_LIMIT_EDIT_TOKEN || 'contract-edit-token-b2';
/** 종료 펀딩(CLOSED_INVITE_TOKEN)의 신고와 그 수정 토큰 */
const CLOSED_REPORT_ID = process.env.CONTRACT_CLOSED_REPORT_ID || '00000000-0000-4000-8000-0000000000b3';
const CLOSED_EDIT_TOKEN = process.env.CONTRACT_CLOSED_EDIT_TOKEN || 'contract-edit-token-b3';
/** 목표 근처 펀딩(NEAR_GOAL_INVITE_TOKEN)의 신고와 그 수정 토큰 */
const NEAR_GOAL_REPORT_ID = process.env.CONTRACT_NEAR_GOAL_REPORT_ID || '00000000-0000-4000-8000-0000000000b4';
const NEAR_GOAL_EDIT_TOKEN = process.env.CONTRACT_NEAR_GOAL_EDIT_TOKEN || 'contract-edit-token-b4';
const UNKNOWN_REPORT_ID = '00000000-0000-4000-8000-0000000000bf';
const WRONG_EDIT_TOKEN = 'contract-edit-token-wrong';

interface HttpResult {
  status: number;
  body: Record<string, unknown>;
}

function expectError(res: HttpResult, codes: readonly string[]): void {
  expect(res.body).toHaveProperty('code');
  expect(res.body).toHaveProperty('message');
  expect(codes).toContain(res.body.code);
}

/** ReportUpdateResponse. 모인 %는 넣지 않음 (FR-27 미승인, review D6 · D7 담당자 결정 2026-12-11) */
function expectReportUpdateResponse(res: HttpResult): void {
  expect(res.body).toHaveProperty('reportId');
  expect(res.body).toHaveProperty('closed');
  expect(typeof res.body.reportId).toBe('string');
  expect(typeof res.body.closed).toBe('boolean');
  expect(res.body).not.toHaveProperty('progressPercent');
}

const reportPath = (inviteToken: string, reportId: string): string =>
  `/api/v1/invitations/${inviteToken}/reports/${reportId}`;

/**
 * 수정 입구는 신고한 같은 휴대폰 · 같은 브라우저에만 있음(브라우저 저장소의 신고 ID · 수정 토큰).
 * 수정 토큰 확인 = HMAC(서버 비밀키, 신고 ID)를 다시 만들어 상수 시간 비교 (funding-보냈어요신고).
 */
describe('funding - 내 신고 조회 · 종료 전 내 신고 수정 (내부 시퀀스) UFR-JOIN-070 · 080 · 090, UFR-FUND-100', () => {
  describe('1. 내 신고 조회 (다시 열었을 때 "이미 보냈어요", UFR-JOIN-070)', () => {
    it('토큰 불일치 시 403 EDIT_TOKEN_MISMATCH 반환', async () => {
      const res = await request(BASE_URL)
        .get(reportPath(OPEN_INVITE_TOKEN, MY_REPORT_ID))
        .set('X-Edit-Token', WRONG_EDIT_TOKEN)
        .expect(403);

      expectError(res, ['EDIT_TOKEN_MISMATCH']);
    });

    it('신고 없음 · 볼 수 없는 펀딩(없음 · 작성 중 · 멈춤 · 정리됨) 시 404 REPORT_NOT_FOUND 또는 FUNDING_UNAVAILABLE 반환', async () => {
      const res = await request(BASE_URL)
        .get(reportPath(PAUSED_INVITE_TOKEN, MY_REPORT_ID))
        .set('X-Edit-Token', MY_EDIT_TOKEN)
        .expect(404);

      expectError(res, ['REPORT_NOT_FOUND', 'FUNDING_UNAVAILABLE']);
    });

    /** 수정 가능 판단 = 진행 중 + 마감 전. 본인 신고만, Cache-Control: no-store */
    it('내 신고 시 별명 · 금액 · 수정 가능 여부와 200 반환 (no-store)', async () => {
      const res = await request(BASE_URL)
        .get(reportPath(OPEN_INVITE_TOKEN, MY_REPORT_ID))
        .set('X-Edit-Token', MY_EDIT_TOKEN)
        .expect(200);

      expect(res.body).toHaveProperty('reportId', MY_REPORT_ID);
      expect(res.body).toHaveProperty('nickname');
      expect(res.body).toHaveProperty('amount');
      expect(res.body).toHaveProperty('editable');
      expect(typeof res.body.nickname).toBe('string');
      expect(typeof res.body.amount).toBe('number');
      expect(typeof res.body.editable).toBe('boolean');
      expect(res.headers['cache-control']).toContain('no-store');
    });
  });

  describe('2. 신고 수정 (UFR-JOIN-080)', () => {
    /** 남의 신고는 고칠 수 없음 */
    it('토큰 불일치 시 403 EDIT_TOKEN_MISMATCH 반환', async () => {
      const res = await request(BASE_URL)
        .patch(reportPath(OPEN_INVITE_TOKEN, MY_REPORT_ID))
        .set('X-Edit-Token', WRONG_EDIT_TOKEN)
        .send({ nickname: '지수', amount: 40000 })
        .expect(403);

      expectError(res, ['EDIT_TOKEN_MISMATCH']);
    });

    /** 펀딩 행 잠금 트랜잭션 안에서 신고(종류 "친구 신고")를 조회함 */
    describe('토큰 일치', () => {
      it('토큰 일치 시 펀딩 행 잠금 후 200 · 404 · 409 · 422 중 하나 반환', async () => {
        const res = await request(BASE_URL)
          .patch(reportPath(OPEN_INVITE_TOKEN, MY_REPORT_ID))
          .set('X-Edit-Token', MY_EDIT_TOKEN)
          .send({ nickname: '지수', amount: 40000 });

        expect([200, 404, 409, 422]).toContain(res.status);
      });

      it('신고 없음 · 볼 수 없는 펀딩 시 404 REPORT_NOT_FOUND 또는 FUNDING_UNAVAILABLE 반환', async () => {
        const res = await request(BASE_URL)
          .patch(reportPath(OPEN_INVITE_TOKEN, UNKNOWN_REPORT_ID))
          .set('X-Edit-Token', process.env.CONTRACT_UNKNOWN_REPORT_EDIT_TOKEN || 'contract-edit-token-bf')
          .send({ nickname: '지수', amount: 40000 })
          .expect(404);

        expectError(res, ['REPORT_NOT_FOUND', 'FUNDING_UNAVAILABLE']);
      });

      /** 안내: "펀딩이 끝나 고칠 수 없어요. 주인공에게 알려 주세요" */
      it('종료 · 마감 시각 지남 시 409 FUNDING_CLOSED 반환', async () => {
        const res = await request(BASE_URL)
          .patch(reportPath(CLOSED_INVITE_TOKEN, CLOSED_REPORT_ID))
          .set('X-Edit-Token', CLOSED_EDIT_TOKEN)
          .send({ nickname: '지수', amount: 40000 })
          .expect(409);

        expectError(res, ['FUNDING_CLOSED']);
      });

      /** 신고의 수정 횟수 >= 설정값(기본 3회, ADR-017). 안내: "더 고칠 수 없어요. 주인공에게 알려 주세요" */
      it('수정 횟수 상한 도달 시 409 EDIT_LIMIT_REACHED 반환', async () => {
        const res = await request(BASE_URL)
          .patch(reportPath(OPEN_INVITE_TOKEN, EDIT_LIMIT_REPORT_ID))
          .set('X-Edit-Token', EDIT_LIMIT_EDIT_TOKEN)
          .send({ nickname: '지수', amount: 40000 })
          .expect(409);

        expectError(res, ['EDIT_LIMIT_REACHED']);
      });

      /** 새 값 검증: 별명 1 ~ 10자, 1원 이상 · 공통 상한 이하, 목표 금액 기준 아님 */
      describe('진행 중', () => {
        it('진행 중 시 새 값 검증을 거쳐 200 또는 422 반환', async () => {
          const res = await request(BASE_URL)
            .patch(reportPath(OPEN_INVITE_TOKEN, MY_REPORT_ID))
            .set('X-Edit-Token', MY_EDIT_TOKEN)
            .send({ nickname: '지수', amount: 40000 });

          expect([200, 422]).toContain(res.status);
        });

        it('검증 실패 시 422 NICKNAME_REQUIRED 또는 INVALID_AMOUNT 반환', async () => {
          const res = await request(BASE_URL)
            .patch(reportPath(OPEN_INVITE_TOKEN, MY_REPORT_ID))
            .set('X-Edit-Token', MY_EDIT_TOKEN)
            .send({ nickname: '', amount: 0 })
            .expect(422);

          expectError(res, ['NICKNAME_REQUIRED', 'INVALID_AMOUNT']);
        });

        /**
         * 신고 변경(금액 · 별명, 수정 횟수 + 1, 처음 신고 금액은 그대로) + 정정 이력(종류 "친구 수정") 추가 전용.
         * 합계 = 합계 - 이전 금액 + 새 금액. 수정 금액은 주인공 화면 · 목표 도달 판정에 반영.
         * 2초 이내 본인 화면 반영.
         */
        describe('통과', () => {
          it('통과 시 신고 변경 · 합계 재계산 후 신고 ID · 종료 여부와 200 반환', async () => {
            const res = await request(BASE_URL)
              .patch(reportPath(OPEN_INVITE_TOKEN, MY_REPORT_ID))
              .set('X-Edit-Token', MY_EDIT_TOKEN)
              .send({ nickname: '지수', amount: 40000 })
              .expect(200);

            expectReportUpdateResponse(res);
            expect(res.body.reportId).toBe(MY_REPORT_ID);
          });

          /** 상태 "종료(목표 도달)", 받을 곳 숨김 + 삭제 기한(종료 + 7일), 측정 기록(종료, 이유 "목표 도달") */
          it('목표 도달 옵션 활성화 시 펀딩 종료와 closed true로 200 반환', async () => {
            const res = await request(BASE_URL)
              .patch(reportPath(NEAR_GOAL_INVITE_TOKEN, NEAR_GOAL_REPORT_ID))
              .set('X-Edit-Token', NEAR_GOAL_EDIT_TOKEN)
              .send({ nickname: '지수', amount: 200000 })
              .expect(200);

            expectReportUpdateResponse(res);
            expect(res.body.closed).toBe(true);
          });
        });
      });
    });
  });
});
