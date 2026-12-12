# 로컬 통합 실행 (Phase 3 Step 1 백엔드 준비)

- 작성: 데브-백, 2026-12-12  
- 범위: 화면(3000)이 Mock(4010) 대신 실제 서버 3개를 쓰도록 하는 로컬 진입점(8080) · 카카오 대역 · 실행 스크립트  
- 근거: dev-plan 2.3 · 10-2 · 10-3, HighLevel 8.1.1 · 11.2.1, cache-db-design 3.1(RL-01 ~ RL-04)  

## 1. 구성

| 구성 요소 | 위치 | 포트 | 역할 |  
|----------|------|:----:|------|  
| 로컬 개발 프록시 | `tools/local-gateway/` | 8080 | EXT-09(API Gateway + Lambda 인가자 + WAF)의 로컬 대체 |  
| 카카오 대역 | `tools/local-kakao-stub/` | 8090 | EXT-01 카카오 서버 흉내(로컬 전용, 키 없이 로그인 흐름 확인) |  
| 로컬 실행 스크립트 | `tools/run-local.py` | - | `.env` 값 전달 + 서비스 3개 · 프록시 · 대역 시작 · 중지 · 상태 |  
| 확인 스크립트 | `tools/verify-local.py` | - | 프록시 경유 로그인 · 인증 · 위조 헤더 · 사진 주소 확인(10개 항목) |  

- 서비스 3개는 기존 `{서비스}/.run/*.run.xml` 그대로 `run-backend.py`가 실행함(member 8081, funding 8082, share 8083)  
- 프록시 · 대역은 `.temp/local-run/`에 만든 실행 설정 복사본으로 실행함(Git 제외). 서비스 run.xml은 수정하지 않음  

## 2. 프록시 동작 (운영 Gateway와 같은 순서)

1. 브라우저 사전 요청(OPTIONS): 허용 출처(`CORS_ALLOWED_ORIGINS`, 기본 `http://localhost:3000`)만 204, 그 밖은 403. Max-Age 7200초  
2. 경로 분배: `/api/v1/members` → member, `/api/v1/fundings` · `/api/v1/invitations` → funding, `/api/v1/share` → share  
   - `/internal/**`와 모르는 경로는 404(내부 경로는 Gateway를 거치지 않음)  
3. 인증: 공개 경로(명세 `security: []` 10개: 로그인, 친구 경로 7개, 미리보기, 마무리 카드 조회) 외에는 Bearer JWT(ES256) 필수.  
   서명 · 만료 · `sub`가 어긋나면 401 `UNAUTHORIZED`. 공개 목록에 없는 경로는 기본적으로 보호 쪽으로 처리함  
4. 헤더: 들어온 `X-Member-Id` · `X-Internal-Token` · `X-Operator-Id` · `X-Forwarded-*`는 항상 버리고,  
   JWT 검증을 통과한 경로에만 `X-Member-Id`(= `sub`)를 넣음. `Authorization`은 서비스에 넘기지 않음  
5. 요청 횟수 제한(고정 창 5분, 메모리): RL-01 받을 곳 열람 10회(IP + 경로), RL-02 신고 · 수정 20회(IP + 경로),  
   RL-03 사진 올리기 20회(IP), RL-04 카카오 로그인 30회(IP). 초과 시 429 `TOO_MANY_REQUESTS` + `Retry-After`.  
   `GATEWAY_RATE_LIMIT_ENABLED=false`로 끌 수 있음(반복 시험용). `amount-check`는 설계대로 제한 대상 아님  
6. 응답: 서비스가 붙인 CORS 헤더는 지우고 프록시가 허용 출처에만 붙임. 서비스 연결 실패 502, 시간 초과 504  
7. 로그: 메서드 · 경로 · 상태만 남김. 초대 토큰은 `{token}`으로 가림, 쿼리 · 헤더 · 본문은 남기지 않음  

## 3. 실행 방법

사전 조건: `docker compose up -d`(PostgreSQL · LocalStack), 서비스 3개의 `.venv`(`pip install -e .`)  

```text
python test-data/load.py                 # 시연 데이터 적재(처음 또는 초기화할 때)
python tools/run-local.py start          # 서비스 3개 + 프록시 8080 + 카카오 대역 8090 시작(기동 확인까지 대기)
python tools/run-local.py status         # 포트별 UP / DOWN
python tools/verify-local.py             # 프록시 경유 확인 10개 항목
python tools/run-local.py stop           # 전부 중지(이 프로젝트 포트의 프로세스만 종료)
```

- 로그: `.temp/local-run/logs/{서비스}.log`  
- 화면(3000)의 API 진입 주소: `http://localhost:8080`(`.env`의 `VITE_API_BASE_URL`을 비워 두고 `MOCK_MODE=false`이면  
  `tools/generate-runtime-env.sh`가 `GATEWAY_PORT`로 구성함). 프론트 연동은 데브-프론트가 이어서 진행함  
- 카카오 대역으로 로그인하는 방법  
  - API 직접 호출: `POST /api/v1/members/auth/kakao` 본문 `{"code": "local-{카카오 회원 번호}", "redirectUri": "<허용 주소>"}`.  
    시연 계정 101은 `local-test-kakao-0101`(시드 번호 `test-kakao-NNNN`을 그대로 씀). 모르는 번호는 새 회원으로 가입됨  
  - 화면에서 이동: 로그인 주소를 `http://127.0.0.1:8090/oauth/authorize?redirect_uri=…&state=…`로 두면 로그인 화면 없이  
    `redirect_uri?code=…&state=…`로 돌아옴(허용 목록 밖 주소로는 이동하지 않음, `member=test-kakao-0102`로 계정 선택)  

## 4. 키와 비밀값 처리

| 값 | 담당자 `.env`에 있으면 | 없으면 |  
|----|----------------------|-------|  
| `INTERNAL_TOKEN` · `EDIT_TOKEN_SECRET` | 그 값 사용 | 로컬 임시 값을 `.temp/local-secrets.env`에 한 번 만들어 계속 사용 |  
| `JWT_SIGNING_KEY`(ES256 개인 키) | 그 키로 서명, 공개 키를 계산해 프록시에 전달 | 임시 키 쌍을 `.temp/local-jwt-private.pem`에 한 번 만들어 계속 사용 |  
| `KAKAO_REST_API_KEY` · `KAKAO_ADMIN_KEY`(· `KAKAO_CLIENT_SECRET`) | 진짜 카카오 사용(자동 선택) | 카카오 대역 사용 |  

- 서명 키는 member만, 프록시는 공개 키 파일(`.temp/local-jwt-public.pem`, `JWT_VERIFY_KEY_PATH`)만 읽음  
- `run-backend.py`는 `.env`를 읽지 않으므로 `run-local.py`가 run.xml이 `${이름}`으로 참조하는 값만 골라 환경변수로 넘김.  
  값은 화면 · 로그 · 생성 파일에 남기지 않음(복사본 run.xml에는 `${이름}`이 그대로 있음). OS 환경변수가 `.env`보다 우선함  
- `test-data/load.py --tokens [--jwt]`도 같은 임시 값 · 키를 읽어 서비스와 같은 수정 토큰 · JWT를 계산함  
- 위 `.temp/` 파일은 Git에서 빠짐. 커밋하지 않음  

## 5. 카카오 키를 `.env`에 넣은 뒤 할 일

1. `.env`에 `KAKAO_REST_API_KEY` · `KAKAO_CLIENT_SECRET` · `KAKAO_ADMIN_KEY`(필요 시 `JWT_SIGNING_KEY`)를 넣음  
2. 카카오 개발자 콘솔에 Redirect URI `http://localhost:3000/auth/kakao/callback`을 등록함(member `ALLOWED_REDIRECT_URIS` 기본값과 같음)  
3. `python tools/run-local.py start`: 키가 있으면 자동으로 진짜 카카오(`kauth.kakao.com` · `kapi.kakao.com`)로 전환됨.  
   `--kakao real`(키 없으면 오류) · `--kakao stub`(대역 강제)로 직접 고를 수 있음  
4. 화면의 카카오 JavaScript 키(`VITE_KAKAO_JS_KEY`)는 프론트 빌드 쪽 값이며 이 스크립트와 무관함  
5. `JWT_SIGNING_KEY`를 새로 넣으면 기존 임시 키로 받은 JWT는 무효가 되므로 다시 로그인함  

## 6. 사진 주소 어긋남 정리

- 원인: share는 사진을 `photos/{키}.jpg`로 저장하고(`share/app/domain/photo_rules.py` `storage_path_for`, 설계 share.puml  
  "선물 사진 주소 = public_url(storage_path_for(photo_key))"), funding은 `PHOTO_BASE_URL + 키`로 주소를 만들어 어긋났음  
- 판단: share가 맞음. 키는 share가 발급하고(`photoKey`, 응답 `url` 예시 `…/photos/{키}.jpg`) 저장 경로 규칙도 share가 정함.  
  funding 명세의 `gift/2026/12/…jpg` 키는 예시 문자열임  
- 수정: `funding/app/application/support.py` `photo_url`이 `{PHOTO_BASE_URL}/photos/{키}.jpg`로 만듦.  
  시험 키를 share 형식으로 바꾸고 주소 규칙 시험 1개 추가(`test_domain_rules.py`). funding 실행 설정의 `PHOTO_BASE_URL`은 변경 없음  
- 정리: `test-data/load.py`는 `photos/{키}.jpg` 한 경로에만 올림(두 경로 우회 제거)  

## 7. 확인 결과 (2026-12-12, 이 PC)

| 항목 | 기대 | 결과 |  
|------|------|------|  
| (a) 대역 로그인 → JWT → 프록시 경유 내 펀딩 조회 | 200 | 통과(로그인 200, 조회 200) |  
| (b) JWT 없이 주인공 경로 | 401 | 통과 |  
| (c) 위조 `X-Member-Id` | 헤더만 401, JWT와 함께면 JWT 회원으로 처리, 변조 JWT 401 | 통과(3건) |  
| (d) 초대 토큰으로 친구 요약 | 200 | 통과(상태 OPEN) |  
| (e) 사진 주소 열림 | 200 · image/jpeg | 통과(12,021바이트, `photos/{키}.jpg` 한 경로) |  
| (f) `/internal` 차단 · CORS | 404 · 허용 출처 헤더 | 통과 |  

시험 실행 결과

| 대상 | 결과 |  
|------|------|  
| member | 100 통과, 4 건너뜀(DB 컨테이너 필요 시험) |  
| funding | 141 통과, 4 제외(DB 컨테이너 필요 시험) |  
| share | 123 통과, 5 건너뜀(DB 컨테이너 필요 시험) |  
| tools/local-gateway | 86 통과(경로 표를 api/*.yaml 42개 작업과 대조, 위조 헤더 · 알고리즘 혼동 · 횟수 제한 · 실제 소켓 시험 포함) |  
| tools/local-kakao-stub | 8 통과(member의 `KakaoOAuthGateway` 운영 코드와 맞물림 시험 포함) |  

- 프록시 · 대역 시험 실행: `member/.venv/Scripts/python -m pytest tools/local-gateway`(PyJWT · PyYAML이 있는 가상환경이면 어디든 가능)  
- 건너뛴 시험은 이번 실행에서 켜지 않았음(이번 확인은 실제 서비스 기동으로 대체)  

## 8. 확인 필요 사항

| # | 내용 | 영향 |  
|---|------|------|  
| 1 | 프록시 경로 표는 명세 기준(공개 10 · 보호 20). 명세가 늘면 `tools/local-gateway/tests/test_routes.py`가 실패해 알려 줌 | 경로 추가 시 표 갱신 |  
| 2 | 기본 횟수 제한이 로컬에서도 켜져 있어 같은 PC에서 받을 곳 열람을 5분에 11번 하면 429. 반복 시험은 `GATEWAY_RATE_LIMIT_ENABLED=false` | 화면 시험 방법 |  
| 3 | 카카오 대역은 사용자 ID를 문자열(`test-kakao-NNNN`)로 돌려줌(실제 카카오는 숫자). member는 문자열로 받아 문제 없음 | 없음 |  
| 4 | 프론트의 카카오 로그인 시작 주소가 `kauth.kakao.com`으로 고정이면 대역 `/oauth/authorize`로 바꿔야 함(프론트 범위) | 데브-프론트 확인 |  
| 5 | `.env.example`에 `JWT_VERIFY_KEY_PATH`(로컬 프록시 전용) · `KAKAO_STUB_PORT`가 없음. 필요하면 키 추가(값 없음) | 선택 |  

## 9. 연동 후속 수정 (2026-12-12, 화면 연동 중 찾은 서버 쪽 문제 3건)

| # | 증상 | 원인 | 조치 |  
|---|------|------|------|  
| 1 | 대역으로 로그인하면 닉네임이 "로컬회원" | 대역이 모든 회원에게 같은 닉네임을 돌려주고, member는 로그인마다 카카오 닉네임으로 회원 닉네임을 덮어씀(설계 대로).  
  시드 101 · 105가 "로컬회원"으로 바뀌어 있었음 | 대역이 `test-data/seed/01-member.sql`에서 {카카오 회원 번호: 닉네임}을 읽어 돌려줌(`KAKAO_STUB_SEED_FILE`, run-local이 전달).  
  시드에 없는 번호는 "로컬회원". 이미 바뀐 값은 `python test-data/load.py`로 되돌림 |  
| 1 | 101로 로그인해도 `/start`(`GIFT_CREATE`, `fundingId` null) | 서버 오류 아님. 101은 작성 중(DRAFT)이고 설계상 "진행 중"은 OPEN · PAUSED뿐임.  
  funding 내부 호출(S1-a)은 정상(200)이며 member가 `nextRoute`를 그대로 전달함. DRAFT는 `/start`에서 선물 올리기 단계가 이어서 불러옴(`POST /fundings`가 기존 초안 반환) | 서버 변경 없음. 진행 중 펀딩 화면은 시드 102(OPEN) 등으로 확인 |  
| 2 | 105(받음 확인 완료)로 로그인하면 `/start` | 서버가 설계와 같음. `CLOSED_CORRECTION`은 "종료 + 종료 뒤 7일 안 + 다 받았어요 전"만이며(funding-api 내부 `/active`, FR-22),  
  확인을 마친 펀딩은 `GIFT_CREATE` · `fundingId` null임 | 서버 변경 없음. 확인을 마친 펀딩의 감사 카드 · 탈퇴 진입은 로그인 응답으로 찾을 수 없는 설계 공백이라 담당자 결정 필요(아래 "담당자 결정이 필요한 설계 공백" 참고) |  
| 3 | 감사 카드 저장 PUT 첫 호출 약 2초 | share가 funding(S2)을 `http://localhost:8082`로 처음 부를 때 `localhost`가 `::1`을 먼저 시도하고,  
  Windows에서 닫힌 IPv6 포트 연결 거부가 약 2.03초 걸림(재현: 파이썬 `socket.create_connection(("::1", 8082))` 2.03초).  
  이후 호출은 연결 재사용으로 빠름. 로그인의 member → funding 첫 호출(2.7초)도 같은 원인 | `tools/run-local.py`가 실행 설정 복사본의 `FUNDING_BASE_URL` · `MEMBER_BASE_URL` · `SHARE_BASE_URL`을 `127.0.0.1`로 바꿈(`ipv4_service_urls`).  
  원본 run.xml은 그대로 |  

측정(share 직접 호출 · 재시작 직후 첫 호출, 이 PC)

| 구간 | 수정 전 | 수정 후 |  
|------|:------:|:------:|  
| 마무리 카드 저장 PUT 첫 호출(프록시 경유) | 2,047 ~ 2,650ms | 약 510ms |  
| 같은 PUT 두 번째 이후 | 16 ~ 57ms | 24 ~ 58ms |  
| 카카오 로그인 첫 호출 | 약 2,700ms | 약 710ms |  

- 남은 첫 호출 약 0.5초는 연결 · 클라이언트 준비 비용이며 두 번째부터 사라짐  
- 브라우저는 `localhost`를 동시 시도(IPv4 · IPv6)하므로 화면 → 프록시(8080)에는 영향 없음  
- 화면이 로그인 대역을 쓰는 주소는 `VITE_KAKAO_AUTHORIZE_URL`(127.0.0.1:8090) 그대로 두면 됨  

### 대역에서 계정 고르기

- 화면: `frontend/.env.development`의 `VITE_KAKAO_STUB_MEMBER=test-kakao-0102`처럼 시드 번호를 지정하면 로그인 화면 없이 그 계정으로 들어옴  
- 로그인 직후 이동 결과(시드 기준)

| 계정 | 닉네임 | nextRoute | 화면 이동(현재 화면 코드) |  
|------|--------|-----------|-----------------------|  
| 101 | 민지 | `GIFT_CREATE` | `/start`(작성 중 초안 있음) |  
| 102 | 서준 | `FUNDING_HOME` | `/funding` |  
| 103 | 하은 | `CLOSED_CORRECTION` | `/funding` |  
| 105 | 유나 | `GIFT_CREATE` | `/start`(받음 확인 완료) |  

### 담당자 결정이 필요한 설계 공백

- 받음 확인을 마친 주인공은 다시 로그인하면 `/start`로만 가서 이미 끝난 펀딩의 마무리 카드 · 탈퇴 진입이 없음.  
  카드 · 탈퇴 입구를 설정 메뉴 등 고정 위치에 두거나, 확인 뒤 일정 기간 `CLOSED_CORRECTION` 비슷한 값을 돌려주는 방안이 있음.  
  후자는 funding-api `/internal/v1/fundings/active`와 member-api `nextRoute` 값 변경이라 설계 수정 승인 뒤 반영함  
- 서비스 로그(해결, 2026-12-12): 마스킹 필터(member · share)가 인자를 비우지 않고 문자열 인자만 가리도록 고침.  
  uvicorn 접근 로그 형식을 그대로 두고 `--- Logging error ---`이 0건임
