/**
 * 원본 시퀀스: docs/design/sequence/inner/member-카카오로그인.puml
 * API 명세: docs/design/api/member-api.yaml (POST /api/v1/members/auth/kakao)
 *
 * 이 파일은 실행하지 않는 참고 자료임. 백엔드 구현 때 분기 누락을 막기 위한 행위 계약이며,
 * 실제 검증은 Step 4 API 테스트에서 수행함.
 *
 * 전제: 카카오 로그인 서버(E)와 funding(E)은 테스트 대역(stub)으로 대체함.
 * 규칙: 인가 코드 · 카카오 토큰 · 자체 토큰 값은 로그에 남기지 않음 (NFR-11)
 */
import request from 'supertest';

const BASE_URL = process.env.MEMBER_SERVICE_URL || 'http://localhost:8081';
const LOGIN_PATH = '/api/v1/members/auth/kakao';
const ALLOWED_REDIRECT_URI = 'https://wishmoa.example/auth/kakao/callback';

const validBody = (overrides: Record<string, unknown> = {}) => ({
  code: 'valid-auth-code',
  redirectUri: ALLOWED_REDIRECT_URI,
  state: '6c1f0e9a2b',
  ...overrides,
});

describe('member - 카카오 로그인 · 자체 토큰 발급 · 이동 화면 결정 (UFR-MEM-010, UFR-MEM-020)', () => {
  describe('요청 검증', () => {
    it('필수 값 누락 · 형식 오류 시 422 VALIDATION_FAILED 반환', async () => {
      const res = await request(BASE_URL).post(LOGIN_PATH).send({ redirectUri: ALLOWED_REDIRECT_URI }).expect(422);

      expect(res.body).toHaveProperty('code', 'VALIDATION_FAILED');
      expect(res.body).toHaveProperty('message');
    });

    it('허용 목록에 없는 redirectUri 시 400 INVALID_REDIRECT_URI 반환', async () => {
      const res = await request(BASE_URL)
        .post(LOGIN_PATH)
        .send(validBody({ redirectUri: 'https://evil.example/callback' }))
        .expect(400);

      expect(res.body).toHaveProperty('code', 'INVALID_REDIRECT_URI');
    });
  });

  describe('카카오 토큰 교환 · 사용자 정보 조회', () => {
    /**
     * 카카오 호출은 시간 제한 2초, 재시도 1회 (Retry 패턴).
     * 카카오 토큰은 이번 요청에서만 쓰고 저장하지 않음.
     */
    it('카카오 연결 실패(재시도 뒤에도 시간 초과 · 5xx) 시 503 KAKAO_UNAVAILABLE 반환', async () => {
      // 카카오 대역을 시간 초과 또는 5xx로 설정
      const res = await request(BASE_URL).post(LOGIN_PATH).send(validBody({ code: 'kakao-down' })).expect(503);

      expect(res.body).toHaveProperty('code', 'KAKAO_UNAVAILABLE');
      expect(res.body).toHaveProperty('message');
    });

    it('인가 코드 무효 · 만료(카카오 4xx) 시 400 INVALID_AUTH_CODE 반환', async () => {
      const res = await request(BASE_URL).post(LOGIN_PATH).send(validBody({ code: 'expired-code' })).expect(400);

      expect(res.body).toHaveProperty('code', 'INVALID_AUTH_CODE');
    });

    it('닉네임 없음(동의 항목 누락) 시 400 NICKNAME_CONSENT_REQUIRED 반환', async () => {
      // 카카오 대역이 닉네임 없는 사용자 정보를 돌려주도록 설정
      const res = await request(BASE_URL).post(LOGIN_PATH).send(validBody({ code: 'no-nickname' })).expect(400);

      expect(res.body).toHaveProperty('code', 'NICKNAME_CONSENT_REQUIRED');
    });

    /**
     * 정상 경로. 응답 스키마는 KakaoLoginResponse.
     * JWT: sub=회원 ID, 만료 7일. 닉네임 · 카카오 회원 번호는 토큰에 넣지 않음. 갱신 토큰 없음.
     */
    it('정상 시 200과 accessToken, tokenType, expiresIn, nickname, nextRoute 반환(no-store)', async () => {
      const res = await request(BASE_URL).post(LOGIN_PATH).send(validBody()).expect(200);

      expect(res.headers['cache-control']).toContain('no-store');
      expect(res.body).toHaveProperty('accessToken');
      expect(typeof res.body.accessToken).toBe('string');
      expect(res.body.tokenType).toBe('Bearer');
      expect(res.body.expiresIn).toBe(604800);
      expect(typeof res.body.nickname).toBe('string');
      expect(['FUNDING_HOME', 'CLOSED_CORRECTION', 'GIFT_CREATE']).toContain(res.body.nextRoute);
      expect(res.body).toHaveProperty('fundingId');
      // 토큰 본문에 닉네임 · 카카오 회원 번호가 없어야 함
      const payload = JSON.parse(Buffer.from(res.body.accessToken.split('.')[1], 'base64url').toString('utf8'));
      expect(payload).toHaveProperty('sub');
      expect(payload).not.toHaveProperty('nickname');
    });

    describe('회원 조회 또는 생성', () => {
      it('회원 없음(처음 로그인 · 탈퇴 뒤 다시 가입) 시 신규 회원을 만들고 200 반환', async () => {
        // 이 카카오 회원 번호는 아직 member 스키마에 없음
        const res = await request(BASE_URL).post(LOGIN_PATH).send(validBody({ code: 'new-kakao-user' })).expect(200);

        expect(res.body).toHaveProperty('accessToken');
        expect(res.body).toHaveProperty('nickname');
        // 동시 첫 로그인으로 유일 제약을 위반해도 다시 조회해 기존 회원을 씀(멱등) - 두 번 보내도 같은 sub
        const again = await request(BASE_URL).post(LOGIN_PATH).send(validBody({ code: 'new-kakao-user' })).expect(200);
        const sub = (token: string) => JSON.parse(Buffer.from(token.split('.')[1], 'base64url').toString('utf8')).sub;
        expect(sub(again.body.accessToken)).toBe(sub(res.body.accessToken));
      });

      it('회원 있음 시 닉네임 · 마지막 로그인 시각을 갱신하고 200 반환', async () => {
        await request(BASE_URL).post(LOGIN_PATH).send(validBody({ code: 'existing-kakao-user' })).expect(200);
        const res = await request(BASE_URL)
          .post(LOGIN_PATH)
          .send(validBody({ code: 'existing-kakao-user-renamed' }))
          .expect(200);

        expect(res.body).toHaveProperty('accessToken');
        expect(typeof res.body.nickname).toBe('string');
      });
    });

    describe('진행 중 펀딩으로 바로 가기 (S1-a)', () => {
      /**
       * funding nextRoute를 그대로 씀.
       * FUNDING_HOME(진행 중) / CLOSED_CORRECTION(종료 뒤 정정 7일 안) / GIFT_CREATE(없음 · 조회 실패)
       */
      it('funding 응답 정상 시 nextRoute와 fundingId를 funding 값 그대로 반환', async () => {
        // funding 대역: 200 {fundingId, status, nextRoute: FUNDING_HOME}
        const res = await request(BASE_URL).post(LOGIN_PATH).send(validBody({ code: 'has-active-funding' })).expect(200);

        expect(res.body.nextRoute).toBe('FUNDING_HOME');
        expect(typeof res.body.fundingId).toBe('string');
      });

      it('funding 시간 초과 · 오류(재시도 뒤에도) 시 로그인은 성공하고 nextRoute는 GIFT_CREATE 반환', async () => {
        // funding 대역: 시간 초과 또는 5xx. 경고 로그에는 회원 ID만 남김
        const res = await request(BASE_URL).post(LOGIN_PATH).send(validBody({ code: 'funding-down' })).expect(200);

        expect(res.body).toHaveProperty('accessToken');
        expect(res.body.nextRoute).toBe('GIFT_CREATE');
        expect(res.body.fundingId).toBeNull();
      });
    });
  });
});
