/**
 * 원본 시퀀스: docs/design/sequence/outer/02-선물목표금액정하기.puml
 * API 명세: docs/design/api/funding-api.yaml, docs/design/api/share-api.yaml
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: Gateway를 거치지 않고 서비스를 직접 호출하며 X-Member-Id 헤더로 대신함. 서비스 간 호출 없음(클라이언트 조합).
 * 규칙: 웹 앱이 share에서 받은 사진 키를 funding에 전달함. 계산 규칙은 AI가 아님(FR-14).
 * 규칙: 목표 금액 최소 5만 원 · 시범 한도는 설정값. 1인 부담 안내는 주인공 화면에만 표시.
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const SHARE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const OWNER_ID = '3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11';
const DRAFT_FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';

// 픽스처: Step 4에서는 실제 이미지 파일로 교체
const jpegFixture = () => Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0x00, 0x10, 0x4a, 0x46, 0x49, 0x46, 0x00]);
const createDraft = (memberId: string) =>
  request(FUNDING_URL).post('/api/v1/fundings').set('X-Member-Id', memberId).send({ occasion: 'BIRTHDAY', ownerNickname: '민지' });
const uploadPhoto = () =>
  request(SHARE_URL).post('/api/v1/share/photos').set('X-Member-Id', OWNER_ID).field('purpose', 'GIFT');

describe('F2 원하는 선물 · 목표 금액 정하기 - 외부 시퀀스 (UFR-FUND-010 ~ 040)', () => {
  describe('펀딩 초안 만들기', () => {
    it('진행 중 펀딩 있음 · 1년 1번 위반 시 409 ACTIVE_FUNDING_EXISTS | YEARLY_LIMIT 반환', async () => {
      // 준비: 이미 진행 중 펀딩이 있는 회원
      const res = await createDraft('aaaaaaaa-0000-4000-8000-000000000001').expect(409);

      expect(['ACTIVE_FUNDING_EXISTS', 'YEARLY_LIMIT']).toContain(res.body.code);
    });

    it('작성 중 초안 있음(다시 들어옴) 시 기존 초안을 200 {fundingId, status: DRAFT}로 반환', async () => {
      const res = await createDraft('aaaaaaaa-0000-4000-8000-000000000002').expect(200);

      expect(res.body).toHaveProperty('fundingId');
      expect(res.body.status).toBe('DRAFT');
    });

    it('생성 시 201 {fundingId, status: DRAFT} 반환', async () => {
      const res = await createDraft(randomUUID()).expect(201);

      expect(typeof res.body.fundingId).toBe('string');
      expect(res.body.status).toBe('DRAFT');
    });
  });

  describe('원하는 선물 올리기 (UFR-FUND-010)', () => {
    describe('사진 올림(선택)', () => {
      it('사진 올림 옵션 활성화 시 share에서 받은 photoKey를 funding 선물 정보 저장에 전달해 photoUrl이 채워짐', async () => {
        const uploaded = await uploadPhoto()
          .attach('file', jpegFixture(), { filename: 'gift.jpg', contentType: 'image/jpeg' })
          .expect(201);
        const res = await request(FUNDING_URL)
          .patch(`/api/v1/fundings/${DRAFT_FUNDING_ID}/gift`)
          .set('X-Member-Id', OWNER_ID)
          .send({ name: '무선 이어폰', price: 129000, photoKey: uploaded.body.photoKey })
          .expect(200);

        expect(res.body.photoKey).toBe(uploaded.body.photoKey);
        expect(typeof res.body.photoUrl).toBe('string');
      });

      it('처리 성공 시 201 {photoKey, url, width, height} 반환', async () => {
        const res = await uploadPhoto()
          .attach('file', jpegFixture(), { filename: 'gift.jpg', contentType: 'image/jpeg' })
          .expect(201);

        expect(typeof res.body.photoKey).toBe('string');
        expect(typeof res.body.url).toBe('string');
        expect(Number.isInteger(res.body.width)).toBe(true);
        expect(Number.isInteger(res.body.height)).toBe(true);
      });

      it('파일 개수 · 용도 오류 / 크기 초과 / 형식 아님 / 깨짐 · 처리 시간 초과 시 422 · 413 · 415 · 422 반환(사진 없이도 진행 가능)', async () => {
        const res = await uploadPhoto()
          .attach('file', Buffer.from('not-an-image'), { filename: 'fake.jpg', contentType: 'image/jpeg' });

        expect([422, 413, 415]).toContain(res.status);
        expect([
          'INVALID_PHOTO_REQUEST',
          'PHOTO_TOO_LARGE',
          'UNSUPPORTED_MEDIA_TYPE',
          'UNSUPPORTED_PHOTO',
        ]).toContain(res.body.code);
      });
    });

    it('사진 키 · 쇼핑몰 주소가 모두 없으면 422 GIFT_SOURCE_REQUIRED 반환', async () => {
      const res = await request(FUNDING_URL)
        .patch(`/api/v1/fundings/${DRAFT_FUNDING_ID}/gift`)
        .set('X-Member-Id', OWNER_ID)
        .send({ name: '무선 이어폰', price: 129000 })
        .expect(422);

      expect(res.body).toHaveProperty('code', 'GIFT_SOURCE_REQUIRED');
    });

    it('저장 시 200 {name, price, shopUrl, photoKey, photoUrl, defaultTargetAmount} 반환', async () => {
      const res = await request(FUNDING_URL)
        .patch(`/api/v1/fundings/${DRAFT_FUNDING_ID}/gift`)
        .set('X-Member-Id', OWNER_ID)
        .send({ name: '무선 이어폰', price: 129000, shopUrl: 'https://shop.example/item/1', photoKey: 'gift-photo-key' })
        .expect(200);

      for (const key of ['name', 'price', 'shopUrl', 'photoKey', 'photoUrl', 'defaultTargetAmount']) {
        expect(res.body).toHaveProperty(key);
      }
      expect(typeof res.body.price).toBe('number');
    });
  });

  describe('목표 금액 · 1인당 예상 부담액 (UFR-FUND-020 ~ 040)', () => {
    it('목표 금액 범위 위반 시 422 TARGET_OUT_OF_RANGE 반환', async () => {
      const res = await request(FUNDING_URL)
        .patch(`/api/v1/fundings/${DRAFT_FUNDING_ID}/target`)
        .set('X-Member-Id', OWNER_ID)
        .send({ targetAmount: 1000, expectedFriendCount: 6 })
        .expect(422);

      expect(res.body).toHaveProperty('code', 'TARGET_OUT_OF_RANGE');
    });

    it('목표 금액 저장 시 200 {targetAmount, expectedFriendCount, minAmount, maxAmount} 반환(저장 전 부담액 계산은 규칙 계산, AI 아님)', async () => {
      const estimate = await request(FUNDING_URL)
        .get(`/api/v1/fundings/${DRAFT_FUNDING_ID}/burden-estimate`)
        .query({ targetAmount: 120000, friendCount: 6, usualGiftAmount: 15000 })
        .set('X-Member-Id', OWNER_ID)
        .expect(200);
      for (const key of ['targetAmount', 'friendCount', 'perPersonAmountRaw', 'perPersonAmount', 'guideCode']) {
        expect(estimate.body).toHaveProperty(key);
      }
      expect(typeof estimate.body.perPersonAmount).toBe('number');
      expect([null, 'OVER_USUAL_GIFT']).toContain(estimate.body.guideCode);

      const res = await request(FUNDING_URL)
        .patch(`/api/v1/fundings/${DRAFT_FUNDING_ID}/target`)
        .set('X-Member-Id', OWNER_ID)
        .send({ targetAmount: 120000, expectedFriendCount: 6 })
        .expect(200);

      for (const key of ['targetAmount', 'expectedFriendCount', 'minAmount', 'maxAmount']) {
        expect(res.body).toHaveProperty(key);
      }
      expect(res.body.minAmount).toBe(50000);
    });
  });
});
