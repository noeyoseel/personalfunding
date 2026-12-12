/**
 * 원본 시퀀스: docs/design/sequence/outer/03-받을곳연결펀딩열기.puml
 * API 명세: docs/design/api/funding-api.yaml
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: Gateway를 거치지 않고 funding을 직접 호출하며 X-Member-Id 헤더로 대신함. 키 관리(KMS)는 테스트 대역(stub).
 * 규칙: 서비스 간 호출 없음. 받을 곳은 funding 수취정보 모듈만 다룸. 모든 응답 Cache-Control: no-store.
 * 규칙: 열기 요청은 재검사(목표 금액 범위 · 진행 중 1건 · 1년 1번), 상태 "진행 중", 초대 토큰(128비트 이상) 발급.
 *       두 번 눌러도 1건이며 다시 누름도 200(멱등, Idempotency-Key).
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const OWNER_ID = '3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11';
const DRAFT_FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';
const OPEN_FUNDING_ID = '1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f';

const asOwner = (method: 'get' | 'put' | 'patch' | 'post', path: string) =>
  request(FUNDING_URL)[method](path).set('X-Member-Id', OWNER_ID);
const receiverPath = (fundingId: string) => `/api/v1/fundings/${fundingId}/receiver`;
const futureIso = (hours: number) => new Date(Date.now() + hours * 3600 * 1000).toISOString();

describe('F3 받을 곳 연결 · 펀딩 열기 - 외부 시퀀스 (UFR-RECV-010 · 020, UFR-FUND-050 ~ 090)', () => {
  describe('송금 앱 링크 연결 (UFR-RECV-010)', () => {
    // D-12: 허용 호스트(qr.kakaopay.com) 밖이면 UNSUPPORTED_LINK_HOST(toss.me 등). 시퀀스는 한 분기로 묶음
    it('형식 오류 · 허용 안 된 호스트 · 확인 체크 없음 시 422 INVALID_LINK | UNSUPPORTED_LINK_HOST | SELF_CHECK_REQUIRED 반환', async () => {
      const res = await asOwner('put', receiverPath(DRAFT_FUNDING_ID))
        .send({ type: 'TRANSFER_LINK', transferLink: 'https://toss.me/minji', ownerConfirmed: true })
        .expect(422);

      expect(['INVALID_LINK', 'UNSUPPORTED_LINK_HOST', 'SELF_CHECK_REQUIRED']).toContain(res.body.code);
    });

    it('열린 뒤(작성 중 아님) 시 409 FUNDING_ALREADY_OPEN 반환', async () => {
      const res = await asOwner('put', receiverPath(OPEN_FUNDING_ID))
        .send({ type: 'TRANSFER_LINK', transferLink: 'https://qr.kakaopay.com/minji', ownerConfirmed: true })
        .expect(409);

      expect(res.body).toHaveProperty('code', 'FUNDING_ALREADY_OPEN');
    });

    it('저장 시 200 {type, maskedValue, deleted: false} 반환(no-store, 원문 링크는 응답에 없음)', async () => {
      const res = await asOwner('put', receiverPath(DRAFT_FUNDING_ID))
        .send({ type: 'TRANSFER_LINK', transferLink: 'https://qr.kakaopay.com/minji', ownerConfirmed: true })
        .expect(200);

      expect(res.headers['cache-control']).toContain('no-store');
      expect(res.body.type).toBe('TRANSFER_LINK');
      expect(typeof res.body.maskedValue).toBe('string');
      expect(res.body.deleted).toBe(false);
      expect(res.body).not.toHaveProperty('transferLink');
    });
  });

  describe('대체 계좌번호 등록 (UFR-RECV-020)', () => {
    it('"송금 앱을 쓸 수 없어요" 선택 옵션 활성화 시 계좌 정보를 받아 받을 곳 등록 요청을 처리', async () => {
      const res = await asOwner('put', receiverPath(DRAFT_FUNDING_ID)).send({
        type: 'BANK_ACCOUNT',
        bankCode: '088',
        accountNumber: '110123456789',
        holderName: '김민지',
      });

      expect([200, 422]).toContain(res.status);
    });

    it('계좌 형식 오류 · 받는 사람 이름 없음 시 422 INVALID_ACCOUNT 반환', async () => {
      const res = await asOwner('put', receiverPath(DRAFT_FUNDING_ID))
        .send({ type: 'BANK_ACCOUNT', bankCode: '088', accountNumber: 'abc', holderName: '' })
        .expect(422);

      expect(res.body).toHaveProperty('code', 'INVALID_ACCOUNT');
    });

    it('저장 시 200 {type, maskedValue, deleted: false} 반환하고 계좌번호 원문은 응답에 없음', async () => {
      const res = await asOwner('put', receiverPath(DRAFT_FUNDING_ID))
        .send({ type: 'BANK_ACCOUNT', bankCode: '088', accountNumber: '110123456789', holderName: '김민지' })
        .expect(200);

      expect(res.body.type).toBe('BANK_ACCOUNT');
      expect(typeof res.body.maskedValue).toBe('string');
      expect(res.body.maskedValue).not.toContain('110123456789');
      expect(res.body.deleted).toBe(false);
    });
  });

  describe('처리 기준 · 마감 시각 (UFR-FUND-050 · 060)', () => {
    it('마감 · 생일 범위 위반 시 422 BIRTHDAY_PASSED | BIRTHDAY_TOO_FAR | DEADLINE_IN_PAST | DEADLINE_AFTER_BIRTHDAY 반환', async () => {
      const res = await asOwner('patch', `/api/v1/fundings/${DRAFT_FUNDING_ID}/deadline`)
        .send({ birthday: '2020-01-01', deadlineAt: '2019-12-31T14:59:00Z' })
        .expect(422);

      expect(['BIRTHDAY_PASSED', 'BIRTHDAY_TOO_FAR', 'DEADLINE_IN_PAST', 'DEADLINE_AFTER_BIRTHDAY']).toContain(res.body.code);
    });

    it('처리 기준 저장 뒤 생일 · 마감 저장 시 각각 200 {shortfallRule, surplusRule} · {birthday, deadlineAt} 반환', async () => {
      const rules = await asOwner('patch', `/api/v1/fundings/${DRAFT_FUNDING_ID}/rules`)
        .send({ shortfallRule: 'OWNER_COVERS', surplusRule: 'SPEND_ON_GIFT' })
        .expect(200);
      expect(rules.body).toHaveProperty('shortfallRule', 'OWNER_COVERS');
      expect(rules.body).toHaveProperty('surplusRule', 'SPEND_ON_GIFT');

      const birthday = futureIso(24 * 7).slice(0, 10);
      const res = await asOwner('patch', `/api/v1/fundings/${DRAFT_FUNDING_ID}/deadline`)
        .send({ birthday, deadlineAt: futureIso(24 * 6) })
        .expect(200);

      expect(res.body).toHaveProperty('birthday');
      expect(res.body).toHaveProperty('deadlineAt');
    });
  });

  describe('마지막 확인 · 펀딩 열기 (UFR-FUND-070 · 090)', () => {
    const openRequest = (fundingId: string, body: Record<string, unknown>) =>
      asOwner('post', `/api/v1/fundings/${fundingId}/open`).set('Idempotency-Key', randomUUID()).send(body);

    it('빠진 항목 · 확인 체크 없음 · 목표 범위 위반 시 422 MISSING_ITEMS | RULE_ACK_REQUIRED | TARGET_OUT_OF_RANGE 반환', async () => {
      // 마지막 확인 화면 조회: 초안의 missingItems[] 확인
      const draft = await asOwner('get', `/api/v1/fundings/${DRAFT_FUNDING_ID}`).expect(200);
      expect(draft.body.status).toBe('DRAFT');
      expect(Array.isArray(draft.body.missingItems)).toBe(true);

      const res = await openRequest(DRAFT_FUNDING_ID, { ruleAcknowledged: false }).expect(422);

      expect(['MISSING_ITEMS', 'RULE_ACK_REQUIRED', 'TARGET_OUT_OF_RANGE']).toContain(res.body.code);
      if (res.body.code === 'MISSING_ITEMS') {
        expect(Array.isArray(res.body.missingFields)).toBe(true);
      }
    });

    it('다른 진행 중 펀딩 · 1년 1번 위반 · 마감 시각 지남 시 409 ACTIVE_FUNDING_EXISTS | YEARLY_LIMIT | DEADLINE_PASSED 반환', async () => {
      const res = await openRequest(DRAFT_FUNDING_ID, { ruleAcknowledged: true }).expect(409);

      expect(['ACTIVE_FUNDING_EXISTS', 'YEARLY_LIMIT', 'DEADLINE_PASSED']).toContain(res.body.code);
    });

    it('열림 시 200 {fundingId, status: OPEN, inviteToken, inviteUrl, grade, openedAt} 반환하며 두 번 눌러도 1건(멱등)', async () => {
      const key = randomUUID();
      const first = await asOwner('post', `/api/v1/fundings/${DRAFT_FUNDING_ID}/open`)
        .set('Idempotency-Key', key)
        .send({ ruleAcknowledged: true })
        .expect(200);

      for (const prop of ['fundingId', 'status', 'inviteToken', 'inviteUrl', 'grade', 'openedAt']) {
        expect(first.body).toHaveProperty(prop);
      }
      expect(first.body.status).toBe('OPEN');
      expect(first.body.inviteToken.length).toBeGreaterThanOrEqual(22); // 128비트 이상 URL 안전 문자열

      const second = await asOwner('post', `/api/v1/fundings/${DRAFT_FUNDING_ID}/open`)
        .set('Idempotency-Key', key)
        .send({ ruleAcknowledged: true })
        .expect(200);
      expect(second.body.inviteToken).toBe(first.body.inviteToken);
    });
  });

  describe('주인공 몫 먼저 채우기 (UFR-FUND-080, P1)', () => {
    const contribute = (amount: number, fundingId = OPEN_FUNDING_ID) =>
      asOwner('put', `/api/v1/fundings/${fundingId}/owner-contribution`).send({ amount });

    it('주인공 몫 넣기 옵션 활성화 시 내 몫 금액 입력으로 반영 요청을 처리', async () => {
      const res = await contribute(20000);

      expect([200, 409, 422]).toContain(res.status);
    });

    it('반영 시 200 {ownerContribution, totalReported, progressPercent, status} 반환(주인공용 응답)', async () => {
      const res = await contribute(20000).expect(200);

      for (const key of ['ownerContribution', 'totalReported', 'progressPercent', 'status']) {
        expect(res.body).toHaveProperty(key);
      }
    });

    it('금액 범위 위반(1원 미만 · 목표 금액 이상) 시 422 OWNER_SHARE_TOO_LARGE | INVALID_AMOUNT 반환', async () => {
      const res = await contribute(0).expect(422);

      expect(['OWNER_SHARE_TOO_LARGE', 'INVALID_AMOUNT']).toContain(res.body.code);
    });

    it('진행 중 아님 · 마감 지남 시 409 FUNDING_NOT_OPEN | FUNDING_CLOSED 반환', async () => {
      const res = await contribute(20000, DRAFT_FUNDING_ID).expect(409);

      expect(['FUNDING_NOT_OPEN', 'FUNDING_CLOSED']).toContain(res.body.code);
    });
  });
});
