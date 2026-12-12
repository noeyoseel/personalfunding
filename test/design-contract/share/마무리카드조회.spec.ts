/**
 * 원본 시퀀스: docs/design/sequence/inner/share-마무리카드조회.puml
 * API 명세: docs/design/api/share-api.yaml (GET /api/v1/share/invitations/{inviteToken}/closing-card)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 규칙: 인증 없음. 서비스 간 호출(S2) 없이 카드 저장 때 보관한 초대 토큰 해시로 share 안에서 조회를 끝냄.
 * 규칙: 응답에 금액 · 계좌 · 친구 이름 0건(NFR-10). 받을 곳 삭제 뒤에도 정상 응답.
 */
import request from 'supertest';

const BASE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const cardPath = (inviteToken: string) => `/api/v1/share/invitations/${inviteToken}/closing-card`;

describe('share - 초대 링크 화면의 마무리 카드 조회 (UFR-SHAR-050)', () => {
  describe('초대 토큰 형식 검사', () => {
    it('형식 불량 시 404 CLOSING_CARD_NOT_FOUND 반환', async () => {
      // 토큰 형식: ^[A-Za-z0-9_-]{22,64}$ 에 맞지 않는 값
      const res = await request(BASE_URL).get(cardPath('short!')).expect(404);

      expect(res.body).toHaveProperty('code', 'CLOSING_CARD_NOT_FOUND');
    });

    describe('형식 정상', () => {
      it('형식 정상 시 형식 검사를 통과해 토큰 해시 조회 단계로 진행(응답은 200 또는 404이며 서버 오류 아님)', async () => {
        // 초대 토큰 해시를 계산해 카드 저장소에서 1건 조회함. S2 호출 없음
        const res = await request(BASE_URL).get(cardPath('q8Zr3LmN0aXv5TcY2kPw7d'));

        expect([200, 404]).toContain(res.status);
        expect(res.status).toBeLessThan(500);
      });

      it('카드 없음(아직 만들지 않음 · 펀딩 삭제로 정리됨) 시 404 CLOSING_CARD_NOT_FOUND 반환', async () => {
        // 웹 앱은 카드 영역을 숨김(오류 화면 아님)
        const res = await request(BASE_URL).get(cardPath('q8Zr3LmN0aXv5TcY2kPw7d')).expect(404);

        expect(res.body).toHaveProperty('code', 'CLOSING_CARD_NOT_FOUND');
      });

      it('카드 있음 시 200 {phrase, extraLine, photoUrl, surveyUrl}과 no-store · noindex 헤더 반환', async () => {
        // 준비: 마무리 카드 저장 때 보관한 초대 토큰(해시로 조회됨)
        const res = await request(BASE_URL).get(cardPath('k7Qm2xLp9aXv5TcY2kPw7d')).expect(200);

        expect(res.headers['cache-control']).toContain('no-store');
        expect(res.headers['x-robots-tag']).toContain('noindex');
        expect(res.body).toHaveProperty('phrase');
        expect(res.body).toHaveProperty('extraLine');
        expect(res.body).toHaveProperty('photoUrl');
        expect(res.body).toHaveProperty('surveyUrl');
        expect(typeof res.body.phrase).toBe('string');
        // NFR-10: 금액 · 계좌 · 친구 이름 필드 없음
        for (const forbidden of ['amount', 'targetAmount', 'accountNumber', 'friendNames', 'nickname']) {
          expect(res.body).not.toHaveProperty(forbidden);
        }
      });
    });
  });
});
