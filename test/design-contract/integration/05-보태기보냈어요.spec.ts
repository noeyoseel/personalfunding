/**
 * 원본 시퀀스: docs/design/sequence/outer/05-보태기보냈어요.puml
 * API 명세: docs/design/api/funding-api.yaml (invitations/**, internal pause)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: funding을 직접 호출함. 키 관리(KMS) · 친구의 송금 앱은 테스트 대역(stub) 또는 호출 없음.
 *       요청 횟수 제한(429)은 Gateway가 하는 일이라 GATEWAY_URL(로컬 프록시 기본 8080)로 호출함.
 * 규칙: 친구는 로그인이 없음. 초대 토큰(경로) + 신고 ID · 수정 토큰(X-Edit-Token)으로 식별함.
 * 규칙: 친구용 응답에는 목표 금액 · 선물 가격 · 1인당 부담액 · 개별 금액 · 친구 이름 · 모인 정도(%) 필드가 없음.
 *       (D-04: progressPercent 제거. cheerCount는 유지. 주인공용 응답의 %는 유지)
 * 규칙: 송금은 서비스를 거치지 않음(NFR-13). 서비스는 결제 · 정산 · 돈 보관을 하지 않으며 송금 결과를 받지 않음.
 * 규칙: 모든 응답 Cache-Control: no-store. 금액 확인 응답은 "확인 필요" 한 비트만(목표 금액 역산 방지, ADR-017).
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const GATEWAY_URL = process.env.GATEWAY_URL || 'http://localhost:8080';

const OPEN_TOKEN = 'q8Zr3LmN0aXv5TcY2kPw7d';
const CLOSED_TOKEN = 'closedTokenAbcdefghijkl1';
const PAUSED_TOKEN = 'pausedTokenAbcdefghijkl1';
const LINK_TOKEN = OPEN_TOKEN;
const ACCOUNT_TOKEN = 'accountTokenAbcdefghijk1';
const UNKNOWN_TOKEN = 'unknownTokenAbcdefghijkl';
const FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';
const EXISTING_REPORT_ID = '7e6d5c4b-3a29-4180-9f7e-6d5c4b3a2918';
const EDIT_TOKEN = 'edit-token-for-test';

// 친구용 응답에 없어야 하는 필드 (NFR-10, FR-27 미승인, D-04)
const FRIEND_FORBIDDEN_FIELDS = [
  'targetAmount',
  'price',
  'perPersonAmount',
  'progressPercent',
  'totalReported',
  'friendNames',
  'cheererNicknames',
];

const invitation = (token: string) => request(FUNDING_URL).get(`/api/v1/invitations/${token}`);
const amountCheck = (token: string, amount: number, method = 'CUSTOM') =>
  request(FUNDING_URL).post(`/api/v1/invitations/${token}/amount-check`).send({ amount, method });
const createReport = (token: string, body: Record<string, unknown>) =>
  request(FUNDING_URL).post(`/api/v1/invitations/${token}/reports`).send(body);
const receiver = (token: string) => request(FUNDING_URL).get(`/api/v1/invitations/${token}/receiver`);

describe('F5 보태기 · 송금 완료 신고 - 외부 시퀀스 (UFR-JOIN-010 ~ 100, AFR-FUND-010)', () => {
  describe('가입 없이 초대 보기 · 추천 금액 (UFR-JOIN-010 ~ 030)', () => {
    it('진행 중 시 200 {status: OPEN, ownerNickname, gift, cheerCount, rules, deadlineAt, recommendedAmounts[]} 반환하고 모인 %는 없음', async () => {
      const res = await invitation(OPEN_TOKEN).expect(200);

      expect(res.headers['cache-control']).toContain('no-store');
      expect(res.body.status).toBe('OPEN');
      for (const key of ['ownerNickname', 'gift', 'cheerCount', 'rules', 'deadlineAt', 'recommendedAmounts']) {
        expect(res.body).toHaveProperty(key);
      }
      expect(Array.isArray(res.body.recommendedAmounts)).toBe(true);
      for (const key of ['name', 'photoUrl', 'shopUrl']) {
        expect(res.body.gift).toHaveProperty(key);
      }
      for (const forbidden of FRIEND_FORBIDDEN_FIELDS) {
        expect(res.body).not.toHaveProperty(forbidden);
      }
    });

    it('종료(목표 도달 · 마감) 시 200 {status: CLOSED_GOAL | CLOSED_DEADLINE, rules, recommendedAmounts: []} 반환', async () => {
      const res = await invitation(CLOSED_TOKEN).expect(200);

      expect(['CLOSED_GOAL', 'CLOSED_DEADLINE']).toContain(res.body.status);
      expect(res.body).toHaveProperty('rules');
      expect(res.body.recommendedAmounts).toEqual([]);
    });

    it('없는 토큰 · 작성 중 · 멈춤 · 정리됨 시 구분 없이 404 FUNDING_UNAVAILABLE 반환', async () => {
      for (const token of [UNKNOWN_TOKEN, PAUSED_TOKEN]) {
        const res = await invitation(token).expect(404);
        expect(res.body).toHaveProperty('code', 'FUNDING_UNAVAILABLE');
      }
    });

    describe('이미 신고한 친구가 다시 열기 (UFR-JOIN-070 · 080)', () => {
      const myReport = (token: string, reportId: string, editToken: string) =>
        request(FUNDING_URL).get(`/api/v1/invitations/${token}/reports/${reportId}`).set('X-Edit-Token', editToken);

      it('이미 신고한 친구가 다시 여는 옵션 활성화 시 신고 ID와 수정 토큰으로 내 신고를 조회', async () => {
        const res = await myReport(OPEN_TOKEN, EXISTING_REPORT_ID, EDIT_TOKEN);

        expect([200, 403, 404]).toContain(res.status);
      });

      it('내 신고이면 200 {reportId, nickname, amount, editable} 반환', async () => {
        const res = await myReport(OPEN_TOKEN, EXISTING_REPORT_ID, EDIT_TOKEN).expect(200);

        for (const key of ['reportId', 'nickname', 'amount', 'editable']) {
          expect(res.body).toHaveProperty(key);
        }
      });

      it('수정 토큰 불일치 시 403 EDIT_TOKEN_MISMATCH 반환', async () => {
        const res = await myReport(OPEN_TOKEN, EXISTING_REPORT_ID, 'wrong-edit-token').expect(403);

        expect(res.body).toHaveProperty('code', 'EDIT_TOKEN_MISMATCH');
      });

      it('신고 없음 · 볼 수 없는 펀딩 시 404 REPORT_NOT_FOUND | FUNDING_UNAVAILABLE 반환', async () => {
        const res = await myReport(OPEN_TOKEN, randomUUID(), EDIT_TOKEN).expect(404);

        expect(['REPORT_NOT_FOUND', 'FUNDING_UNAVAILABLE']).toContain(res.body.code);
      });
    });
  });

  describe('보탤 금액 정하기 · 송금 앱으로 보내기 (UFR-JOIN-040 · 050)', () => {
    /**
     * 목표의 50% 초과 · 공통 확인 금액(10만 원) 이상 · 펀딩별 하루 확인 상한 초과 중 하나면 needsConfirm true.
     * 남은 금액 초과 안내는 넣지 않음(남은 금액 노출).
     */
    describe('금액 확인', () => {
      it('진행 중 시 200 {needsConfirm}만 반환하고 목표 금액 · 남은 금액은 노출하지 않음', async () => {
        const res = await amountCheck(OPEN_TOKEN, 10000, 'RECOMMENDED_1').expect(200);

        expect(Object.keys(res.body)).toEqual(['needsConfirm']);
        expect(typeof res.body.needsConfirm).toBe('boolean');
      });

      describe('needsConfirm 값에 따른 안내', () => {
        it('needsConfirm이 true이면 "이 금액이 맞나요?" 확인 창을 띄우도록 큰 금액에서 true 반환', async () => {
          const res = await amountCheck(OPEN_TOKEN, 100000).expect(200);

          expect(res.body.needsConfirm).toBe(true);
        });

        it('needsConfirm이 false이면 확인 없이 다음 단계로 가도록 작은 금액에서 false 반환', async () => {
          const res = await amountCheck(OPEN_TOKEN, 5000).expect(200);

          expect(res.body.needsConfirm).toBe(false);
        });
      });

      it('금액 형식 오류 · 공개 범위 밖(1원 미만 · 공통 상한 초과) 시 422 VALIDATION_FAILED | INVALID_AMOUNT 반환', async () => {
        const res = await amountCheck(OPEN_TOKEN, 0).expect(422);

        expect(['VALIDATION_FAILED', 'INVALID_AMOUNT']).toContain(res.body.code);
      });

      it('종료 · 마감 시각 지남 시 409 FUNDING_CLOSED 반환', async () => {
        const res = await amountCheck(CLOSED_TOKEN, 10000).expect(409);

        expect(res.body).toHaveProperty('code', 'FUNDING_CLOSED');
      });

      it('없는 토큰 · 멈춤 시 404 FUNDING_UNAVAILABLE 반환', async () => {
        const res = await amountCheck(PAUSED_TOKEN, 10000).expect(404);

        expect(res.body).toHaveProperty('code', 'FUNDING_UNAVAILABLE');
      });
    });

    describe('받을 곳 조회 (요청 횟수 제한: IP + 초대 토큰 단위, 값은 설정)', () => {
      it('제한 초과 시 429 TOO_MANY_REQUESTS와 Retry-After 반환', async () => {
        // Gateway 설정의 제한 횟수보다 많이 연속 호출
        let last = await request(GATEWAY_URL).get(`/api/v1/invitations/${OPEN_TOKEN}/receiver`);
        for (let i = 0; i < 100 && last.status !== 429; i++) {
          last = await request(GATEWAY_URL).get(`/api/v1/invitations/${OPEN_TOKEN}/receiver`);
        }

        expect(last.status).toBe(429);
        expect(last.body).toHaveProperty('code', 'TOO_MANY_REQUESTS');
        expect(last.headers['retry-after']).toBeDefined();
      });

      describe('통과', () => {
        it('통과 시 funding이 받을 곳을 복호화해 조회하는 단계로 진행(진행 중일 때만 복호화)', async () => {
          const res = await receiver(OPEN_TOKEN);

          expect([200, 404, 409]).toContain(res.status);
        });

        it('진행 중 시 200 받을 곳 {type, ...}과 no-store 반환', async () => {
          const res = await receiver(LINK_TOKEN).expect(200);

          expect(res.headers['cache-control']).toContain('no-store');
          expect(['TRANSFER_LINK', 'BANK_ACCOUNT']).toContain(res.body.type);
          expect(res.body).toHaveProperty('guideCode');
        });

        it('종료 · 마감 시각 지남 · 인원 상한 시 409 FUNDING_CLOSED | PARTICIPANT_LIMIT 반환(받을 곳 표시 안 함)', async () => {
          const res = await receiver(CLOSED_TOKEN).expect(409);

          expect(['FUNDING_CLOSED', 'PARTICIPANT_LIMIT']).toContain(res.body.code);
          expect(res.body).not.toHaveProperty('accountNumber');
          expect(res.body).not.toHaveProperty('transferLink');
        });

        it('없는 토큰 · 멈춤 시 404 FUNDING_UNAVAILABLE 반환', async () => {
          const res = await receiver(PAUSED_TOKEN).expect(404);

          expect(res.body).toHaveProperty('code', 'FUNDING_UNAVAILABLE');
        });
      });
    });

    describe('송금 앱 열기 (송금은 서비스를 거치지 않음, NFR-13)', () => {
      it('송금 앱 링크 선택 시 받을 곳 응답에 transferLink가 있고 계좌 필드는 없음', async () => {
        const res = await receiver(LINK_TOKEN).expect(200);

        expect(res.body.type).toBe('TRANSFER_LINK');
        expect(typeof res.body.transferLink).toBe('string');
        expect(res.body).not.toHaveProperty('accountNumber');
      });

      it('계좌번호 선택 시 받을 곳 응답에 bankCode, bankName, accountNumber, holderName, holderNameNoticeCode가 있음', async () => {
        const res = await receiver(ACCOUNT_TOKEN).expect(200);

        expect(res.body.type).toBe('BANK_ACCOUNT');
        for (const key of ['bankCode', 'bankName', 'accountNumber', 'holderName', 'holderNameNoticeCode']) {
          expect(res.body).toHaveProperty(key);
        }
      });
    });
  });

  describe('"보냈어요" 신고 (UFR-JOIN-060 · 070 · 090, UFR-FUND-100)', () => {
    /**
     * 서버 처리: 펀딩 행 잠금 -> 종료 여부 확인 -> 신고 저장(신고 ID 중복 무시) -> 합계 갱신
     * -> 목표 도달 시 즉시 종료 + 받을 곳 숨김 -> 측정 기록. 한 트랜잭션.
     */
    const reportBody = (reportId = randomUUID()) => ({ reportId, nickname: '지우', amount: 10000 });

    it('저장(첫 요청) 시 201 {reportId, editToken, cheerCount, closed}와 no-store 반환', async () => {
      const body = reportBody();
      const res = await createReport(OPEN_TOKEN, body).expect(201);

      expect(res.headers['cache-control']).toContain('no-store');
      expect(res.body.reportId).toBe(body.reportId);
      expect(typeof res.body.editToken).toBe('string');
      expect(typeof res.body.cheerCount).toBe('number');
      expect(typeof res.body.closed).toBe('boolean');
    });

    it('같은 신고 ID 재전송 시 200으로 이전 결과(reportId, editToken) 그대로 반환하고 중복 저장하지 않음', async () => {
      const body = reportBody();
      const first = await createReport(OPEN_TOKEN, body).expect(201);
      const second = await createReport(OPEN_TOKEN, body).expect(200);

      expect(second.body.reportId).toBe(first.body.reportId);
      expect(second.body.editToken).toBe(first.body.editToken);
      expect(second.body.cheerCount).toBe(first.body.cheerCount);
    });

    it('이미 종료됨 · 참여 인원 상한 시 409 FUNDING_CLOSED | PARTICIPANT_LIMIT 반환(신고 저장 안 됨)', async () => {
      const res = await createReport(CLOSED_TOKEN, reportBody()).expect(409);

      expect(['FUNDING_CLOSED', 'PARTICIPANT_LIMIT']).toContain(res.body.code);
    });

    it('별명 없음 · 금액 범위 위반 시 422 NICKNAME_REQUIRED | INVALID_AMOUNT 반환', async () => {
      const res = await createReport(OPEN_TOKEN, { reportId: randomUUID(), nickname: '', amount: 0 }).expect(422);

      expect(['NICKNAME_REQUIRED', 'INVALID_AMOUNT']).toContain(res.body.code);
    });

    it('없는 토큰 · 멈춤 시 404 FUNDING_UNAVAILABLE 반환', async () => {
      const res = await createReport(PAUSED_TOKEN, reportBody()).expect(404);

      expect(res.body).toHaveProperty('code', 'FUNDING_UNAVAILABLE');
    });

    it('커밋 실패 시 503 SAVE_FAILED 반환하고 같은 신고 ID로 다시 보내면 처리됨', async () => {
      // 준비: 저장 단계에서 DB 커밋 실패를 일으키는 장애 주입
      const body = reportBody();
      const failed = await createReport(OPEN_TOKEN, body).expect(503);
      expect(failed.body).toHaveProperty('code', 'SAVE_FAILED');

      const retried = await createReport(OPEN_TOKEN, body);
      expect([200, 201]).toContain(retried.status);
    });
  });

  describe('종료 전 내 신고 수정 (UFR-JOIN-080, P1)', () => {
    it('금액을 잘못 쓴 옵션 활성화 시 수정 토큰으로 PATCH하면 200 {reportId, closed} 또는 정의된 오류 반환(합계 재계산)', async () => {
      const res = await request(FUNDING_URL)
        .patch(`/api/v1/invitations/${OPEN_TOKEN}/reports/${EXISTING_REPORT_ID}`)
        .set('X-Edit-Token', EDIT_TOKEN)
        .send({ nickname: '지우', amount: 12000 });

      expect([200, 403, 404, 409, 422]).toContain(res.status);
      if (res.status === 200) {
        expect(res.body).toHaveProperty('reportId');
        expect(res.body).toHaveProperty('closed');
      } else {
        expect([
          'EDIT_TOKEN_MISMATCH',
          'FUNDING_UNAVAILABLE',
          'REPORT_NOT_FOUND',
          'FUNDING_CLOSED',
          'EDIT_LIMIT_REACHED',
          'NICKNAME_REQUIRED',
          'INVALID_AMOUNT',
        ]).toContain(res.body.code);
      }
    });
  });

  describe('문제 펀딩 신고하기 (UFR-JOIN-100, P1)', () => {
    it('친구가 사칭 의심 옵션 활성화 시 ABUSE_CONTACT_OPENED 측정 기록만 남기고 202 반환', async () => {
      await request(FUNDING_URL)
        .post(`/api/v1/invitations/${OPEN_TOKEN}/events`)
        .send({ event: 'ABUSE_CONTACT_OPENED' })
        .expect(202);
    });
  });

  describe('신고 받은 펀딩 멈추기 (AFR-FUND-010, P1)', () => {
    it('운영자 내부 절차 옵션 활성화 시 200 {fundingId, status: PAUSED, changedAt} 반환(받을 곳 숨김)', async () => {
      const res = await request(FUNDING_URL)
        .post(`/internal/v1/fundings/${FUNDING_ID}/pause`)
        .set('X-Internal-Token', process.env.INTERNAL_TOKEN || 'test-internal-token')
        .set('X-Operator-Id', 'operator-1')
        .send({ reasonCode: 'IMPERSONATION_SUSPECTED', memo: '사칭 신고 접수' })
        .expect(200);

      expect(res.body.fundingId).toBe(FUNDING_ID);
      expect(res.body.status).toBe('PAUSED');
      expect(res.body).toHaveProperty('changedAt');
    });
  });
});
