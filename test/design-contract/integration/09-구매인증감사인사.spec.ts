/**
 * 원본 시퀀스: docs/design/sequence/outer/09-구매인증감사인사.puml
 * API 명세: docs/design/api/share-api.yaml, docs/design/api/funding-api.yaml (invitations/{inviteToken})
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: Gateway를 거치지 않고 share · funding을 직접 호출하며 X-Member-Id 헤더로 대신함.
 *       share -> funding 공개 요약 조회(S2)는 실제 funding 또는 테스트 대역(stub)을 사용함.
 * 규칙: 인사 문구는 사람이 미리 쓴 설정값(AI 없음)이며 카드 저장의 문구 출처와 같음.
 * 규칙: 카드에는 금액 · 계좌 · 친구 이름이 0건(NFR-10). 카카오톡 공유 SDK는 서버를 거치지 않음.
 * 규칙: 친구용 카드 조회는 S2 호출 없이 카드 저장 때 보관한 초대 토큰 해시로 조회(NFR-01 3초 목표).
 *       친구 화면은 funding(상태) · share(카드)를 각각 조회해 웹 앱이 조합함(클라이언트 조합).
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const SHARE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const OWNER_ID = '3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11';
const OTHER_MEMBER_ID = '5a4b3c2d-1e0f-4a9b-8c7d-6e5f4a3b2c1d';
const CLOSED_FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';
const OPEN_FUNDING_ID = '1c2d3e4f-5a6b-4c7d-8e9f-0a1b2c3d4e5f';
const CLOSED_INVITE_TOKEN = 'closedTokenAbcdefghijkl1';
const NO_CARD_INVITE_TOKEN = 'noCardTokenAbcdefghijkl1';

const FORBIDDEN_CARD_FIELDS = ['amount', 'targetAmount', 'accountNumber', 'friendNames', 'nickname'];

// 픽스처: Step 4에서는 실제 이미지 파일로 교체
const jpegFixture = () => Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0x00, 0x10, 0x4a, 0x46, 0x49, 0x46, 0x00]);
const uploadPurchasePhoto = () =>
  request(SHARE_URL).post('/api/v1/share/photos').set('X-Member-Id', OWNER_ID).field('purpose', 'PURCHASE');
const saveCard = (fundingId: string, memberId: string, body: Record<string, unknown>) =>
  request(SHARE_URL).put(`/api/v1/share/fundings/${fundingId}/closing-card`).set('X-Member-Id', memberId).send(body);

describe('F9 구매 인증 · 감사 인사 - 외부 시퀀스 (UFR-SHAR-040, UFR-SHAR-050)', () => {
  describe('산 물건 사진 넣기 (UFR-SHAR-040, P1)', () => {
    describe('사진 넣기', () => {
      it('사진 넣기 옵션 활성화 시 purpose=PURCHASE로 올린 사진이 카드 저장 때 연결됨', async () => {
        const uploaded = await uploadPurchasePhoto()
          .attach('file', jpegFixture(), { filename: 'purchase.jpg', contentType: 'image/jpeg' })
          .expect(201);
        const saved = await saveCard(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01', photoKey: uploaded.body.photoKey }).expect(200);

        expect(typeof saved.body.photoUrl).toBe('string');
      });

      it('처리 성공 시 201 {photoKey, url, width, height} 반환', async () => {
        const res = await uploadPurchasePhoto()
          .attach('file', jpegFixture(), { filename: 'purchase.jpg', contentType: 'image/jpeg' })
          .expect(201);

        expect(typeof res.body.photoKey).toBe('string');
        expect(typeof res.body.url).toBe('string');
        expect(Number.isInteger(res.body.width)).toBe(true);
        expect(Number.isInteger(res.body.height)).toBe(true);
      });

      it('파일 개수 · 용도 오류 / 크기 초과 / 형식 아님 / 깨짐 · 처리 시간 초과 시 422 · 413 · 415 · 422 반환', async () => {
        const res = await uploadPurchasePhoto().attach('file', Buffer.from('not-an-image'), {
          filename: 'fake.jpg',
          contentType: 'image/jpeg',
        });

        expect([422, 413, 415]).toContain(res.status);
        expect(['INVALID_PHOTO_REQUEST', 'PHOTO_TOO_LARGE', 'UNSUPPORTED_MEDIA_TYPE', 'UNSUPPORTED_PHOTO']).toContain(res.body.code);
      });
    });
  });

  describe('고마움 인사 카드 저장 (UFR-SHAR-050, 서비스 간 호출 S2)', () => {
    it('없는 문구 ID 시 422 INVALID_PHRASE 반환', async () => {
      const res = await saveCard(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'NO-SUCH-PHRASE' }).expect(422);

      expect(res.body).toHaveProperty('code', 'INVALID_PHRASE');
    });

    describe('문구 확인됨', () => {
      it('문구 확인됨 시 인사 문구 목록 {phrases[{phraseId, text}]}에 있는 문구로 funding 공개 요약 조회 단계에 진행', async () => {
        const phrases = await request(SHARE_URL).get('/api/v1/share/closing-card-phrases').set('X-Member-Id', OWNER_ID).expect(200);
        expect(Array.isArray(phrases.body.phrases)).toBe(true);
        expect(phrases.body.phrases[0]).toHaveProperty('phraseId');
        expect(phrases.body.phrases[0]).toHaveProperty('text');

        const res = await saveCard(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: phrases.body.phrases[0].phraseId });
        expect(res.body.code).not.toBe('INVALID_PHRASE');
      });

      describe('funding 공개 요약 조회 (S2)', () => {
        it('조회 성공 시 회원 ID 일치 · 종료 상태 확인 단계에 진행해 서버 오류 없이 응답', async () => {
          const res = await saveCard(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01' });

          expect([200, 403, 409, 422]).toContain(res.status);
        });

        it('본인 · 종료된 펀딩 시 200 {phrase, extraLine, photoUrl, surveyUrl} 반환하고 금액 · 계좌 · 친구 이름 0건이며 공유 기록 202', async () => {
          const res = await saveCard(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01' }).expect(200);

          for (const key of ['phrase', 'extraLine', 'photoUrl', 'surveyUrl']) {
            expect(res.body).toHaveProperty(key);
          }
          for (const forbidden of FORBIDDEN_CARD_FIELDS) {
            expect(res.body).not.toHaveProperty(forbidden);
          }

          // 카드 공유: 카카오톡 SDK는 서버를 거치지 않고 측정 기록만 남김
          await request(SHARE_URL)
            .post('/api/v1/share/events')
            .set('X-Member-Id', OWNER_ID)
            .send({ fundingId: CLOSED_FUNDING_ID, shareType: 'CLOSING_CARD', channel: 'KAKAO' })
            .expect(202);
        });

        it('본인 · 종료됐으나 사진 키가 없거나 남의 사진 · 용도 PURCHASE 아님 시 422 INVALID_PHOTO_KEY 반환', async () => {
          const res = await saveCard(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01', photoKey: 'someone-elses-photo-key' }).expect(422);

          expect(res.body).toHaveProperty('code', 'INVALID_PHOTO_KEY');
        });

        it('남의 펀딩 시 403 FORBIDDEN 반환', async () => {
          const res = await saveCard(CLOSED_FUNDING_ID, OTHER_MEMBER_ID, { phraseId: 'THX-01' }).expect(403);

          expect(res.body).toHaveProperty('code', 'FORBIDDEN');
        });

        it('진행 중 시 409 FUNDING_NOT_CLOSED 반환', async () => {
          const res = await saveCard(OPEN_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01' }).expect(409);

          expect(res.body).toHaveProperty('code', 'FUNDING_NOT_CLOSED');
        });

        it('펀딩 없음 시 404 FUNDING_NOT_FOUND 반환', async () => {
          const res = await saveCard(randomUUID(), OWNER_ID, { phraseId: 'THX-01' }).expect(404);

          expect(res.body).toHaveProperty('code', 'FUNDING_NOT_FOUND');
        });

        it('S2 실패(시간 초과 · 오류) 시 503 FUNDING_UNAVAILABLE 반환', async () => {
          // funding 대역: 시간 초과 또는 5xx
          const res = await saveCard(randomUUID(), OWNER_ID, { phraseId: 'THX-01' }).expect(503);

          expect(res.body).toHaveProperty('code', 'FUNDING_UNAVAILABLE');
        });
      });
    });
  });

  describe('친구가 초대 링크에서 카드 보기 (클라이언트 조합)', () => {
    const friendSummary = (token: string) => request(FUNDING_URL).get(`/api/v1/invitations/${token}`);
    const friendCard = (token: string) => request(SHARE_URL).get(`/api/v1/share/invitations/${token}/closing-card`);

    it('카드 있음 시 funding 상태 200과 share 카드 200{phrase, extraLine, photoUrl, surveyUrl}(no-store, noindex)을 각각 받음', async () => {
      const summary = await friendSummary(CLOSED_INVITE_TOKEN).expect(200);
      expect(['CLOSED_GOAL', 'CLOSED_DEADLINE']).toContain(summary.body.status);
      expect(summary.body).toHaveProperty('rules');

      const card = await friendCard(CLOSED_INVITE_TOKEN).expect(200);
      expect(card.headers['cache-control']).toContain('no-store');
      expect(card.headers['x-robots-tag']).toContain('noindex');
      for (const key of ['phrase', 'extraLine', 'photoUrl', 'surveyUrl']) {
        expect(card.body).toHaveProperty(key);
      }
      for (const forbidden of FORBIDDEN_CARD_FIELDS) {
        expect(card.body).not.toHaveProperty(forbidden);
      }
    });

    it('카드 없음 시 404 CLOSING_CARD_NOT_FOUND 반환(웹 앱은 카드 영역만 숨기고 오류 화면은 아님)', async () => {
      const res = await friendCard(NO_CARD_INVITE_TOKEN).expect(404);

      expect(res.body).toHaveProperty('code', 'CLOSING_CARD_NOT_FOUND');
    });
  });
});
