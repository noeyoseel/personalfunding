/**
 * 원본 시퀀스: docs/design/sequence/inner/share-마무리카드저장.puml
 * API 명세: docs/design/api/share-api.yaml (PUT /api/v1/share/fundings/{fundingId}/closing-card)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 전제: funding(E) 공개 요약 조회(S2)는 테스트 대역(stub). 인사 문구는 설정값(AI 없음).
 * 규칙: S2 동기 HTTP, 내부 호출 토큰, 시간 제한 2초, 재시도 1회.
 * 규칙: 카드에는 금액 · 계좌 정보 · 친구 이름 필드가 없음(NFR-10). 초대 토큰은 해시값만 보관.
 * 규칙: 저장 가능 조건 = 주인공 회원 ID 일치 + 상태가 종료(목표 도달 · 마감). "다 받았어요" 확인은 필수 아님.
 * 규칙: 필수 값 누락 · 형식 오류는 422 {code: VALIDATION_FAILED} (시퀀스의 검증 문장이며 alt가 아니라 분기 수에 넣지 않음).
 */
import request from 'supertest';
import { randomUUID } from 'crypto';

const BASE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const cardPath = (fundingId: string) => `/api/v1/share/fundings/${fundingId}/closing-card`;

const OWNER_ID = '3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11';
const CLOSED_FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';

const save = (fundingId: string, memberId: string, body: Record<string, unknown>) =>
  request(BASE_URL).put(cardPath(fundingId)).set('X-Member-Id', memberId).send(body);

describe('share - 마무리 카드 저장 (UFR-SHAR-050, UFR-SHAR-040, NFR-10, S2)', () => {
  describe('문구 확인', () => {
    it('없는 문구 ID 시 422 INVALID_PHRASE 반환', async () => {
      const res = await save(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'NO-SUCH-PHRASE' }).expect(422);

      expect(res.body).toHaveProperty('code', 'INVALID_PHRASE');
    });

    describe('문구 있음 - 펀딩 상태 · 소유 확인 (S2)', () => {
      it('문구 있음 시 문구 오류(INVALID_PHRASE)로 막히지 않고 funding 공개 요약 조회 단계로 진행', async () => {
        const res = await save(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01' });

        expect(res.body.code).not.toBe('INVALID_PHRASE');
      });

      it('funding 시간 초과 · 오류(재시도 뒤에도) 시 503 FUNDING_UNAVAILABLE 반환', async () => {
        // funding 대역: 시간 초과 또는 5xx
        const res = await save(randomUUID(), OWNER_ID, { phraseId: 'THX-01' }).expect(503);

        expect(res.body).toHaveProperty('code', 'FUNDING_UNAVAILABLE');
      });

      it('funding 404 시 404 FUNDING_NOT_FOUND 반환', async () => {
        // funding 대역: 404 {code: FUNDING_NOT_FOUND}
        const res = await save(randomUUID(), OWNER_ID, { phraseId: 'THX-01' }).expect(404);

        expect(res.body).toHaveProperty('code', 'FUNDING_NOT_FOUND');
      });

      describe('funding 200 - 카드 저장 가능 여부 확인', () => {
        it('funding 200 시 공개 요약(주인공 회원 ID · 상태 · 처리 기준 결과)으로 저장 가능 여부 확인 단계에 진행', async () => {
          // funding 대역: 200 {fundingId, ownerMemberId, inviteToken, giftName, photoKey, status, appliedRule}
          const res = await save(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01' });

          expect([200, 403, 409, 422]).toContain(res.status);
        });

        it('주인공 회원 ID와 요청 회원 ID가 다르면 403 FORBIDDEN 반환', async () => {
          const res = await save(CLOSED_FUNDING_ID, randomUUID(), { phraseId: 'THX-01' }).expect(403);

          expect(res.body).toHaveProperty('code', 'FORBIDDEN');
        });

        it('펀딩 상태가 종료(목표 도달 · 마감)가 아니면 409 FUNDING_NOT_CLOSED 반환', async () => {
          // funding 대역: status = OPEN
          const openFundingId = randomUUID();
          const res = await save(openFundingId, OWNER_ID, { phraseId: 'THX-01' }).expect(409);

          expect(res.body).toHaveProperty('code', 'FUNDING_NOT_CLOSED');
        });

        it('저장 가능 시 200 {phrase, extraLine, photoUrl, surveyUrl} 반환하고 금액 · 계좌 · 친구 이름 필드가 없음', async () => {
          const res = await save(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01' }).expect(200);

          expect(res.body).toHaveProperty('phrase');
          expect(res.body).toHaveProperty('extraLine');
          expect(res.body).toHaveProperty('photoUrl');
          expect(res.body).toHaveProperty('surveyUrl');
          expect(typeof res.body.phrase).toBe('string');
          for (const forbidden of ['amount', 'targetAmount', 'accountNumber', 'friendNames', 'nickname']) {
            expect(res.body).not.toHaveProperty(forbidden);
          }
          // 처리 기준 결과가 "다른 선물로 바꿈"이면 extraLine에 "모인 만큼에 맞는 선물로 바꿨어요" 한 줄이 들어감
          // 다시 저장하면 펀딩 ID 기준으로 덮어씀(카드 1건)
        });

        describe('사진 키 있음 (UFR-SHAR-040)', () => {
          it('사진 키 있음 시 사진을 카드에 연결하고 photoUrl이 채워진 200 반환', async () => {
            // 준비: purpose=PURCHASE로 올린 본인 사진의 photoKey
            const res = await save(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01', photoKey: 'purchase-photo-key' }).expect(200);

            expect(typeof res.body.photoUrl).toBe('string');
          });

          it('사진 없음 · 올린 회원 다름 · 용도가 PURCHASE 아님 시 422 INVALID_PHOTO_KEY 반환', async () => {
            const res = await save(CLOSED_FUNDING_ID, OWNER_ID, { phraseId: 'THX-01', photoKey: 'gift-photo-key' }).expect(422);

            expect(res.body).toHaveProperty('code', 'INVALID_PHOTO_KEY');
          });
        });
      });
    });
  });
});
