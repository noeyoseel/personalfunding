# E2E 시험 결과 2회차 (자동 테스트 모드)

- 작성: 가디언(QA 엔지니어), 2026-12-12, Phase 4 / Step 1-2 재테스트 2회차  
- 시험 코드: `e2e/tests/scenarios.spec.ts`(+ `helpers.ts`), 실행 `E2E_ITER=2 npx playwright test`  
- 환경: 1회차와 같음. 화면 3000(`dev:live`) → 프록시 8080 → member 8081 · funding 8082 · share 8083,  
  카카오 대역(`--kakao stub`), 375 x 812, 요청 횟수 제한 끔(`GATEWAY_RATE_LIMIT_ENABLED=false`)  
- 시드: 실행 직전 `python test-data/load.py`로 적재  
- 스크린샷: `.temp/iter-2/*.png` 57장, 접근성 원자료 `.temp/iter-2/inspect.jsonl`, 시험 중 기록 `notes.log`  

## 1. 결과 요약

| 구분 | 건수 | TC |
|------|:----:|----|
| PASS | 35 | TC-01 ~ 29, 32 ~ 35, 37, 38 |
| FAIL | 0 | - |
| BLOCKED(시험 환경 필요) | 3 | TC-30, TC-31, TC-36 (1회차와 같음) |
| 외부 의존 표기(PASS 안에 포함) | 4 | TC-01, TC-12, TC-27, TC-32 |

- 합계 38개. Playwright 36개 중 35 통과 · 1 건너뜀(TC-30 · 31 · 36 묶음)  
- 1회차 FAIL 3건(TC-19 · TC-23 · TC-33) 모두 PASS 전환  

## 2. 1회차 결함 재확인

| ID | 1회차 | 2회차 | 근거 |
|----|-------|-------|------|
| D1 송금 앱 복귀 | FAIL | 해결 | TC-17 · 19 · 18 한 흐름 통과, 복귀 뒤 보냈어요 알리기로 이어짐 |
| D2 되돌리기 | FAIL | 해결 | 되돌리기 뒤 합계 160,000(기대 같음), 화면 "빠진 신고 2건"으로 복구 |
| D3 글자색 대비 | FAIL | 해결 | axe 26개 화면 위반 0건 |
| D4 단계 표시 ARIA | FAIL | 해결 | 같음 |
| D5 사진 버튼 이름 | FAIL | 해결 | 같음 |

## 3. 사전 실행에서 나온 실패 2건의 원인 판정

| TC | 판정 | 근거 | 조치 |
|----|------|------|------|
| TC-23 마지막 단계 404 | 시험 코드 오류 | 시험이 `fundingId(1084)`로 펀딩 ID를 만들어 `...0002-000000000` + `1084` = 13자리 조각이 됨(UUID 마지막 묶음은 12자리).  
  시드의 실제 ID는 `...0002-000000001084`이므로 존재하지 않는 펀딩 → 404. 서버 · 시드는 정상 | 시험 코드의 ID를 시드와 같은 값으로 수정, 재실행 시 409 `CORRECTION_CLOSED` 확인 |
| TC-20 동시 50건 중 20건 성공 | 시험 실행 조건 | 응답에 TOO_MANY_REQUESTS가 보였다는 점이 일치. 프록시 횟수 제한을 끄지 않은 상태로 실행하면 재현되는 조건.  
  1회차 조건(제한 끔)으로 실행하니 201 x 50, 합계 = 25,000, 같은 신고 ID 재전송 200에 1행 | 제품 결함 아님. 시험 환경변수 확인 규칙을 6장에 명시 |

- 시험 코드 수정 2곳: `scenarios.spec.ts`(1084 펀딩 ID), `helpers.ts`(스크린샷 폴더를 `E2E_ITER`로 선택. 미지정 시 iter-1)  
- 서비스 · 화면 코드 수정 없음  

## 4. 접근성 · 반응형 · 정책 재확인

- axe(WCAG 2.0/2.1 A · AA) 26개 화면 위반 0건(serious · critical뿐 아니라 moderate · minor도 0)  
- 375px 가로 넘침 0건, NaN · undefined 이상 문자열 0건, 카카오톡 안 브라우저 UA로 초대 화면 · 보태기 정상  
- D-04: 친구 화면 · 친구용 응답에 선물 가격 · 목표 금액 · 남은 금액 · 모인 % 없음(TC-13 · 14 · 18 · 27 단정문 통과).  
  주인공 화면 % 미표시(N2)는 유지, API `progressPercent` 77 정확  
- 한계: 화면 낭독기 · 실제 휴대폰 시험은 미검증  

## 5. 남은 항목

- 결함: 없음(Critical · Major · Minor 0)  
- BLOCKED 3건: TC-30 장애 주입, TC-31 부하(k6), TC-36 역산 200건 — 별도 환경 필요  
- 참고 N1(받음 확인 뒤 입구 설계 공백) · N3 · N4 · N5는 1회차와 같아 담당자 판단 대기  
- 미검증: 마이그레이션 2회 연속 실행, 마감 작업 재기동 따라잡기, S1-a 폴백, 공개 요약 503, 진짜 카카오(EXT-01 · 02), 실기기, 화면 낭독  

## 6. 재실행

- `python test-data/load.py` → `GATEWAY_RATE_LIMIT_ENABLED=false python tools/run-local.py start --kakao stub` →  
  `cd frontend && npm run dev:live` → `.temp/iter-2/state.json` · `inspect.jsonl` · `notes.log` 삭제 →  
  `cd e2e && E2E_ITER=2 npx playwright test`  
- 요청 횟수 제한을 켠 채 실행하면 TC-20 등 반복 호출 시험이 429로 실패하므로 반드시 끔  
- 끝난 뒤 `load.py`(옵션 없이)로 시드 복원, `run-local.py stop`, 3000 포트 프로세스만 종료  
