/**
 * 행위 계약 테스트 (design contract) - 실행하지 않는 참고 자료
 * 원본 시퀀스: docs/design/sequence/inner/funding-선물정보저장.puml
 * API 명세: docs/design/api/funding-api.yaml
 *   POST /api/v1/fundings, PATCH /api/v1/fundings/{fundingId}/gift,
 *   GET /api/v1/fundings/{fundingId}/burden-estimate, PATCH /api/v1/fundings/{fundingId}/target
 * 변환 규칙: alt · else 분기 = it 1개, == 구간 == = describe, 비즈니스 규칙 note = JSDoc
 * 표기: 분기(alt · else · opt · loop)는 it, 분기가 하나도 없는 구간의 기본 흐름은 test 로 구분함
 * 호출 대상: funding 서비스 직접(BASE_URL). Gateway가 JWT 검증 후 넣는 X-Member-Id 헤더를 테스트가 직접 붙임
 * 시험 데이터는 시드 데이터로 준비하고 환경변수로 넘김. 아래 기본값은 자리표시 값임
 */
import request from 'supertest';

const BASE_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';

/** 펀딩이 하나도 없는 회원 (새 초안) */
const NEW_MEMBER_ID = process.env.CONTRACT_NEW_MEMBER_ID || 'contract-new-member';
/** 작성 중 초안이 이미 있는 주인공 */
const OWNER_MEMBER_ID = process.env.CONTRACT_OWNER_MEMBER_ID || 'contract-owner-member';
/** 진행 중 펀딩이 있는 회원 */
const ACTIVE_MEMBER_ID = process.env.CONTRACT_ACTIVE_MEMBER_ID || 'contract-active-member';
const OTHER_MEMBER_ID = process.env.CONTRACT_OTHER_MEMBER_ID || 'contract-other-member';
const DRAFT_FUNDING_ID = process.env.CONTRACT_DRAFT_FUNDING_ID || '00000000-0000-4000-8000-000000000011';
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

function expectFundingCreateResponse(res: HttpResult): void {
  expect(res.body).toHaveProperty('fundingId');
  expect(res.body).toHaveProperty('status', 'DRAFT');
  expect(typeof res.body.fundingId).toBe('string');
}

/**
 * 주인공 요청. Gateway가 자체 토큰(JWT)을 검증하고 회원 ID를 내부 헤더(X-Member-Id)로 전달함.
 * 열기 전 펀딩은 "작성 중(DRAFT)" 상태로 서버에 저장함. DRAFT는 친구 응답 · 공개 요약 대상 아님.
 * 사진은 웹 앱이 share에 먼저 올려 받은 사진 키만 전달함(funding -> share 호출 없음).
 */
describe('funding - 펀딩 초안 · 선물 정보 · 목표 금액 저장 (내부 시퀀스) UFR-FUND-010 · 020 · 030 · 040', () => {
  /** 개설 한도(진행 중 1건, 생일 펀딩 간격 365일)는 열기 때 한 번 더 검사함 */
  describe('1. 펀딩 초안 만들기', () => {
    const body = { occasion: 'BIRTHDAY', ownerNickname: '민지' };

    it('진행 중 펀딩 있음 · 1년 안에 이미 엶 시 409 상태 오류 반환', async () => {
      const res = await request(BASE_URL)
        .post('/api/v1/fundings')
        .set('X-Member-Id', ACTIVE_MEMBER_ID)
        .send(body)
        .expect(409);

      expectError(res, ['ACTIVE_FUNDING_EXISTS', 'YEARLY_LIMIT']);
    });

    it('작성 중 초안 있음(다시 들어옴) 시 기존 초안과 200 반환', async () => {
      const res = await request(BASE_URL)
        .post('/api/v1/fundings')
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send(body)
        .expect(200);

      // 회원당 초안 1건
      expectFundingCreateResponse(res);
    });

    it('새 초안 시 DRAFT 펀딩 생성과 201 반환', async () => {
      const res = await request(BASE_URL)
        .post('/api/v1/fundings')
        .set('X-Member-Id', NEW_MEMBER_ID)
        .send(body)
        .expect(201);

      expectFundingCreateResponse(res);
    });
  });

  /**
   * 요청 모델 검증(이름 1 ~ 40자, 가격 1원 이상 숫자), 실패 시 422 VALIDATION_FAILED (라우터 검증, 분기 아님).
   * 쇼핑몰 주소는 글자 그대로 저장(추적값 추가 없음). 측정 기록에는 이름 · 주소 · 사진 키 값을 남기지 않음.
   */
  describe('2. 선물 정보 저장 (UFR-FUND-010)', () => {
    const giftPath = (fundingId: string): string => `/api/v1/fundings/${fundingId}/gift`;

    it('없음 · 주인공 아님 시 404 FUNDING_NOT_FOUND 반환', async () => {
      const res = await request(BASE_URL)
        .patch(giftPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OTHER_MEMBER_ID)
        .send({ name: '무선 이어폰', price: 150000, shopUrl: 'https://shop.example.com/item/1' })
        .expect(404);

      expectError(res, ['FUNDING_NOT_FOUND']);
    });

    it('DRAFT 아님(연 뒤) 시 409 FUNDING_ALREADY_OPEN 반환', async () => {
      const res = await request(BASE_URL)
        .patch(giftPath(OPEN_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ name: '무선 이어폰', price: 150000, shopUrl: 'https://shop.example.com/item/1' })
        .expect(409);

      expectError(res, ['FUNDING_ALREADY_OPEN']);
    });

    it('사진 키 · 쇼핑몰 주소 모두 없음 시 422 GIFT_SOURCE_REQUIRED 반환', async () => {
      const res = await request(BASE_URL)
        .patch(giftPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ name: '무선 이어폰', price: 150000 })
        .expect(422);

      expectError(res, ['GIFT_SOURCE_REQUIRED']);
    });

    it('통과 시 선물 정보와 목표 금액 기본값(= 선물 가격) 200 반환', async () => {
      const res = await request(BASE_URL)
        .patch(giftPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ name: '무선 이어폰', price: 150000, shopUrl: 'https://shop.example.com/item/1' })
        .expect(200);

      expect(res.body).toHaveProperty('name');
      expect(res.body).toHaveProperty('price');
      expect(res.body).toHaveProperty('shopUrl');
      expect(res.body).toHaveProperty('photoKey');
      expect(res.body).toHaveProperty('photoUrl');
      expect(res.body).toHaveProperty('defaultTargetAmount');
      expect(typeof res.body.name).toBe('string');
      expect(typeof res.body.price).toBe('number');
      expect(typeof res.body.defaultTargetAmount).toBe('number');
      expect(res.body.defaultTargetAmount).toBe(res.body.price);
    });
  });

  /**
   * 정해진 계산 규칙만 사용 (AI 아님, PRD WN-07). 안내는 막는 장치가 아님.
   * 1인당 예상 부담액 = 목표 ÷ 인원 (원래 값 · 천 원 단위 표시값).
   * 안내 판단: 원래 값 > 평소 선물값(입력 없으면 5만 원) 이면 OVER_USUAL_GIFT.
   * 요청 모델 검증(숫자, 인원 1 ~ 50명) 실패 시 422 VALIDATION_FAILED,
   * 펀딩 없음 · 주인공 아님은 404 FUNDING_NOT_FOUND (시퀀스에 alt 없이 메시지로만 표기됨).
   * 주인공 전용 응답. 친구 응답에는 없음.
   */
  describe('3. 1인당 예상 부담액 계산 (UFR-FUND-030 · 040)', () => {
    test('주인공이 목표 · 인원을 넣으면 1인당 원래 값 · 표시값 · 안내 코드와 200 반환', async () => {
      const res = await request(BASE_URL)
        .get(`/api/v1/fundings/${DRAFT_FUNDING_ID}/burden-estimate`)
        .query({ targetAmount: 300000, friendCount: 5, usualGiftAmount: 30000 })
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .expect(200);

      expect(res.body).toHaveProperty('targetAmount');
      expect(res.body).toHaveProperty('friendCount');
      expect(res.body).toHaveProperty('perPersonAmountRaw');
      expect(res.body).toHaveProperty('perPersonAmount');
      expect(res.body).toHaveProperty('guideCode');
      expect(typeof res.body.targetAmount).toBe('number');
      expect(typeof res.body.friendCount).toBe('number');
      expect(typeof res.body.perPersonAmountRaw).toBe('number');
      expect(typeof res.body.perPersonAmount).toBe('number');
      expect([null, 'OVER_USUAL_GIFT']).toContain(res.body.guideCode);
    });
  });

  /** 목표 금액 한도(최소 5만 원, 시범 상한)는 설정 저장소 값을 서비스 메모리에 짧게 보관해 씀 */
  describe('4. 목표 금액 저장 (UFR-FUND-020)', () => {
    const targetPath = (fundingId: string): string => `/api/v1/fundings/${fundingId}/target`;

    it('주인공 아님 · DRAFT 아님 시 404 FUNDING_NOT_FOUND 또는 409 FUNDING_ALREADY_OPEN 반환', async () => {
      const res = await request(BASE_URL)
        .patch(targetPath(OPEN_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ targetAmount: 150000, expectedFriendCount: 5 });

      expect([404, 409]).toContain(res.status);
      expectError(res, ['FUNDING_NOT_FOUND', 'FUNDING_ALREADY_OPEN']);
    });

    it('범위 위반 시 422 TARGET_OUT_OF_RANGE 반환', async () => {
      const res = await request(BASE_URL)
        .patch(targetPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ targetAmount: 49999, expectedFriendCount: 5 })
        .expect(422);

      expectError(res, ['TARGET_OUT_OF_RANGE']);
    });

    it('통과 시 목표 금액 · 한도와 200 반환', async () => {
      const res = await request(BASE_URL)
        .patch(targetPath(DRAFT_FUNDING_ID))
        .set('X-Member-Id', OWNER_MEMBER_ID)
        .send({ targetAmount: 150000, expectedFriendCount: 5 })
        .expect(200);

      expect(res.body).toHaveProperty('targetAmount', 150000);
      expect(res.body).toHaveProperty('expectedFriendCount');
      expect(res.body).toHaveProperty('minAmount');
      expect(res.body).toHaveProperty('maxAmount');
      expect(typeof res.body.minAmount).toBe('number');
      expect(typeof res.body.maxAmount).toBe('number');
    });
  });
});
