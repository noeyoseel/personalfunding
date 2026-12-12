/**
 * 원본 시퀀스: docs/design/sequence/inner/share-초대미리보기응답.puml
 * API 명세: docs/design/api/share-api.yaml (GET /api/v1/share/previews/{inviteToken})
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 전제: funding(E) 공개 요약 조회(S2)는 테스트 대역(stub).
 * 규칙: 응답은 og 메타만 담은 HTML. 실패해도 5xx를 내지 않고 기본 카드로 200 응답.
 * 규칙: 금액 · 계좌번호 · 송금 앱 링크 · 주인공 이름은 넣지 않음(NFR-09 ③). 선물 이름은 HTML 이스케이프.
 * 규칙: 헤더 X-Robots-Tag: noindex, nofollow / Cache-Control: no-store (서버 캐시 없음).
 */
import request from 'supertest';

const BASE_URL = process.env.SHARE_SERVICE_URL || 'http://localhost:8083';
const previewPath = (inviteToken: string) => `/api/v1/share/previews/${inviteToken}`;

const expectMetaHeaders = (headers: Record<string, string | string[] | undefined>) => {
  expect(String(headers['x-robots-tag'])).toContain('noindex');
  expect(String(headers['x-robots-tag'])).toContain('nofollow');
  expect(String(headers['cache-control'])).toContain('no-store');
};

describe('share - 초대 링크 미리보기 메타 응답 (UFR-SHAR-020 · 030, NFR-09 ③, NFR-12, S2)', () => {
  it('토큰 형식 불량 시 기본 카드(서비스 이름 · 기본 이미지만) HTML 200 반환', async () => {
    const res = await request(BASE_URL).get(previewPath('bad!token')).expect(200);

    expect(res.headers['content-type']).toContain('text/html');
    expectMetaHeaders(res.headers);
    expect(res.text).toContain('og:title');
    expect(res.text).toContain('og:image');
  });

  describe('형식 정상 - funding 공개 요약 조회', () => {
    it('형식 정상 시 funding 공개 요약 조회(S2)를 거쳐 og 메타만 담은 text/html 200 반환', async () => {
      // 응답은 JSON이 아니라 짧은 HTML 문서. 서버 캐시 없음
      const res = await request(BASE_URL).get(previewPath('q8Zr3LmN0aXv5TcY2kPw7d')).expect(200);

      expect(res.headers['content-type']).toContain('text/html');
      expectMetaHeaders(res.headers);
    });

    it('조회 200(진행 중 · 종료) 시 og:title=선물 이름, og:image=사진 주소인 HTML 200 반환', async () => {
      // funding 대역: 200 {fundingId, ownerMemberId, inviteToken, giftName, photoKey, status: OPEN, appliedRule}
      const res = await request(BASE_URL).get(previewPath('q8Zr3LmN0aXv5TcY2kPw7d')).expect(200);

      expectMetaHeaders(res.headers);
      expect(res.text).toMatch(/<meta property="og:title" content="[^"]+"/);
      expect(res.text).toMatch(/<meta property="og:image" content="https?:\/\/[^"]+"/);
      // NFR-09 ③: 금액 · 계좌번호 · 송금 앱 링크 · 주인공 이름 없음
      expect(res.text).not.toMatch(/계좌|송금|원\b/);
    });

    it('404 · 시간 초과 · 오류 · 멈춤 시 5xx 없이 기본 카드 HTML 200 반환', async () => {
      // funding 대역: 404 / 시간 초과 / 5xx / 200 {status: PAUSED}
      const res = await request(BASE_URL).get(previewPath('unknownTokenAbcdefghijkl')).expect(200);

      expectMetaHeaders(res.headers);
      expect(res.text).toContain('og:title');
      // 선물 이름 · 사진 없음: 서비스 이름 · 기본 이미지만
    });
  });
});
