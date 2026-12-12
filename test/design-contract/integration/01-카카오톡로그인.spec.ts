/**
 * 원본 시퀀스: docs/design/sequence/outer/01-카카오톡로그인.puml
 * API 명세: docs/design/api/member-api.yaml, docs/design/api/funding-api.yaml
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트와 브라우저 테스트에서 수행함.
 *
 * 전제: 카카오 로그인(E)은 테스트 대역(stub). Gateway를 거치지 않고 각 서비스를 직접 호출하며,
 *       Gateway가 하는 일(JWT 검증 뒤 X-Member-Id 전달)은 헤더로 대신함.
 * 규칙: 카카오 인가 화면 · 동의 거절(error=access_denied) 처리는 웹 앱(브라우저) 책임이라 서버 호출이 없음.
 * 규칙: 친구는 로그인하지 않음(초대 링크로 참여, F5). 만 14세 이상 확인(NFR-15)은 승인 대기.
 */
import request from 'supertest';

const MEMBER_URL = process.env.MEMBER_SERVICE_URL || 'http://localhost:8081';
const FUNDING_URL = process.env.FUNDING_SERVICE_URL || 'http://localhost:8082';
const LOGIN_PATH = '/api/v1/members/auth/kakao';
const REDIRECT_URI = 'https://wishmoa.example/auth/kakao/callback';

const login = (code: string) => request(MEMBER_URL).post(LOGIN_PATH).send({ code, redirectUri: REDIRECT_URI, state: 'abc123' });
const subOf = (token: string): string =>
  JSON.parse(Buffer.from(token.split('.')[1], 'base64url').toString('utf8')).sub;

describe('F1 카카오톡 로그인 - 외부 시퀀스 (UFR-MEM-010, UFR-MEM-020)', () => {
  describe('카카오 인가 (UFR-MEM-010)', () => {
    it('동의함 시 인가 코드(code, state)로 member 로그인 요청이 200 정상 처리됨', async () => {
      const res = await login('valid-auth-code').expect(200);

      expect(res.body).toHaveProperty('accessToken');
    });

    it('취소 · 닉네임 동의 거절(access_denied) 시 웹 앱이 서버 호출 없이 안내하며, 인가 코드가 없는 호출은 422 반환', async () => {
      // 웹 앱 책임: "카카오 로그인이 필요해요" 안내 + 다시 시도 버튼. 서버는 code 없는 요청을 거부함
      const res = await request(MEMBER_URL).post(LOGIN_PATH).send({ redirectUri: REDIRECT_URI }).expect(422);

      expect(res.body).toHaveProperty('code', 'VALIDATION_FAILED');
    });
  });

  describe('토큰 교환 · 회원 확인 · 자체 토큰 발급', () => {
    it('카카오 연결 실패(재시도 뒤에도) 시 503 KAKAO_UNAVAILABLE 반환', async () => {
      const res = await login('kakao-down').expect(503);

      expect(res.body).toHaveProperty('code', 'KAKAO_UNAVAILABLE');
    });

    it('인가 코드 무효 · 닉네임 동의 누락 · 허용되지 않은 redirectUri 시 400과 해당 code 반환', async () => {
      const res = await login('expired-code').expect(400);

      expect(['INVALID_AUTH_CODE', 'NICKNAME_CONSENT_REQUIRED', 'INVALID_REDIRECT_URI']).toContain(res.body.code);
    });

    it('연결 성공 시 200 {accessToken, tokenType, expiresIn, nickname, nextRoute, fundingId} 반환', async () => {
      const res = await login('valid-auth-code').expect(200);

      expect(res.body).toHaveProperty('accessToken');
      expect(res.body.tokenType).toBe('Bearer');
      expect(typeof res.body.expiresIn).toBe('number');
      expect(typeof res.body.nickname).toBe('string');
      expect(res.body).toHaveProperty('nextRoute');
      expect(res.body).toHaveProperty('fundingId');
    });

    describe('진행 중 펀딩으로 바로 가기 (UFR-MEM-020, 서비스 간 호출 S1-a)', () => {
      it('진행 중 펀딩 있음 또는 종료 뒤 정정 기간 안 시 nextRoute는 FUNDING_HOME | CLOSED_CORRECTION이고 fundingId가 있음', async () => {
        // funding 준비: 이 회원의 진행 중 펀딩 1건
        const res = await login('has-active-funding').expect(200);

        expect(['FUNDING_HOME', 'CLOSED_CORRECTION']).toContain(res.body.nextRoute);
        expect(typeof res.body.fundingId).toBe('string');
      });

      it('없음 · 그 밖 시 nextRoute는 GIFT_CREATE이고 fundingId는 null', async () => {
        const res = await login('no-funding-user').expect(200);

        expect(res.body.nextRoute).toBe('GIFT_CREATE');
        expect(res.body.fundingId).toBeNull();
      });

      it('S1-a 실패(시간 초과 · 오류) 시 로그인은 성공하고 이동 대상은 GIFT_CREATE로 대체', async () => {
        // funding 대역: 시간 초과 · 5xx
        const res = await login('funding-down').expect(200);

        expect(res.body).toHaveProperty('accessToken');
        expect(res.body.nextRoute).toBe('GIFT_CREATE');
      });
    });

    describe('이동 화면 분기', () => {
      it('nextRoute가 FUNDING_HOME · CLOSED_CORRECTION이면 주인공용 펀딩 조회가 200과 상태 · 모인 정도 · 마감을 반환(no-store)', async () => {
        const loginRes = await login('has-active-funding').expect(200);
        const res = await request(FUNDING_URL)
          .get(`/api/v1/fundings/${loginRes.body.fundingId}`)
          .set('X-Member-Id', subOf(loginRes.body.accessToken))
          .expect(200);

        expect(res.headers['cache-control']).toContain('no-store');
        expect(res.body).toHaveProperty('status');
        expect(res.body).toHaveProperty('progressPercent');
        expect(res.body).toHaveProperty('cheererNicknames');
        expect(res.body).toHaveProperty('deadlineAt');
        expect(res.body).toHaveProperty('correctable');
      });

      it('nextRoute가 GIFT_CREATE이면 펀딩 조회 없이 선물 올리기 화면(F2)으로 가며 fundingId가 없음', async () => {
        const loginRes = await login('no-funding-user').expect(200);

        expect(loginRes.body.nextRoute).toBe('GIFT_CREATE');
        expect(loginRes.body.fundingId).toBeNull();
      });
    });
  });
});
