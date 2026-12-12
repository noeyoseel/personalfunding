/**
 * 원본 시퀀스: docs/design/sequence/outer/04-초대알리기.puml
 * API 명세: docs/design/api/share-api.yaml (invite-messages, events, previews)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: Gateway를 거치지 않고 share를 직접 호출하며 X-Member-Id 헤더로 대신함. funding 공개 요약(S2)은 테스트 대역(stub).
 * 규칙: 카카오톡 공유 SDK 호출 · 클립보드 복사 · 기본 공유 창은 웹 앱(브라우저) 책임이라 서버를 거치지 않음.
 *       서버가 받는 것은 공유 직후의 측정 기록(share/events) 한 줄뿐임. 이름 · 연락처는 기록하지 않음.
 * 규칙: 문구 고르기는 웹 앱 안에서만 하며 서버 저장 없음. 문구는 설정값(사람이 미리 쓴 문구).
 */
import request from 'supertest';

const SHARE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const FUNDING_ID = '9b1d4e2a-5c3f-4a7e-8d6b-1f2e3a4b5c6d';
const INVITE_TOKEN = 'q8Zr3LmN0aXv5TcY2kPw7d';
const OWNER_ID = '3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11';

const recordShare = (shareType: string, channel: string) =>
  request(SHARE_URL)
    .post('/api/v1/share/events')
    .set('X-Member-Id', OWNER_ID)
    .send({ fundingId: FUNDING_ID, shareType, channel });

describe('F4 펀딩 초대 알리기 - 외부 시퀀스 (UFR-SHAR-010 ~ 030)', () => {
  describe('초대 공유하기 (UFR-SHAR-020)', () => {
    it('카카오톡 선택 시 문구 목록을 받고 공유 기록 202 반환', async () => {
      const messages = await request(SHARE_URL)
        .get('/api/v1/share/invite-messages')
        .query({ occasion: 'BIRTHDAY' })
        .set('X-Member-Id', OWNER_ID)
        .expect(200);
      expect(messages.body.occasion).toBe('BIRTHDAY');
      expect(Array.isArray(messages.body.messages)).toBe(true);
      for (const key of ['messageId', 'kind', 'text', 'fixedLine']) {
        expect(messages.body.messages[0]).toHaveProperty(key);
      }
      expect(['INVITE', 'INVITE_DELEGATE']).toContain(messages.body.messages[0].kind);

      await recordShare('INVITE', 'KAKAO').expect(202);
    });

    it('링크 복사 · 기본 공유 창 선택 시 공유 기록 202 반환', async () => {
      await recordShare('INVITE', 'LINK_COPY').expect(202);
      await recordShare('INVITE', 'NATIVE_SHARE').expect(202);
    });
  });

  describe('단톡방 링크 미리보기 (서비스 간 호출 S2)', () => {
    const preview = (token: string) => request(SHARE_URL).get(`/api/v1/share/previews/${token}`);

    it('조회 성공 시 og:title=선물 이름 · og:image=사진인 HTML 200과 noindex · no-store 헤더 반환', async () => {
      // funding 대역: 200 {fundingId, ownerMemberId, inviteToken, giftName, photoKey, status: OPEN, appliedRule}
      const res = await preview(INVITE_TOKEN).expect(200);

      expect(res.headers['content-type']).toContain('text/html');
      expect(res.headers['x-robots-tag']).toContain('noindex');
      expect(res.headers['x-robots-tag']).toContain('nofollow');
      expect(res.headers['cache-control']).toContain('no-store');
      expect(res.text).toContain('og:title');
      expect(res.text).toContain('og:image');
    });

    it('실패 · 없는 토큰 · 멈춤(PAUSED) 시 기본 카드(서비스 이름 · 기본 이미지만) HTML 200 반환', async () => {
      // funding 대역: 404 {code: FUNDING_NOT_FOUND} · 시간 초과 · 200 {status: PAUSED}
      const res = await preview('unknownTokenAbcdefghijkl').expect(200);

      expect(res.headers['x-robots-tag']).toContain('noindex');
      expect(res.text).toContain('og:title');
    });
  });

  describe('대신 알릴 친구 정하기 (UFR-SHAR-030, P1)', () => {
    it('대신 알리기 옵션 활성화 시 INVITE_DELEGATE 공유 기록 202 반환(연락처 미수집)', async () => {
      const res = await recordShare('INVITE_DELEGATE', 'KAKAO').expect(202);

      expect(res.body).not.toHaveProperty('contact');
      // 같은 초대 링크를 쓰므로 미리보기 경로도 같은 처리
      await request(SHARE_URL).get(`/api/v1/share/previews/${INVITE_TOKEN}`).expect(200);
    });
  });
});
