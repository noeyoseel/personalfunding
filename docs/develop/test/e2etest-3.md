# E2E 시험 결과 3회차 (제품 검증 개선 1회차 D-09 ~ D-12 반영 재검증)

- 작성: 가디언(QA 엔지니어), 2026-12-12  
- 목적: 결정 ① ~ ④(D-09 ~ D-12) 반영 화면 · 흐름을 실제 서버 기준으로 다시 찍고 시험해 피오 · 도그냥 재검증 증거 확보  
- 근거 문서: `docs/develop/verify-fix-spec_20261212.md`, `dev-plan.md` D-09 ~ D-12,  
  `frontend-integration-result.md` 12 · 13장, `backend-result-funding.md` 10 · 11장  
- 환경: 화면 3000(`npm run dev:live`) → 프록시 8080 → member 8081 · funding 8082 · share 8083,  
  카카오 대역(`--kakao stub`), 375 x 812, 요청 횟수 제한 끔(`GATEWAY_RATE_LIMIT_ENABLED=false`)  
- 시드: 실행 직전 · 탐색 직전 · 종료 뒤 `python test-data/load.py`(옵션 없음)로 적재  
- 화면 · 서버 코드는 고치지 않음. 수정은 시험 코드 · 행위 계약만

## 1. 결과 요약

| 구분 | 건수 | 내용 |
|------|:----:|------|
| 본 시험 PASS | 35 | TC-01 ~ 29, 32 ~ 35, 37, 38 (Playwright 36개 중 35 통과) |
| 본 시험 FAIL | 0 | - |
| BLOCKED | 3 | TC-30 장애 주입, TC-31 부하, TC-36 역산 200건(별도 환경 필요, 1 · 2회차와 같음) |
| 증거 촬영 · 탐색 | 19 시험 통과 | `e2e/explore/iter3.spec.ts` A1 ~ A7 · B1 ~ B7 · C1 ~ C3 · D1 · E1 |
| 잘못된 입력 탐색 | 33건 | 링크 칸 15 + 붙여넣기 4 + 기록 · 남의 ID · 탈퇴 창 · API 위조 14 |
| 결함 | Critical 0 · Major 0 · Minor 3 · Info 4 | 6장 |
| 친구 화면 금액 노출 | 0 | 선물 가격 · 목표 금액 · 남은 금액 · % 없음(5장) |

## 2. 실행 명령과 결과 줄

| # | 명령 | 결과 줄(그대로) |
|:-:|------|-----------------|
| 1 | `test/design-contract: npx tsc --noEmit` | `exit=0` |
| 2 | `python test-data/load.py` (시험 전) | `member.member 13`, `funding.funding 18`, `funding.report 115` |
| 3 | `GATEWAY_RATE_LIMIT_ENABLED=false python tools/run-local.py start --kakao stub` | `모두 기동됨: member=8081, funding=8082, share=8083, local-gateway=8080, local-kakao-stub=8090` |
| 4 | `frontend: npm run dev:live` | `VITE v8.4.2  ready in 540 ms`, `Local: http://localhost:3000/` |
| 5 | `e2e: E2E_ITER=3 npx playwright test` | `1 skipped`, `35 passed (2.2m)` |
| 6 | `e2e: E2E_ITER=3 npx playwright test -c playwright.explore.config.ts` | `17 passed (1.9m)` (뒤에 D1 `1 passed (9.1s)`, E1 `1 passed (6.9s)` 추가 실행) |
| 7 | `python tools/run-local.py stop` | `중지 완료: 5/5개` |
| 8 | 3000 포트 vite만 종료 `taskkill //PID 28244 //T //F` | `성공: PID 28244인 프로세스(PID 44808인 자식 프로세스)가 종료되었습니다.` |
| 9 | 포트 확인 | `포트 3000 · 8080 ~ 8083 · 8090 LISTEN 없음` |
| 10 | `python test-data/load.py` (종료 뒤 복구) | 아래 행 수 표와 같음 |

시드 복구 뒤 행 수(`python test-data/load.py --counts`, 시험 전과 같음)

| 표 | 행 수 | 표 | 행 수 |
|----|:----:|----|:----:|
| member.member | 13 | funding.receiver | 11 |
| member.pending_deletion | 2 | funding.activity_log | 567 |
| funding.funding | 18 | share.photo | 9 |
| funding.report | 115 | share.closing_card | 3 |
| funding.report_correction | 6 | share.activity_log | 10 |

## 3. 행위 계약 추가 (listMyFundings)

- 파일: `test/design-contract/funding/내펀딩기록조회.spec.ts`(새), 기존 계약 파일 머리말 · `expectError` 형식 그대로  
- 원본 시퀀스 `docs/design/sequence/inner/funding-내펀딩기록조회.puml` 분기 3개 → `it` 3개

| 분기 | it |
|------|----|
| alt 회원 ID 헤더 없음 또는 UUID 아님 | 401 `UNAUTHORIZED` 반환 |
| else 회원 ID 확인 | 본인 목록(최근 만든 순) 200, `no-store`, 금액 · 받을 곳 · 초대 주소 필드 없음, DRAFT · PURGED 없음 |
| loop 펀딩마다 | 화면 기준 상태(OPEN · PAUSED · CLOSED_GOAL · CLOSED_DEADLINE), 진행 중 · 멈춤은 `closedAt` null, 끝난 것은 값 있음 |

- 타입 검사 `exit=0`, 계약 전체 `it` 257 → 260개(실행하지 않는 참고 자료라 타입 검사만)

## 4. 본 시험 TC 결과표 (`E2E_ITER=3`)

| TC | 이름 | 결과 | 시간 |
|----|------|:----:|-----:|
| TC-01 | 카카오 인가 코드로 로그인(대역) | PASS | 5.4s |
| TC-02 | 로그인 직후 이동: 진행 중 · 작성 중 · 정정 기간 | PASS | 5.4s |
| TC-03 | 선물 정보 저장 | PASS | 3.4s |
| TC-04 | 목표 금액 저장(5만 ~ 100만 원) | PASS | 2.1s |
| TC-05 | 인원 바꿔 1인 예상액 보기 | PASS | 35.5s |
| TC-07 | 계좌번호로 전환 저장 | PASS | 13.5s |
| TC-06 | 카카오페이 송금 링크 저장(D-12 순서 · toss.me · 그 밖 호스트 · 바꾸기 · 서버 422 3건) | PASS | 2.2s |
| TC-08 | 모자랄 때 · 남을 때 기준 저장 | PASS | 1.3s |
| TC-09 | 생일 · 마감 저장 | PASS | 1.7s |
| TC-10 | 마지막 확인 후 펀딩 열기 | PASS | 4.4s |
| TC-11 | 초대 문구 고르기 | PASS | 1.5s |
| TC-12 | 공유 · 링크 복사 | PASS | 1.7s |
| TC-13 | 가입 없이 초대 링크 열기 | PASS | 1.9s |
| TC-14 | 주인공은 정확한 값, 친구는 % 없음 | PASS | 1.8s |
| TC-15 | 추천 금액 보기 | PASS | 1.6s |
| TC-16 | 보탤 금액 정하기 | PASS | 1.8s |
| TC-17 · 19 · 18 | 송금 앱 다녀와 "보냈어요" 신고(단추 "카카오페이로 보내기") | PASS | 8.7s |
| TC-37 | 종료 전 내 신고 수정(3회 제한) | PASS | 2.0s |
| TC-20 | 동시 50건 신고 합계 | PASS | 0.9s |
| TC-21 | 신고로 목표 도달 → 종료 | PASS | 4.8s |
| TC-22 | 마감 지남 → 주기 작업 종료 | PASS | 1.8s |
| TC-23 | 이름별 목록 고치기 · 되돌리기 | PASS | 3.6s |
| TC-24 | 신고 없는 입금 더하기 | PASS | 1.9s |
| TC-25 | 다 받았어요 → 재로그인 → 메뉴 → 내 펀딩 기록 → 마무리(설문 숨김) | PASS | 4.1s |
| TC-26 | 삭제 기한 지난 받을 곳 정리 | PASS | 0.6s |
| TC-27 | 마무리 카드 저장 · 공유 | PASS | 2.3s |
| TC-38 | 운영자 멈춤 · 되돌리기 | PASS | 2.1s |
| TC-28 | health 3개, 마이그레이션 버전 0001 · 0002 · 0001 | PASS | 0.2s |
| TC-29 | 측정 기록에 개인 정보 없음 | PASS | 0.7s |
| TC-35 | activity_log로 KPI 항목 산출 | PASS | 0.1s |
| TC-32 | 안내줄 숨김 · 동의 줄 · 돈 보관 표 없음 | PASS | 1.7s |
| TC-34 | 탈퇴 · 보관 기간 삭제 | PASS | 2.8s |
| TC-30 · 31 · 36 | 별도 환경 필요 | BLOCKED | - |
| GAP-01 | API 오류 시 화면 유지 | PASS | 5.5s |
| GAP-06 | 개발 도구 · 시험용 화면 미노출 | PASS | 1.0s |
| TC-33 | 카카오톡 안 브라우저 · 접근성 · 375px | PASS | 1.0s |

- 접근성: `inspect.jsonl` 기준 33개 화면(본 시험 29 + 탐색 4: 기록 108 · 마무리 105 · 마지막 확인 · 친구 끝남 105)  
  axe 위반 0, 375px 가로 넘침 0, NaN · undefined 등 이상 문자열 0  
- TC-05 35.5s는 2회차와 같은 시험(인원 50명까지 하나씩 바꿈)이라 결함으로 보지 않음

### 4.1 D-09 ~ D-12 반영 확인 (본 시험 + 촬영)

| 결정 | 확인 내용 | 결과 | 근거 |
|------|-----------|:----:|------|
| ① D-09 메뉴 | 시작 · 내 펀딩 · 마무리 화면 머리 오른쪽 메뉴 단추 44 x 44, `aria-label="메뉴"` | 확인 | x3-02, x3-28-*(3개 화면) |
| ① | 메뉴 항목: 주소 값 없음 → "내 펀딩 기록" · "탈퇴하기"만(문의 · 약관 · 처리방침 숨김) | 확인 | explore A2 `items: 내 펀딩 기록, 탈퇴하기`, `links: []` |
| ① | 108 기록 4건, 최근 것부터, 상태 "마감됐어요" + "○월 ○일 끝남", 금액 없음 | 확인 | x3-03, API `items` 4건 · `no-store` · 금지 키 없음 |
| ① | 105 기록 "받기 마무리함" → 마무리 화면 | 확인 | x3-04, x3-05, TC-25 |
| ① | 기록에서 고른 끝난 펀딩이 초안으로 착각되지 않음(105 → 시작 → 선물 올리러 가기) | 확인 | E1: `POST /api/v1/fundings 409`, "생일 펀딩은 1년에 1번 열 수 있어요.", x3-29 |
| ② D-10 | 마무리 화면 설문 안내 · 단추: 주소 비어 숨김 | 확인 | A3 `survey 0`, `surveyText 0`, x3-05 |
| ③ D-11 | 로그인 동의 한 줄 "시작하면 이용약관과 개인정보 처리방침에 동의하게 돼요." 주소 없어 링크 0 | 확인 | A1, x3-01 |
| ③ | 친구 화면 "주소 미정" 0, 설문 링크 0(105 · 103 · 104 끝남 화면) | 확인 | A7, x3-14, x3-18-* |
| ③ | 멈춤 화면: "운영자가 확인하는 중이에요."만, 옛 문구 "아래 안내줄로" 없음 | 확인 | A6, x3-12 |
| ④ D-12 | 받을 곳: 계좌번호 먼저 · 처음 고른 값 계좌번호, 문구 명세 5.2대로 | 확인 | A4, x3-06 |
| ④ | toss.me 전용 문구, 직접 열어 보기 막힘, 저장 요청 0 | 확인 | x3-07, TC-06 |
| ④ | 그 밖 호스트 일반 문구 + "계좌번호로 바꾸기" → 계좌 선택 · 오류 지움 | 확인 | x3-08, x3-09 |
| ④ | 카카오페이 링크 저장 200 → 마지막 확인 "카카오페이 송금 링크 (확인함)" | 확인 | A5 `put 200`, x3-10, x3-11 |
| 공통 | 탈퇴 확인 창 문구 · 단추 명세와 같음 | 확인 | x3-13 |

## 5. 친구 화면 금액 노출 확인 (D-04)

화면 글자 전체를 줄로 나눠 `원` · `%` · `0,000` 형태를 찾음(A7 · C3). 응답 본문은 금지 키 정규식(`FORBIDDEN_KEYS`)으로 검사

| 화면 | 찾은 줄 | 판정 |
|------|---------|------|
| 초대(102) | 없음 | 노출 0 |
| 보탤 금액(102) | "1만 원", "2만 원", "원"(입력 칸 단위) | 친구 본인이 고르는 금액 · 단위. 가격 · 목표 · 남은 금액 · % 아님 |
| 보내기 전(102) | "10,000원을"(본인이 고른 금액) | 같음 |
| 끝남(105 · 103), 마감(104) | 없음 | 노출 0 |
| 친구용 응답(초대 · 미리보기) | 금지 키 0 | 노출 0 |

- 결론: 선물 가격 · 목표 금액 · 남은 금액 · % 노출 0. 본 시험 TC-13 · 14 · 18 · 27 단정문도 통과

## 6. 잘못된 입력 탐색 결과

### 6.1 링크 칸 (107 새 초안, 화면 미리 검사 vs 화면 저장 vs 서버 직접)

| # | 입력 | 화면 미리 검사 | 화면 저장 | 서버 직접 PUT | 판정 |
|---|------|----------------|-----------|---------------|------|
| L01 | 앞뒤 공백 | 통과 | 200, 공백 뺀 값 전송 | 200 | 정상 |
| L02 | `https://QR.KAKAOPAY.COM/…` | 통과, 새 창은 소문자 주소로 열림 | 200, 대문자 그대로 전송 | 200 | 정상(Info I-1) |
| L03 | 끝 점 `qr.kakaopay.com.` | 막힘(일반 문구) | 보내지 않음 | 422 `UNSUPPORTED_LINK_HOST` | 정상 |
| L04 | 사용자정보 `guardian@` | 막힘 | 보내지 않음 | 422 `UNSUPPORTED_LINK_HOST` | 정상 |
| L05 | 포트 `:443` | 막힘 | 보내지 않음 | 422 `UNSUPPORTED_LINK_HOST` | 정상 |
| L06 | 빈 포트 `qr.kakaopay.com:/x` | 막힘 | 보내지 않음 | **200 저장** | 불일치(M-1) |
| L07 | `http://` | 열기 누르면 `INVALID_LINK` 문구 | 보내지 않음 | 422 `INVALID_LINK` | 정상 |
| L08 | 긴 주소 2100자 | 열기 누르면 `INVALID_LINK` 문구 | 보내지 않음 | 422 `VALIDATION_FAILED` | Info I-2 |
| L09 | 2048자 경계 | 통과 | 200 | 200 | 정상 |
| L10 | 역슬래시 `qr.kakaopay.com\@evil.example.net/x` | **통과**, 새 창은 `qr.kakaopay.com/@evil…`로 열림 | 확인 체크 뒤 422 `UNSUPPORTED_LINK_HOST` | 422 | 불일치(M-2), 저장 안 됨 |
| L11 | 전각 점 `qr．kakaopay．com` | **통과**, 새 창은 `qr.kakaopay.com/x` | 확인 체크 뒤 422 | 422 | 불일치(M-2), 저장 안 됨 |
| L12 | `qr.kakaopay.com.evil.com` | 막힘 | 보내지 않음 | 422 `UNSUPPORTED_LINK_HOST` | 정상 |
| L13 | `javascript:alert(1)` | 열기 누르면 `INVALID_LINK` 문구, href `#` | 보내지 않음 | 422 `INVALID_LINK` | 정상 |
| L14 | 탭 포함 | 같음 | 보내지 않음 | 422 `INVALID_LINK` | 정상 |
| L15 | `qr.kakaopay.com/#@evil.com` | 통과, 새 창 카카오페이 주소 | 200 | 200 | 정상(호스트는 카카오페이) |

### 6.2 붙여넣기 줄바꿈 (클립보드 → Ctrl+V)

| # | 붙여넣은 글 | 칸에 들어간 값 | 결과 |
|---|-------------|----------------|------|
| P1 | 주소 + 끝 줄바꿈 | 줄바꿈 사라짐 | 정상 |
| P2 | 주소 가운데 줄바꿈 | 줄바꿈이 공백으로 바뀜 `…/guar dian` | 열기 누르면 "https://qr.kakaopay.com/ 으로 시작해야 해요." (M-3) |
| P3 | 앞 CRLF + 주소 + CRLF | 앞 공백 1칸 | 열기 · 저장 정상(앞뒤 공백 제거) |
| P4 | "카카오페이로 송금받기" + 줄바꿈 + 주소 | 안내문과 주소가 공백으로 이어짐 | P2와 같은 문구(M-3). 실제 카카오페이 공유 문구 형식은 확인 못 함(가정) |

### 6.3 기록 · 남의 ID · 위조 · 탈퇴 창

| # | 시도 | 결과 | 판정 |
|---|------|------|------|
| X1 | 로그인 없이 `/funding/history` 직접 접근 | `/`(로그인 화면)로 보냄, funding API 호출 0 | 정상(x3-22) |
| X2 | 가짜 토큰을 저장소에 넣고 `/funding/history` | API 401 → 토큰 지움 → `/` | 정상(x3-23) |
| X3 | API 토큰 없이 `GET /api/v1/fundings` | 401 | 정상 |
| X4 | 토큰 없이 `X-Member-Id: 108` 머리글만 위조 | 401 `UNAUTHORIZED` | 정상 |
| X5 | 101 토큰 + `X-Member-Id: 108` 위조 | 200, `items []`(101 본인 기준, 108 기록 안 보임) | 정상: 프록시가 머리글 덮어씀 |
| X6 | 잘못된 Bearer | 401 | 정상 |
| X7 | `DELETE` · `PATCH /api/v1/fundings` | 405 · 405 | 정상 |
| X8 | 108 로그인 + 저장소 펀딩 ID를 102로 바꾸고 `/funding` | 서버 404, "내용을 불러오지 못했어요. / 다시 시도", 102 정보 0 | 누출 없음(Info I-3) |
| X9 | 같은 방법 105 ID로 `/funding/closed` · `/funding/card`, 103 ID로 `/funding/invite` | 모두 404, 같은 화면, 정보 0 | 누출 없음(x3-24-*) |
| X10 | `/funding/history?fundingId=102` 주소 조작 | 무시, 108 본인 기록만 | 정상 |
| X11 | 탈퇴 창 열고 닫기 6회(아니요 · Esc · 바깥 누름 반복) + 메뉴 창 4회 | DELETE 요청 0, 회원 행 유지, 끝난 뒤 열린 창 0, 닫으면 포커스가 메뉴 단추로 돌아옴 | 정상(x3-25) |
| X12 | 탈퇴 창 바깥 누름 | 닫히지 않음(실수 막기 `modal`, UIUX 8.5 설계), Tab 4회 모두 창 안에 머묾 | 정상(x3-27) |
| X13 | 탈퇴 확정 "탈퇴하기" 빠르게 두 번(107) | DELETE 1회 204, `/`로 이동, 토큰 지움, 회원 행 0 → 다시 `/funding/history` 접근 시 `/` | 정상(x3-26), 시드로 복구 |
| X14 | funding 서비스 8082 직접 + `X-Member-Id` 위조 | 200 | Info I-4 |

## 7. 결함 목록

| ID | 심각도 | 담당 후보 | 내용 | 근거 |
|----|--------|-----------|------|------|
| M-1 | Minor | 데브-백(또는 데브-프론트) | 빈 포트 주소 `https://qr.kakaopay.com:/x`를 화면은 "카카오페이 송금 링크만 쓸 수 있어요"로 막지만 서버는 200으로 저장. 화면 · 서버 규칙이 "포트 표시가 있으면 거절"에서 어긋남(서버 `urlparse().port`가 빈 포트를 None으로 봄). 브라우저는 `qr.kakaopay.com/x`로 열어 안전 문제는 없음. 화면 우회(API 직접)에서만 생김 | explore B1 L06, x3-20-link-L06 |
| M-2 | Minor | 데브-프론트 | 역슬래시(`qr.kakaopay.com\@evil.example.net/x`) · 전각 점(`qr．kakaopay．com`) 주소를 화면 미리 검사가 통과시킴(브라우저 URL 해석이 `\`를 `/`로, 전각 점을 점으로 바꿈). 주인공이 "직접 열어 보기" → 체크까지 마친 뒤 "다음"에서야 서버 422로 거절됨. 서버가 막아 저장 · 친구 노출은 없음. 화면 검사가 원문에 `\` · 아스키 아닌 글자가 있으면 막아야 서버와 같음 | B1 L10 · L11, x3-20-link-L10 · L11 |
| M-3 | Minor | 데브-프론트 · 도그냥(문구) | 붙여넣은 글의 줄바꿈이 공백으로 바뀌면(주소 중간 줄바꿈, 안내문 + 주소) "링크 주소를 다시 확인해 주세요. https://qr.kakaopay.com/ 으로 시작해야 해요."가 나옴. 칸 값이 이미 그 주소로 시작해 원인을 알 수 없음. 공백 안내 또는 글 안에서 주소만 골라내기 필요 | B2 · C1 P2 · P4, x3-21b-paste-message-open |
| I-1 | Info | - | 대문자 호스트 주소가 원문 그대로 저장됨(`https://QR.KAKAOPAY.COM/…`). 친구 쪽 열기는 브라우저가 소문자로 바꿔 정상. 저장 전 호스트 소문자 정리는 선택 사항 | B1 L02 |
| I-2 | Info | 데브-백 | 2048자 넘는 링크를 서버에 직접 보내면 `INVALID_LINK`가 아니라 `VALIDATION_FAILED`(요청 형식 검사가 먼저). 화면은 미리 막아 사용자 영향 없음. API 명세 오류 코드 설명에 함께 적을지 판단 | B1 L08 |
| I-3 | Info | 데브-프론트 | 남의 · 지워진 펀딩 ID가 저장소에 남으면 주인공 화면이 "내용을 불러오지 못했어요. / 다시 시도"만 보이고 다시 눌러도 404 반복, 메뉴 · 처음으로 가는 길 없음. 조작이나 드문 경우(다른 기기 정리 등)에만 생김. 404면 "펀딩을 찾을 수 없어요" + 시작 화면으로 권장 | X8 · X9, x3-24-* |
| I-4 | Info | 파이프(배포) | funding 8082를 직접 부르면 `X-Member-Id`만으로 남의 기록 조회 가능. 설계상 Gateway 뒤에만 열리는 포트라 로컬에서만 해당. 운영 배포 때 서비스 포트를 바깥에 열지 않는지 확인 필요 | B4 `directFundingPort 200` |

- 1 · 2회차 결함(D1 ~ D5) 재발 없음. 본 시험 FAIL 0

## 8. 스크린샷 목록 (`.temp/iter-3/`, 375 x 812)

### 8.1 재검증 증거(탐색 시험, `x3-` 붙음)

| 파일 | 설명 |
|------|------|
| x3-01-login-consent.png | 로그인 화면, 단추 아래 동의 한 줄(주소 없어 이름만 굵은 글자) |
| x3-02-menu-open.png | 108 시작 화면 메뉴 창: 내 펀딩 기록 · 탈퇴하기 |
| x3-03-history-108.png | 108 내 펀딩 기록 4건(마감됐어요 · ○월 ○일 끝남, 금액 없음) |
| x3-04-history-105.png | 105 내 펀딩 기록 "받기 마무리함" 카드 |
| x3-05-closed-105-no-survey.png | 기록 → 105 마무리 화면, 설문 안내 · 단추 숨김, 머리 오른쪽 메뉴 |
| x3-06-receiver-default.png | 받을 곳 기본값: 계좌번호 먼저 · 선택됨 |
| x3-07-receiver-tossme.png | toss.me 입력: 토스아이디 종료 안내, 직접 열어 보기 막힘 |
| x3-08-receiver-other-host.png | 다른 주소: "카카오페이 송금 링크만 쓸 수 있어요" + 계좌번호로 바꾸기 |
| x3-09-receiver-switch-account.png | "계좌번호로 바꾸기" 누른 뒤 계좌번호 선택 · 오류 지움 |
| x3-10-receiver-kakaopay-filled.png | 카카오페이 링크 입력 · 직접 열어 보기 · 체크 완료 |
| x3-10b-receiver-kakaopay-saved.png | 저장 뒤 받을 곳 다시 열기 |
| x3-11-review.png | 마지막 확인: 받을 곳 "카카오페이 송금 링크 (확인함)" |
| x3-12-paused-106.png | 멈춤 화면 "운영자가 확인하는 중이에요."만 |
| x3-13-withdraw-dialog.png | 탈퇴 확인 창(메뉴에서 열기) |
| x3-14-friend-status-105.png | 친구 끝남 화면(105): 설문 링크 없음, 금액 없음 |
| x3-15-friend-invite-102.png | 친구 초대 화면(102): 금액 · % 없음 |
| x3-16-friend-amount-102.png | 친구 보탤 금액 화면: 본인 금액 선택지만 |
| x3-17-friend-send-102.png | 친구 보내기 전 화면(계좌): 본인 금액만 |
| x3-18-friend-status-103.png | 친구 끝남 화면(103): 설문 링크 없음 |
| x3-18-friend-status-104.png | 친구 마감 화면(104): 설문 링크 없음 |
| x3-20-link-L02.png | 대문자 호스트 입력 뒤 저장 시도 |
| x3-20-link-L03.png | 끝 점 주소: 막힘 |
| x3-20-link-L06.png | 빈 포트 주소: 화면은 막힘(서버는 저장, M-1) |
| x3-20-link-L10.png | 역슬래시 위장: 체크까지 된 뒤 서버 422 문구(M-2) |
| x3-20-link-L11.png | 전각 점: 같은 현상(M-2) |
| x3-21-paste-message.png | 안내문 + 링크 붙여넣기 직후 |
| x3-21b-paste-message-open.png | 직접 열어 보기 누른 뒤 "…으로 시작해야 해요" 문구(M-3) |
| x3-22-history-no-login.png | 로그인 없이 기록 주소 → 로그인 화면 |
| x3-23-history-fake-token.png | 가짜 토큰 → 401 → 로그인 화면 |
| x3-24-foreign-102-_funding.png | 남의 ID(102) 주입 → 불러오지 못했어요 |
| x3-24-foreign-103-_funding_invite.png | 남의 ID(103) 초대 알리기 → 같음 |
| x3-24-foreign-105-_funding_card.png | 남의 ID(105) 고마움 카드 → 같음 |
| x3-24-foreign-105-_funding_closed.png | 남의 ID(105) 마무리 → 같음 |
| x3-25-withdraw-repeat-end.png | 탈퇴 창 열고 닫기 반복 뒤 시작 화면 |
| x3-26-withdraw-double.png | 탈퇴 두 번 누름 뒤 로그인 화면(DELETE 1회) |
| x3-27-withdraw-outside-tab.png | 탈퇴 창 바깥 누름 뒤에도 창 유지 |
| x3-28-menu-overlap-108.png | 메뉴 창 열림(시작, 움직임 끝난 뒤) |
| x3-28-menu-overlap-105.png | 메뉴 창 열림(마무리, 아래 막대 단추 가리지 않음) |
| x3-28-menu-overlap-106.png | 메뉴 창 열림(내 펀딩 멈춤) |
| x3-29-start-after-history-105.png | 기록에서 105 고른 뒤 선물 올리러 가기 → 1년 1번 안내 |

- 참고: 처음 찍은 x3-02는 창이 올라오는 움직임(0.28초) 중간이라 아래 막대 단추가 비쳐 보였음.  
  `elementFromPoint`로 창 안 글자 · 탈퇴하기가 모두 창 위에 있음을 확인(D1)하고, 움직임 뒤 촬영으로 다시 찍음. 결함 아님

### 8.2 본 시험 스크린샷(`tc-` 붙음, 58장) 중 이번 변경 관련

| 파일 | 설명 |
|------|------|
| tc-06-toss.png, tc-06.png | 받을 곳 toss.me 안내, 카카오페이 링크 확인 완료 |
| tc-25-menu.png, tc-25-history.png, tc-25.png | 재로그인 뒤 메뉴 → 기록 → 마무리(설문 숨김) |
| tc-32.png, tc-32-login.png | 친구 초대 화면 안내줄 숨김, 로그인 동의 줄 |
| tc-34-dialog.png | 내 펀딩 화면 아래 "탈퇴하기" 글자로 연 탈퇴 창(기존 경로 유지) |

## 9. 바꾼 시험 코드

| 파일 | 내용 |
|------|------|
| `test/design-contract/funding/내펀딩기록조회.spec.ts` | 새 행위 계약(it 3) |
| `e2e/explore/iter3.spec.ts` | 새 탐색 · 촬영 시험(19개). 본 시험과 상태를 나누려고 폴더 분리 |
| `e2e/playwright.explore.config.ts` | 탐색 전용 설정(`testDir: ./explore`, 결과 폴더 따로) |

- `e2e/tests/scenarios.spec.ts` · `helpers.ts`는 고치지 않음(데브-프론트 13장 반영본 그대로 통과)  
- 탐색 원자료: `.temp/iter-3/explore.jsonl`(A2는 재촬영으로 2번 기록됨), 실행 로그 `.temp/e2e-iter3.log`, `.temp/explore-iter3*.log`

## 10. 확인 못 한 것

- 실제 휴대폰 · 카카오톡 안 브라우저에서 메뉴 · 새 창 열기, 실제 붙여넣기 동작(iOS · 안드로이드 키보드)  
- 진짜 카카오페이 송금 링크와 실제 공유 문구 형식(M-3의 P4는 가정한 문구)  
- 주소 값(문의 · 약관 · 처리방침 · 설문)이 들어간 상태의 화면: 값이 없어 링크 있는 모양은 코드 분기로만 존재  
- TC-30 장애 주입 · TC-31 부하 · TC-36 역산 200건(별도 환경)  
- 화면 낭독기로 메뉴 · 기록 화면 읽기
