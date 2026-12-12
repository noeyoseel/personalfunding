# wishmoa 개발 단계 최종 보고서 (Final Report)

- 작성: 가디언(QA 엔지니어), 2026-12-12, npd develop Phase 4 / Step 3  
- 범위: HighLevel 14.1 Phase 1 스프린트 1 ~ 4(서비스 3개 · 화면 19개 + 로그인 처리). AWS 구축 · 시범 운영 제외  
- 진행 조건: TEST_MODE AUTO, 개발 산출물은 2026-12-12 main에 올라감(e52ebf8, 카카오 공유 수정 포함)  
- 작성 방법: 근거 파일(맨 아래 9장)만 읽어 정리하고, 스텁 검출 grep 3종만 직접 실행함.  
  이번 작성 중 서버 · 화면 · e2e(브라우저 자동 시험)는 켜지 않음. `.env` · `frontend/.env.development.local` 내용은 열지 않음  
- 표기: PASS(통과) / FAIL(실패) / BLOCKED(시험 환경이 없어 못 함) / 미검증(아직 실제로 불러 보지 않음) / 미확인(확인 못 함)  

## 요약

1. **최종 판정: 조건부 통과**. 시험에서 찾은 결함은 열린 Critical(치명) 0 · Major(중요) 0. 배포 전 필수 6건(7장),  
   시범 운영 전 Major 4건(확인 공백 4, 6장) 남음. 개인정보 보관 규칙 공백 3건(R-29 ~ R-31)은 같은 날 D-14로 해결  
2. 프로토타입 커버리지: 화면 19/19(100%), 기능 112/114(98.2%, 외부 키 의존 2건 빼면 112/112 100%), 화면 연결 FAIL 0  
3. 시험: API 41개 360건 PASS(실패 8건 고친 뒤 재시험), 브라우저 자동 시험 35 PASS · FAIL 0 · BLOCKED 3, 접근성 위반 0  
4. 외부 연동 13개: PASS 2(EXT-01 카카오 로그인 · EXT-02 카카오톡 공유, 로컬 주소 기준) · FAIL 0 · 미검증 11  
5. 스텁 검출: 가짜 이름 상수 0 · TODO류 0(처음 1건이던 시험 입력값 "HACK"을 "UNKNOWN_EVENT"로 바꾼 뒤 재검사) · 가짜 이벤트 로그 0  

---

## 1. 시험 과정

### 1.1 단계별 흐름 (모두 2026-12-12, 1 · 2단계 일부는 12-11)

| 순서 | 단계 | 한 일 | 회차별 결과 | 근거 |
|:-:|------|-------|------------|------|
| 1 | Phase 2 / Step 1 · 2 · 4 | 서버 3개(API 41개), 화면 19개 + D-01 4종, 시험용 자료 | pytest member 100 · share 123 · funding 140 통과, 화면 빌드 · 검사 오류 0, 시드 2회 연속 적재 행 수 같음(회원 13 · 펀딩 18 · 신고 115) | backend-result-*.md, frontend-result.md, test-data.md |
| 2 | Phase 3 / Step 1 | 프로토타입 사전 점검, 화면을 실제 서버에 연결 | 사전 점검 화면 19/19(100%), Major 1 · Minor 5. Major M-01은 프로토타입도 같은 동작이라 변경 없음. 실제 연결 흐름 F1 ~ F7 통과(F7은 탈퇴 창까지) | prototype-precheck.md, frontend-integration-result.md 2 · 3장 |
| 3 | Phase 3 / Step 3 | API 41개 curl(명령줄 호출) 시험 360건 | 1차 PASS 352 · FAIL 8(API 단위 35/41). 숫자 칸 엄격 검사 · 프록시 동시 접속 · 로그 오류 고친 뒤 FAIL 8건 재시험 모두 PASS | api-test-result.md |
| 4 | Phase 3 / Step 4 | 프로토타입 커버리지 3회 | 기능 106 → 111 → 112/114, 연결 FAIL 1 → 1 → 0. 3회차 조건부 통과(루프 상한) | prototype-coverage-1 ~ 3.md |
| 5 | Phase 4 / Step 1 | 브라우저 자동 시험(Playwright) TC 38개 | 1회차 PASS 32 · FAIL 3 · BLOCKED 3(결함 D1 ~ D5) → 2회차 PASS 35 · FAIL 0 · BLOCKED 3, 접근성 26화면 위반 0 | e2etest-1 · 2.md |
| 6 | Phase 4 / Step 2 1차 판정 | 피오(PO) · 도그냥(SP) 제품 검증 | 피오 조건부(Critical 0 · Major 4 · Minor 6), 도그냥 조건부(Critical 0 · Major 3 · Minor 10) | verify-po-2.md, verify-sp-2.md, M-03 사실확인 |
| 7 | 개선 1회차 | 담당자 결정 D-09 ~ D-12(메뉴 · 내 펀딩 기록, 설문 숨김, 주소 숨김 · 동의 한 줄, 송금 링크 카카오페이만) | e2e 3회차 PASS 35 · FAIL 0 · BLOCKED 3, 잘못된 입력 탐색 33건(Minor 3 · Info 4), 접근성 33화면 위반 0. 피오 조건부(Major 0), 도그냥 심미 통과 · 사용성 조건부(Major 1) | e2etest-3.md, verify-po-3.md, verify-sp-3.md |
| 8 | 개선 2회차 | 도그냥 · 피오 · 가디언 지적 수정(시작 화면 기록 단추, 링크 검사 화면 · 서버 맞춤, 띄어쓰기 안내 등) | e2e(4회째 실행) 최종 35 passed · FAIL 0, 접근성 29 + 16화면 위반 0. 도그냥 심미 · 사용성 모두 통과(Major 0) | frontend-integration-result.md 14장, backend-result-funding.md 12장, verify-sp-4.md |
| 9 | 담당자 결정 D-13 반영 | 탈퇴 창 "아니요" 단추, 키 없을 때 공유 단추 이름, 기록 상태 글자, 받을 곳 이름 | e2e(5회째 실행) 최종 35 passed · FAIL 0, 접근성 29 + 10화면 위반 0. 피오 · 도그냥 재검증은 하지 않음 | frontend-integration-result.md 15장, dev-plan.md D-13 |
| 10 | 진짜 카카오 키 확인 | 담당자가 키 4칸 입력, 클로니가 실제 로그인 · 공유 확인 | EXT-01 PASS. EXT-02 처음 FAIL(사진 없는 펀딩 공유 거절) → `kakaoFeed.ts` 수정, 화면 단위 시험 13/13 → PASS | 2026-12-12 클로니 확인 기록(3장) |

### 1.2 반복 횟수 제한

| 항목 | 상한 | 실제 | 판정 |
|------|:----:|:----:|:----:|
| Phase 3 / Step 4 커버리지 수정 루프 | 3회 | 3회 | 충족(상한 도달, Critical 0 · Known Gaps 기록) |
| Phase 4 / Step 1 재시험 | 3회 | 1회(1회차 → 2회차) | 충족 |
| Phase 4 / Step 2 개선 | 2회 | 2회 | 충족. D-13 반영은 개선 루프 뒤 담당자 결정 반영이며 e2e로만 확인 |

### 1.3 최종 결과 수치

| 구분 | 최종 값 | 근거(가장 최신) |
|------|--------|----------------|
| API 시험 | 41개 360건, FAIL 8건 재시험 PASS. 단, 1차 뒤 바뀐 코드로 360건 전체 재실행은 하지 않음 | api-test-result.md "수정 후 재시험" |
| 서버 단위 시험 | member 102 통과, funding 293 통과 · 3 건너뜀 · 5 제외, share 127 통과 · 5 건너뜀, 로컬 프록시 91 통과 | api-test-result.md, backend-result-funding.md 11 · 12장 |
| 서버 DB 통합 시험 | funding 5 통과(로컬 PostgreSQL) | backend-result-funding.md 11장 |
| 화면 단위 시험 | 13/13(카카오 공유 시험 3개 추가 뒤), tsc · oxlint · build 통과 | 2026-12-12 클로니 확인 기록 |
| 브라우저 자동 시험 | TC 38개 중 PASS 35 · FAIL 0 · BLOCKED 3(TC-30 장애 주입 · TC-31 부하 · TC-36 역산 200건) | e2etest-2 · 3.md, frontend-integration-result.md 15.2 |
| 접근성(axe 자동 검사) | 마지막 실행 29화면 + 별도 10화면 위반 0(WCAG 2.1 A · AA) | frontend-integration-result.md 15.2 |
| 친구 화면 금액 노출 | 선물 가격 · 목표 금액 · 남은 금액 · % 노출 0(화면 글자 · 응답 본문 모두) | e2etest-3.md 5장 |
| 제품 검증 | 피오 조건부 통과(Major 0), 도그냥 심미 · 사용성 통과(Major 0) | verify-po-3.md, verify-sp-4.md |

- 근거 차이: 브라우저 자동 시험 문서(e2etest-3)는 D-09 ~ D-12 반영 시점 결과이고, 이후 개선 2회차 · D-13 반영 뒤 결과는  
  데브-프론트 기록(frontend-integration-result 14 · 15장)에 있음. 둘 다 35 PASS이며 15장이 최신  
- 카카오 공유 수정(`kakaoFeed.ts`) 뒤에는 브라우저 자동 시험을 다시 돌리지 않음(7장 R-08)  

---

## 2. 프로토타입 커버리지

### 2.1 최종 결과 (prototype-coverage-3.md 기준)

| 항목 | 결과 |
|------|------|
| 화면 커버리지 | 19/19 (100%), MISSING 0 · N/A 0 |
| 기능 커버리지 | 112/114 (98.2%). 전체 116 = PASS 112 · PARTIAL(일부만 동작) 2 · MISSING 0 · N/A 2 |
| 외부 키 의존 제외 | 112/112 (100%). PARTIAL 2건은 모두 카카오 JavaScript 키(EXT-02) 의존(FN-10-03 · FN-14-04) |
| 화면 간 연결성 | PASS 13 / FAIL 0 |
| 공통 요소 | 위쪽 막대 · 아래 창 3종 · 토스트 모두 PASS |
| 판정 | 통과(조건부). 루프 상한 도달, Critical 0 |

### 2.2 반복 이력

| 회차 | 화면 | 기능 | 연결성 | 주요 조치 |
|:-:|------|------|--------|-----------|
| 1 | 19/19 (100%) | 106/114 (93.0%) | FAIL 1 | 최초 검증 |
| 2 | 19/19 (100%) | 111/114 (97.4%) | FAIL 1 | M-01 · M-02 · M-05 · m-01 ~ m-03 수정 |
| 3 | 19/19 (100%) | 112/114 (98.2%) | FAIL 0 | M-03 수정(인원 다 참 → 17화면 유지 + 안내) |

### 2.3 N/A 항목과 근거

| 기능 ID | 내용 | 근거 |
|---------|------|------|
| FN-00-03 | 로그인 화면 "친구가 보낸 링크로 왔어요" | dev-plan 0장 제외 범위 "프로토타입 시연 도구" |
| FN-11-08 | "(시연) 마감 시각이 지난 상태로 보기" | 같음 |

### 2.4 Known Gaps (남은 차이) 와 그 뒤 해소 여부

| 항목 | 등급 | 3회차 상태 | 지금 상태 | 근거 |
|------|------|-----------|----------|------|
| M-04: FN-10-03 초대 알리기 카카오톡 공유 창 | Major(외부) | 키 없음, 링크 복사로만 동작 | **해소**. 진짜 키로 공유 기록 choice=KAKAO, 담당자 카카오톡에 피드 카드 수신. 단 PC 카카오톡 카드 단추 문제 남음(3장). 커버리지 재검증은 하지 않아 2.1 수치는 그대로 둠 | 클로니 확인 기록 |
| M-04: FN-14-04 고마움 카드 카카오 공유 창 | Major(외부) | 같음 | **미확인**. 진짜 키로 고마움 카드 공유를 해 본 기록 없음 | - |
| m-04 받음 확인 뒤 다시 로그인하면 카드 · 탈퇴 입구 없음 | Minor(설계 공백) | 담당자 판단 대기 | **해소**. D-09 메뉴 · 내 펀딩 기록 추가, e2e TC-25 PASS, 피오 M-04 해결 판정 | e2etest-3.md 4.1, verify-po-3.md 2.1 |
| m-05 사전 점검 허용 차이 | Minor | 허용 | 허용(변경 없음) | prototype-coverage-3.md |
| m-06 인원 다 참일 때 17화면 토스트 시점 · 단추 유형 | Minor | 남음 | 남음(고친 기록 없음) | prototype-coverage-3.md |
| 인원 다 참 + 이미 알린 친구 재진입 | Minor(미확인) | 시드로 만들 수 없음 | 미확인 | prototype-coverage-3.md |
| 실기기 · 카카오톡 안 브라우저 · 화면 낭독 | 방법 한계 | 미확인 | 미확인(7장 R-02) | 전 회차 공통 |

---

## 3. 외부 연동 검증 현황

- 근거: AGENTS.md design 절(제공자), dev-plan.md 10-6(환경변수), local-integration.md 4 · 5장, backing-service-result.md,  
  EXT-01 · 02는 2026-12-12 클로니 직접 확인 기록. 비밀값은 적지 않음  
- 집계: **PASS 2 · FAIL 0 · 미검증 11**(EXT-03 ~ 09 개발 범위 안 7, EXT-10 · 11 배포 단계 2, 크리덴셜 없는 연동 2)  
- 주의: AGENTS.md `### develop` 외부 연동 줄은 아직 EXT-01 · 02를 "미설정"으로 적고 있어 갱신 필요(클로니 몫)  

### 3.1 연동별 표

| EXT-ID | 제공자 | 크리덴셜 | 실호출 결과 | 로컬 대체 | 미검증 사유 · 설정 방법 |
|--------|--------|----------|:----------:|-----------|------------------------|
| EXT-01 | 카카오 로그인 | 설정됨(2026-12-12, `.env` 3칸) | **PASS**(로그인) · 미검증(탈퇴 연결 끊기) | 가짜 카카오 대역 8090(`run-local.py start --kakao stub`) | 설정: `.env`의 `KAKAO_REST_API_KEY` · `KAKAO_CLIENT_SECRET` · `KAKAO_ADMIN_KEY`, 발급처 카카오 디벨로퍼스 앱 "wishmoa". 어드민 키로 카카오 연결 끊기는 실제 호출 안 함. 배포 때 운영 주소의 리다이렉트 URI 추가 등록 · `ALLOWED_REDIRECT_URIS` 갱신 필요 |
| EXT-02 | 카카오 JavaScript SDK(카카오톡 공유) | 설정됨(2026-12-12, `frontend/.env.development.local`) | **PASS**(처음 FAIL → 수정 → PASS) | 키 없으면 링크 복사로 넘어감 | 설정: `VITE_KAKAO_JS_KEY`, `VITE_KAKAO_SDK_URL`(공식 2.8.5), `VITE_KAKAO_SDK_INTEGRITY`(파일 해시), 카카오 디벨로퍼스 JS SDK 도메인. 남은 점: PC 카카오톡 카드 단추 "모바일에서 확인해 주세요", 웹 도메인에 localhost 등록 불가 → 배포 도메인 등록 뒤 확인(추정 원인, 미확정) |
| EXT-03 | AWS KMS(받을 곳 암호화) | 미설정 | 미검증 | LocalStack 4.9 KMS 별칭 `alias/wishmoa-receiver-local`. DB에 암호문만 저장됨을 LocalStack 기준으로 확인(TC-06 · 07) | 진짜 AWS 계정 없음. 설정: `KMS_KEY_ID` · `AWS_DEFAULT_REGION`, 발급처 AWS 콘솔 KMS, 배포 단계에서 권한(IAM 역할) 연결 |
| EXT-04 | Amazon S3(사진 저장) | 미설정 | 미검증 | LocalStack S3 버킷 `wishmoa-photo-local`, 사진 올리기 201 · 주소 열림 200 확인 | 설정: `PHOTO_BUCKET` · `PHOTO_CDN_BASE_URL`, 발급처 AWS 콘솔 S3. 사진 정리 작업의 실제 삭제 대상은 미검증(api-test-result) |
| EXT-05 | CloudFront(사진 · 화면 전달) | 미설정 | 미검증 | 캐시 무효화는 로컬 가짜 구현, 주소는 로컬 값 | 설정: `CDN_DISTRIBUTION_ID` · `INVITE_BASE_URL` · `PHOTO_BASE_URL`, 발급처 AWS 콘솔 CloudFront(배포 단계) |
| EXT-06 | SSM Parameter Store(정책값 · 문구 설정) | 미설정 | 미검증 | LocalStack SSM `/wishmoa/local/funding` 6개 | 설정: `POLICY_PARAMETER_PREFIX` · `CONTENT_PARAMETER_PREFIX`(+ 캐시 시간), 발급처 AWS 콘솔 Systems Manager |
| EXT-07 | Secrets Manager(비밀값 보관) | 미설정 | 미검증 | `.env` 또는 `.temp/local-secrets.env` · 임시 JWT 키 파일(Git 제외) | 설정: `INTERNAL_TOKEN` · `JWT_SIGNING_KEY` · `EDIT_TOKEN_SECRET` · `JWT_VERIFY_KEY_SECRET_ID`, 발급처 AWS 콘솔 Secrets Manager(배포 단계) |
| EXT-08 | RDS PostgreSQL | 미설정(운영) | 미검증(운영) | docker PostgreSQL 18(실제 DB로 시험, Alembic 적용 · DB 통합 시험 통과) | 설정: `DB_DSN` · `DB_SCHEMA`(서비스별 계정), 발급처 AWS 콘솔 RDS(배포 단계) |
| EXT-09 | API Gateway REST + Lambda 인가자 + WAF | 미설정 | 미검증 | 로컬 프록시 8080(`tools/local-gateway`, JWT 검증 · 머리글 덮어쓰기 · 요청 횟수 제한) | 설정: `VITE_API_BASE_URL`, 배포 단계 구성. 운영 관문에 `GET /api/v1/fundings` 등록 필요(S-2), 서비스 포트 외부 비공개 확인 필요(I-4) |
| EXT-10 | ECR · EKS · GitHub Actions OIDC | 미설정 | 미검증 | 없음(개발 범위 밖) | 배포 단계(`/npd:deploy` · `/npd:cicd`). 운영 방식(EKS/ECS) 예산 판단 D1 대기 |
| EXT-11 | Route 53 + ACM + SNS | 미설정 | 미검증 | 없음(개발 범위 밖) | 배포 단계. 운영 도메인이 정해져야 EXT-01 · 02 도메인 등록 가능 |
| (크리덴셜 없음) | 송금 앱(카카오페이 송금 링크 `qr.kakaopay.com`) | 해당 없음 | 미검증 | 시험은 대역 페이지 · 가상 경로(`qr.kakaopay.com/wishmoa-demo-NNN`) | 진짜 송금 링크가 휴대폰에서 송금 화면으로 열리는지 아무도 확인 못 함. 확인된 것은 가짜 코드 주소가 카카오페이 안내 화면으로 열린다는 것뿐(M-03 사실확인 F7) |
| (크리덴셜 없음) | 링크 미리보기 수집기(카카오톡 등이 초대 링크 미리보기를 읽어 감) | 해당 없음 | 미검증 | 미리보기 API(API-037) PASS, 응답에 금액 · 받을 곳 없음(TC-12) | 바깥 수집기는 공개 주소에서만 읽을 수 있어 배포 뒤 확인 |

### 3.2 EXT-01 · 02 확인 상세 (2026-12-12, 클로니 확인 기록 그대로)

| 항목 | 내용 |
|------|------|
| 키 입력 | 담당자가 직접 4칸 입력(`.env` 3칸 + `VITE_KAKAO_JS_KEY`). 값은 보지 않고 채워짐(각 32자, 서로 다름)만 확인 |
| 카카오 디벨로퍼스 | 앱 "wishmoa", 닉네임만 필수 동의, 리다이렉트 URI `http://localhost:3000/auth/kakao/callback`을 REST API 키 · JS 키 양쪽 등록, 클라이언트 시크릿 사용, JS SDK 도메인 `http://localhost:3000` |
| 화면 설정(키 아님) | SDK 주소 공식 2.8.5, 무결성 해시는 카카오 공개 값과 내려받은 파일 sha384 계산값 일치, `VITE_KAKAO_AUTHORIZE_URL` 빈 값(진짜 카카오. 줄을 지우면 대역으로 돌아감) |
| EXT-01 | `run-local.py start --kakao real` + `npm run dev:live` → "카카오로 시작하기" → 카카오 로그인 화면(KOE 오류 없음) → 담당자 로그인 → `POST /api/v1/members/auth/kakao 200`, 시험용 아닌 회원 1건 생성, 시작 화면 인사 표시 |
| EXT-02 처음 | 선물 사진 없는 펀딩에서 `imageUrl: undefined`를 SDK가 "Illegal argument for imageUrl"로 거절 → 링크 복사로 넘어감(공유 기록 choice=LINK_COPY 3건). 키가 없던 기간엔 늘 링크 복사라 e2e에서 드러나지 않았음 |
| EXT-02 수정 | `frontend/src/utils/kakaoFeed.ts`(사진이 http · https 절대 주소일 때만 imageUrl 넣음), `share.ts`가 사용, `frontend/tests/kakaoFeed.test.ts` 3개 → npm test 13/13, tsc · oxlint · build 통과 |
| EXT-02 수정 뒤 | 공유 기록 choice=KAKAO, 담당자 카카오톡에 피드 카드(제목 · 설명 · wishmoa 앱 표시) 수신 |
| 남은 것 | PC 카카오톡 카드 단추 "모바일에서 확인해 주세요". [제품 링크 관리] > [웹 도메인]이 localhost를 예약 주소로 거절 → 배포 도메인 등록 뒤 확인. 어드민 키 실제 호출 미검증 |
| e2e 조건 | 진짜 키 설정 뒤 e2e 35개는 다시 돌리지 않음. 다시 돌릴 땐 `VITE_KAKAO_AUTHORIZE_URL=` 줄을 지우고 JS 키 칸도 비워야 이전 결과와 같은 조건(키가 있으면 공유 단추 이름 · 로그인 경로가 바뀜) |
| 운영 주의 | dev:live 실행 중 `npm run build`를 하면 prebuild가 `frontend/public/runtime-env.js`를 Mock(4010)으로 다시 만들어 화면이 "내용을 불러오지 못했어요"가 됨 → `.env.live`로 다시 만들어 해결 |

---

## 4. 완료 조건 · 검증 프로토콜 점검

### 4.1 스텁 검출 게이트 (2026-12-12 가디언 직접 실행)

| 검사 | 실행 범위 | 결과 | ALLOW 주석 | 판정 |
|------|----------|:----:|:----------:|:----:|
| (a) `grep -rn "MOCK_\|SAMPLE_\|FAKE_" frontend/src` | frontend/src. 추가로 frontend 전체(node_modules · dist · .env* 제외)도 실행 | 0건 · 0건 | 0 | 충족 |
| (b) `grep -rn "TODO\|FIXME\|HACK"` | 저장소 전체에서 node_modules · .venv · dist · .temp · docs · .git · .env* 제외 | 1건 → **0건** | 0 | 충족 |
| (c) `grep -rn "log.info.*\[EVENT\]"` | (b)와 같은 범위 | 0건 | 0 | 충족 |

- (b) 처음 1건: `funding/tests/test_invitation_api.py:160` — 허용되지 않은 이벤트 이름 `"HACK"`을 보내 422를 확인하는 시험 입력값.  
  데브-백이 `"UNKNOWN_EVENT"`로 바꾸고(시험 통과), 클로니가 같은 범위로 다시 실행해 0건 확인(2026-12-12)  
  ```python
  assert world.client.post(_url(funding.invite_token, "/events"), json={"event": "HACK"}).status_code == 422
  ```
  미완성 표시는 아니지만 규칙상 0건이 아니므로 같은 줄에 `# ALLOW: 거절 대상 이벤트 이름 시험값` 주석을 달거나 값 이름을 바꿔야 함(R-15)  
- ALLOW 주석은 검사 범위 전체에서 0건  

### 4.2 완료 조건 (SKILL.md "완료 조건" 18개)

| # | 조건 | 판정 | 근거 · 단서 |
|:-:|------|:----:|------------|
| 1 | Phase 0 / Step 1 ~ 6, 외부 연동 전 항목 설정 · 미설정 기록 | 충족 | AGENTS.md develop 절. EXT-01 · 02 "설정됨" 갱신 필요 |
| 2 | Phase 1 / Step 1 AI 개발 키트 | 충족 | dev-plan.md, test/design-contract 행위 계약(이후 내 펀딩 기록 1개 추가, it 260개, tsc 통과) |
| 3 | Phase 1 / Step 2 ~ 6 | 충족 | backing-service-result.md, 서비스별 .run 3개. Step 5(AI)는 SKIP |
| 4 | Phase 2 / Step 1 ~ 3 | 충족 | backend-result-*.md, frontend-result.md. Step 3(AI)는 SKIP |
| 5 | Phase 2 / Step 4 시드 2회 연속 적재 | 충족 | test-data.md 3.1 · 203줄 |
| 6 | Phase 3 / Step 1 ~ 3 전체 PASS | 부분 | 360건 중 FAIL 8건 고친 뒤 재시험 PASS. 그 뒤 추가 · 변경된 API(되돌리기 RESTORE, 내 펀딩 기록 조회, 링크 호스트 검사)는 단위 시험 · e2e로만 확인하고 API 360건 체계 전체 재실행은 없음 |
| 7 | Phase 3 / Step 1 사전 점검 화면 100% | 충족 | prototype-precheck.md 19/19 |
| 8 | Phase 3 / Step 4 화면 · 기능 100% + 연결 FAIL 0(상한 시 Critical 0 + Known Gaps) | 충족 | 상한 도달, 기능 112/114(외부 제외 100%), Critical 0, Known Gaps 기록 |
| 9 | Phase 4 / Step 1 전체 TC PASS | 부분 | 38개 중 PASS 35 · FAIL 0 · BLOCKED 3(장애 주입 · 부하 · 역산 200건, 별도 환경 필요) |
| 10 | Phase 4 / Step 2 PO · SP Critical · Major 0 + 회귀 의심 0 | 충족 | verify-po-3(Major 0), verify-sp-4(Major 0). D-13 반영 뒤 재검증은 e2e 35 PASS로만 |
| 11 | Phase 4 / Step 1 · 2 반복 제한 | 충족 | 1.2 표 |
| 12 | Phase 4 / Step 3 Final Report | 충족 | 이 문서 |
| 13 | Phase 5 / Step 1 README.md | 미충족 | 다음 단계(8장) |
| 14 | 에러 0건 | 부분 | 마지막 e2e FAIL 0 · 콘솔 오류 0. 단 마지막 코드 변경(`kakaoFeed.ts`) 뒤 e2e 미재실행 |
| 15 | 스텁 검출 게이트 3종 0건 | 충족 | 4.1: (b) 1건 → 시험 입력값 교체 뒤 0건 |
| 16 | 설계상 외부 의존성 실제 호출 · 검증(미설정은 실제 코드 + 미검증 기록으로 대체) | 충족(대체 규칙) | DB는 실제 PostgreSQL, 카카오 2개 실호출 PASS, AWS는 LocalStack + 실제 SDK 코드, 미검증은 3장에 기록 |
| 17 | Phase 3 완료 시 화면 코드 `MOCK_*` 등 0건 | 충족 | 4.1 (a) |
| 18 | Python pytest 통과 + 금지 import 0건 | 충족 | 1.3 서버 단위 시험, backend-result-funding.md · member-share.md DIP 검사 |

### 4.3 검증 프로토콜 (SKILL.md 8개)

| # | 항목 | 판정 | 근거 |
|:-:|------|:----:|------|
| 1 | 산출물 파일 존재 | 충족 | dev-plan, 서버 3개, frontend, 실행 설정(AI 산출물은 SKIP) |
| 2 | API 시험 전체 PASS | 부분 | 4.2 #6과 같음 |
| 3 | 프로토타입 커버리지 통과(루프 ≤ 3) | 충족 | 2장 |
| 4 | 브라우저 시험 전체 PASS | 부분 | BLOCKED 3 |
| 5 | 제품 검증 Critical · Major 0 + 회귀 의심 0 | 충족 | verify-po-3, verify-sp-4 |
| 6 | 반복 제한 | 충족 | 1.2 |
| 7 | Final Report(프로토타입 커버리지 섹션 포함) | 충족 | 이 문서 2장 |
| 8 | Python DIP 점검 위반 0 | 충족 | backend-result-*.md 정적 검사 |

- 미충족 · 부분 목록: #6(API 전체 재실행 없음), #9(BLOCKED 3), #13(README, 다음 단계), #14(e2e 미재실행)  

---

## 5. 최종 결과 판정 근거

- 결함(고쳐야 하는 잘못): 열린 Critical 0 · Major 0. e2etest-3의 Minor M-1 · M-2 · M-3은 개선 2회차에서 고침  
  (backend-result-funding.md 12장, frontend-integration-result.md 14.1 #2 · #3, verify-sp-4 U-N2)  
- 핵심 흐름(주인공 열기 → 친구 보태기 · 보냈어요 → 맞춰 보기 → 다 받았어요 → 마무리 · 카드)은 로컬 실제 서버에서 e2e로 통과  
- 정책 "친구 화면에 금액 · % 없음"(D-04)은 화면 글자 · 응답 본문 모두 0건  
- 그러나 실제 휴대폰, 진짜 카카오페이 링크, 주소 5개, 운영 환경(AWS) 연동은 하나도 확인되지 않아 **조건부**로 판정  
- 인사이트가 찾은 개인정보 보관 공백(6.2.1)은 시험 실패가 아니라 정리 규칙이 설계에 없는 것(설계 공백). 코드는 설계대로 동작하나  
  시범 운영 전에 담당자가 보관 규칙을 정해야 함  

---

## 6. 남은 문제 · 개선점

- 심각도: Critical(서비스 핵심이 막히거나 돈 · 개인정보 사고) / Major(시범 운영 목표나 신뢰에 지장) / Minor(불편하나 흐름 유지) / Info(참고)  
- 시기: **배포 전 필수** / **시범 운영 전**(배포 뒤 친구 모임을 받기 전) / **뒤로 미룸**  
- "가디언 판정"은 원 문서에 심각도가 없어 이 보고서에서 정한 것  

### 6.1 Critical · Major

| ID | 심각도 | 내용 | 출처 | 시기 | 담당 |
|----|--------|------|------|------|------|
| - | Critical | 없음 | 전 문서 | - | - |
| R-01 | Major(가디언 판정) | 주소 5개 미입력: 문의 · 신고 창구, 이용약관, 개인정보 처리방침(D-07), 주인공 설문, 친구 설문. 지금은 비어 있어 숨김 상태. 약관 · 처리방침은 `docs/legal/`에 초안(법률 자문 전)만 있음 | verify-po-3 5.1 #1 | 시범 운영 전 | 담당자 → 데브-프론트 · 데브-백(S-4) |
| R-02 | Major(가디언 판정) | 실제 휴대폰 · 카카오톡 안 브라우저에서 끝까지 써 보기 미확인(메뉴 · 새 창 · 공유 · 붙여넣기 · 날짜 칸 한국어 표시) | verify-po-3 5.1 #3, verify-sp-4 3장, e2etest-3 10장 | 시범 운영 전 | 담당자 · 가디언 |
| R-03 | Major(가디언 판정) | 진짜 카카오페이 송금 링크가 송금 화면으로 열리는지 미확인 | verify-po-3 5.1 #3, 3장 | 시범 운영 전 | 담당자 · 가디언 |
| R-04 | Info → 배포 전 필수 확인 | funding 서비스 포트(8082)를 직접 부르면 `X-Member-Id`만으로 남의 기록 조회 가능. 운영에서 서비스 포트를 바깥에 열지 않는지 확인(I-4) | e2etest-3 7장, verify-po-3 4.2 | 배포 전 필수 | 파이프 |
| R-05 | Major(가디언 판정) | BLOCKED 3건: TC-30 장애 주입, TC-31 부하(k6), TC-36 목표 금액 역산 200건. 스프린트 4 "규모 · 장애 시험"에 해당 | e2etest-1 ~ 3 | 시범 운영 전(배포 환경에서) | 가디언 · 파이프 |

### 6.2 Minor

| ID | 내용 | 출처 | 시기 | 담당 |
|----|------|------|------|------|
| R-06 | 배포 전 멈춤 검사(S-3) 대상이 문의 · 약관 · 처리방침 3개뿐. 설문 주소 2개 빠짐 → 넣는 것을 잊으면 첫 지표가 소리 없이 빠짐(N-01) | verify-po-3 4.1 | 배포 전 필수 | 파이프 |
| R-07 | 운영 관문에 `GET /api/v1/fundings`(내 펀딩 기록) 등록(S-2) | verify-fix-spec 6장 | 배포 전 필수 | 파이프 |
| R-08 | 카카오 공유 수정(`kakaoFeed.ts`) · 진짜 키 설정 뒤 e2e 35개 미재실행. 키 칸을 비운 조건으로 한 번 다시 돌려야 함 | 클로니 확인 기록 | 배포 전 필수 | 가디언 |
| R-09 | PC 카카오톡 피드 카드 단추 "모바일에서 확인해 주세요". 배포 도메인을 카카오 웹 도메인에 등록한 뒤 확인(원인 추정, 미확정) | 클로니 확인 기록 | 배포 전 필수(도메인 등록 직후) | 담당자 · 데브-프론트 |
| R-10 | 탈퇴 때 카카오 연결 끊기(어드민 키) 실제 호출 미검증 | 클로니 확인 기록 | 시범 운영 전 | 데브-백 · 가디언 |
| R-11 | 고마움 카드 카카오 공유(FN-14-04), 선물 사진 있는 펀딩의 피드 카드 이미지 표시 진짜 키로 미확인 | 2.4, 클로니 확인 기록 | 시범 운영 전 | 가디언 |
| R-12 | 주소 5개가 들어간 상태의 화면 다시 찍기 · 접근성 검사(링크 있는 모양은 시험 주소 사진 3장뿐) | verify-po-3 5.2 #3 | 시범 운영 전(주소 받은 뒤) | 가디언 |
| R-13 | "이미 다 모였어요" 화면에 "이미 보냈다면 주인공에게 직접 알려 주세요" 한 줄 없음(m-02 나머지) | verify-po-3 2.2 | 시범 운영 전(권장) | 데브-프론트 |
| R-14 | 화면 낭독기(스크린 리더) 실제 낭독 미확인. 자동 검사(axe)만 통과 | 전 회차 | 시범 운영 전 | 가디언 |
| R-15 | 스텁 게이트 (b) 1건(시험 입력값 "HACK", ALLOW 주석 없음) | 4.1 | **해결**(2026-12-12, `"UNKNOWN_EVENT"`로 교체, 재검사 0건) | 데브-백 |
| R-16 | 미검증 시험 항목: 사진 올리기 횟수 제한 429(RL-03), HEIC · WEBP · 10MB 경계, 마감 작업 시간 경과 · 재기동 따라잡기, 마이그레이션 2회 연속(새 DB), 로그인 S1-a 실패 대체 경로, 공개 요약 503 | api-test-result 미검증, e2etest-1 5장 | 시범 운영 전 | 가디언 |
| R-17 | 링크 칸 안내 글 속에서 주소만 골라 넣기(P4, 실제 카카오페이 공유 문구 형식은 가정) | verify-sp-4 U-N2 | 뒤로 미룸 | 데브-프론트 · 도그냥 |
| R-18 | 링크 오류가 뜬 채 "다음"을 누르면 체크 오류 줄이 아래 단추 막대 뒤에 걸림(U-N12) | verify-sp-4 3장 | 뒤로 미룸 | 데브-프론트 |
| R-19 | 기록 카드 날짜 줄 위치가 글자 길이에 따라 달라 카드 높이 들쭉날쭉(A-N4) | verify-sp-4 3장 | 뒤로 미룸 | 데브-프론트 |
| R-20 | 그 밖 도그냥 Minor(심미 5 · 사용성 12 중 R-17 ~ R-19 외). D-13으로 U-N5 · U-N6 · U-N11 · 상태 글자는 반영됐으나 도그냥 재확인 없음 | verify-sp-4, frontend-integration-result 15장 | 뒤로 미룸 | 도그냥 · 데브-프론트 |
| R-21 | m-03 "함께한 친구 n명" 세는 기준 설명 없음, m-06 사진 지우기 단추 따로 없음 | verify-po-3 2.2 | 뒤로 미룸 | 데브-프론트 |
| R-22 | 커버리지 m-06(인원 다 참 17화면 토스트 시점 · 단추 유형), 인원 다 참 + 이미 알린 친구 재진입 미확인 | prototype-coverage-3 | 뒤로 미룸 | 데브-프론트 · 가디언 |

### 6.2.1 개인정보 보관 공백 (인사이트 확인, 근거 `docs/legal/약관처리방침_근거_20261212.md` 5장)

- 근거 수준: 인사이트가 코드를 읽어 확인한 것([코드 확인]). 가디언은 G5의 설정값 한 줄만 직접 확인함  
- 심각도는 원 문서에 없어 가디언 판정. 개인정보가 기한 없이 남는 항목은 Major, 기능 · 안내 부족은 Minor · Info  

| ID | 심각도 | 내용 | 원 번호 | 시기 | 담당 |
|----|--------|------|:------:|------|------|
| R-29 | Major(가디언 판정) → **해결**(D-14) | 열지 않은(작성 중) 펀딩은 정리 대상이 아님. 암호화된 받을 곳(계좌번호 등)이 삭제 기한 없이 탈퇴 전까지 남음 | G1 · C4 | 시범 운영 전 | 담당자 · 데브-백 |
| R-30 | Major(가디언 판정) → **해결**(D-14) | 멈춘 펀딩은 마감 · 1년 정리 대상이 아님. 받을 곳은 멈춤 + 7일에 지워지나 친구 별명 · 금액이 탈퇴 전까지 남음 | G2 · C4 | 시범 운영 전 | 담당자 · 데브-백 |
| R-31 | Major(가디언 판정) → **해결**(D-14) | 1년 정리 뒤에도 생일 날짜 · 선물 이름 · 가격 · 목표 금액 · 마감 · 합계 · 사진 키가 기한 없이 남음. PRD(NFR-23)는 "누구인지 알 수 없게 바꿔 통계로만" | G3 · C2 | 시범 운영 전 | 담당자 · 아키 |
| R-32 | Minor(가디언 판정) | 받을 곳 삭제 기한을 멈춤부터 7일로 셈. 멈춘 지 7일 지난 펀딩을 되돌리면 받을 곳이 이미 없음(되돌리기 처리 미정) | G6 · C13 | 시범 운영 전 | 데브-백 |
| R-33 | Minor(가디언 판정) | 1년 보관 값 `report_retention_days = 365`가 임시 값(`funding/app/infrastructure/settings.py` 77줄 주석 "확정 필요") | G5 · C1 | 시범 운영 전 | 담당자 |
| R-34 | Minor(가디언 판정) | 화면 안 신고 기능 없음. 바깥 "문의하기" 링크(주소 없으면 숨김) + 운영자 내부 멈춤 API뿐(FR-29는 "친구 화면 아래 신고하기") | G9 | 시범 운영 전(문의 주소와 함께) | 담당자 · 도그냥 |
| R-35 | Info | 로그아웃 단추 없음. 토큰은 401 응답 · 탈퇴 때만 지워져 같이 쓰는 휴대폰 안내 방식 미정 | G10 · C9 | 뒤로 미룸(처리방침 안내로 대신 가능) | 담당자 · 도그냥 |
| R-36 | Info | 이용 기록(`activity_log`) 보관 기한 없음(펀딩 번호가 남음) | G4 · C3 | 시범 운영 전 | 담당자 · 아키 |

- **D-14 해결 기록 (2026-12-12, 클로니 추가)**: 담당자가 G1 ~ G3 규칙을 정함(dev-plan.md D-14).  
  - G1: 작성 중 펀딩은 마지막 수정(`updated_at`) 뒤 `draft_retention_days`(30일)가 지나면 받을 곳 · 신고까지 통째로 지움  
  - G2: 멈춘 펀딩도 마감 시각과 멈춘 시각 중 늦은 때부터 보관 기간이 지나면 끝난 펀딩과 같이 정리  
  - G3: 정리 때 생일 날짜 · 선물 이름 · 사진 키 · 쇼핑몰 주소 · 친구 별명을 지우고 정정 이력 삭제. 금액은 남기고 시각 칸 7개는 그 달 1일로 낮춤  
  - 구현: 데브-백(funding 코드, Alembic 0003, 새 시험 16개, 수정 전 실패 확인). 설계: 아키(설계 문서 10개)  
  - 클로니 직접 재실행: funding pytest `308 passed, 3 skipped`, 실제 DB 통합 `6 passed`, DB 리비전 0003 · 시드 신고 115건 유지  
  - 남은 점: 정리 뒤 상태가 PURGED 하나라 목표 달성 · 마감 · 멈춤 구분이 남지 않음(통계 필요 시 칸 추가, 담당자 판단).  
    앱 DB 계정의 `report_correction` 삭제 권한은 배포 단계 일. share 사진 정리 작업은 실제로 돌려 보지 않음  

- 약관 · 처리방침: 초안 2개 작성됨(법률 자문 전 · 시행 전). 근거 문서 기준 빈칸 10종(B1 ~ B10) · 확인 필요 19종(C1 ~ C19) ·  
  법률 확인 16종(L1 ~ L16) · 승인 대기 1종(A1 만 14세). 초안 본문의 표시 횟수(두 초안 합계, 맨 위 설명 줄 제외, `grep -o` 직접 셈)는  
  `[빈칸]` 25(처리방침 14 · 약관 11) · `[확인 필요]` 27(22 · 5) · `[법률 확인 필요]` 19(9 · 10)  
  (가디언 grep). 주소 5개 중 약관 · 처리방침 2개는 내용 초안이 있고 주소는 아직 없음(R-01)  

### 6.3 Info

| ID | 내용 | 출처 | 시기 |
|----|------|------|------|
| R-23 | I-1 대문자 호스트 그대로 저장, I-2 2048자 넘는 링크 오류 이름이 `VALIDATION_FAILED` | e2etest-3 7장 | 뒤로 미룸 |
| R-24 | I-3 남의 · 지워진 펀딩 ID가 저장소에 남으면 "다시 시도"만 반복, 처음으로 가는 길 없음 | e2etest-3 7장 | 뒤로 미룸(시범 운영 중 생기면 보탬) |
| R-25 | 주인공 별명 공백만 허용, 탈퇴한 계정 JWT가 만료(7일) 전까지 프록시 통과(서비스는 404) | api-test-result 관찰 사항 | 뒤로 미룸(설계 판단) |
| R-26 | 시연 계정 108은 석 달 사이 펀딩 4건이라 바깥 시연 때는 다른 계정 사용(I-02), 실제 선물 사진 표시 1회 확인(I-03) | verify-po-3 4.1 | 시범 운영 전 |
| R-27 | dev:live 중 `npm run build` 하면 `runtime-env.js`가 Mock 주소로 덮어써짐. 실행 안내(README)에 적어 둘 것 | 클로니 확인 기록 | Phase 5 README 작성 때 |
| R-28 | AGENTS.md 외부 연동 줄 EXT-01 · 02 "미설정" → "설정됨" 갱신 | 3장 | 바로(클로니) |

### 6.4 담당자 판단 대기

| 항목 | 내용 | 출처 | 시기 |
|------|------|------|------|
| D1 운영 방식 예산 | EKS/ECS 선택과 예산(HighLevel 리뷰 D1) | AGENTS.md design 절, dev-plan 0장 | 배포 전 필수 |
| PRD 승인 대기 4건 | 만 14세 이상 제한, FR-27(친구 화면 모인 정도), 시범 운영 금액 한도 100만 원 등, 연 뒤 수정 · 그만두기 제외. 정책 설정값으로 구현돼 값만 바꾸면 됨 | AGENTS.md plan 절, dev-plan 결정 상세 | 시범 운영 전 |
| 동의 한 줄 충분성 | "시작하면 이용약관과 개인정보 처리방침에 동의하게 돼요." 한 줄로 충분한지 법률 확인(인사이트 자문) | verify-po-3 5.1 #4 | 시범 운영 전 |
| m-01 주인공 진행 화면 금액 | "목표 ○원 중" · 남은 금액 보이기 여부(남으면 돌려주기 기준과 연결) | verify-po-3 2.2 · 5.1 #5 | 시범 운영 전(권장) |

---

## 7. 배포 전 필수 목록 (한눈에)

| # | 할 일 | ID |
|:-:|-------|----|
| 1 | 운영 방식(EKS/ECS) 예산 판단 | D1 |
| 2 | 서비스 포트 외부 비공개 확인 | R-04 |
| 3 | 배포 멈춤 검사에 설문 주소 2개 추가 | R-06 |
| 4 | 운영 관문에 내 펀딩 기록 조회 등록 | R-07 |
| 5 | 키 칸을 비운 조건으로 e2e 35개 다시 실행 | R-08 |
| 6 | 배포 도메인 카카오 등록 뒤 PC 카카오톡 카드 단추 확인 | R-09 |
| ~~7~~ | (해결) 스텁 게이트 (b) 1건 → 값 이름 변경으로 0건(2026-12-12) | R-15 |

---

## 8. 최종 판정과 다음 단계

**최종 판정: 조건부 통과** — 시험에서 찾은 결함은 열린 Critical · Major 0이나, 운영 연동 · 실기기 · 주소 5개 ·  
개인정보 보관 규칙 일부가 남아 배포 전 필수 6건과 시범 운영 전 Major 4건을 조건으로 둠(보관 공백 G1 ~ G3은 D-14로 해결)  

- 다음 단계: Phase 5 / Step 1 개발 완료(서비스 중지 → `tools/run-backend.py` · `tools/run-frontend.py` 복사 → README.md 작성)  
  → `/npd:deploy`(배포). README에는 R-27(dev:live 중 빌드 주의)과 3.2의 e2e 실행 조건(키 칸 비우기)을 적을 것  
- 배포 단계에서 7장 1 ~ 4 · 6을, 배포 직후 R-09 · R-10 · R-11을, 시범 운영 전 R-01 ~ R-03 · R-05 · R-12 ~ R-14 · R-16 ·  
  R-32 ~ R-34 · R-36(남은 개인정보 보관 규칙)을 처리  

### 8.1 이 보고서가 확인하지 못한 것

- EXT-01 · 02 결과는 클로니 확인 기록을 옮긴 것이며 가디언이 직접 다시 해 보지 않음  
- 이번 작성 중 서버 · 화면 · e2e를 켜지 않아 수치는 모두 근거 파일 기준. 새로 계산한 커버리지 수치 없음  
- `.temp/` 체크포인트 중 `phase4-step2-checkpoint.json`은 없음(Step 1 · 커버리지 체크포인트는 completed)  

---

## 9. 근거 파일

| 구분 | 파일 |
|------|------|
| 커버리지 | `docs/develop/test/prototype-precheck.md`, `prototype-coverage-1.md` ~ `prototype-coverage-3.md` |
| 브라우저 시험 | `docs/develop/test/e2etest-1.md` ~ `e2etest-3.md`, `e2e/tests/scenarios.spec.ts`, `e2e/explore/iter3.spec.ts` |
| API 시험 | `docs/develop/api-test-result.md` |
| 제품 검증 | `docs/develop/test/verify-po-2.md`, `verify-po-3.md`, `verify-po-2-M03-사실확인_20261212.md`, `verify-sp-2.md` ~ `verify-sp-4.md` |
| 개발 기록 | `docs/develop/dev-plan.md`(0 · 10-6장, 결정 D-01 ~ D-13), `backend-result-funding.md`, `backend-result-member-share.md`, `frontend-result.md`, `frontend-integration-result.md`, `local-integration.md`, `backing-service-result.md`, `test-data.md`, `verify-fix-spec_20261212.md` |
| 진행 상황 | `AGENTS.md` design · develop 절, `.temp/phase3-step4-checkpoint.json`, `.temp/phase4-step1-checkpoint.json` |
| 카카오 실연동 | 2026-12-12 클로니 확인 기록(대화), `frontend/src/utils/kakaoFeed.ts`, `frontend/tests/kakaoFeed.test.ts` |
| 약관 · 처리방침(읽기만) | `docs/legal/약관처리방침_근거_20261212.md`(4 · 5장), `docs/legal/이용약관_초안_20261212.md`, `docs/legal/개인정보처리방침_초안_20261212.md`(인사이트 작성, 법률 자문 전 초안) |
| 설정값 | `funding/app/infrastructure/settings.py` 77줄(`report_retention_days`) |
