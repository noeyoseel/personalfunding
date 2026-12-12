# 프론트엔드 실제 API 연동 결과 (Phase 3 / Step 1)

- 작성: 데브-프론트, 2026-12-12  
- 범위: 화면(3000)이 Mock(4010) 대신 실제 서버(로컬 프록시 8080)를 쓰도록 전환하고 시드 데이터로 F1 ~ F7 확인  
- 확인 환경: `run-local.py start`(프록시 횟수 제한 끔) + `test-data/load.py` 적재 직후, Chromium 375 × 812, Playwright  
- 스크린샷: `.temp/integration/` 32장  

## 1. 바꾼 것

| 파일 | 내용 |
|------|------|
| `frontend/package.json` | `dev:live` 추가: `frontend/.env.live`(MOCK_MODE=false, GATEWAY_PORT=8080)로 `runtime-env.js`를 만든 뒤 개발 서버 시작 |
| `frontend/.env.live`(새 파일) | 실제 서버용 런타임 설정(비밀값 없음) |
| `frontend/.env.development` | Mock 전용 값(`VITE_DEV_MEMBER_ID` · `VITE_DEV_KAKAO_CODE`) 제거. 카카오 대역 로그인 주소 · 회원 번호 추가 |
| `src/services/api/client.ts` | 개발용 `X-Member-Id` 주입 제거(회원 구분은 Bearer 토큰만, 프록시가 헤더를 만듦) |
| `src/pages/auth/LoginPage.tsx` | `VITE_KAKAO_AUTHORIZE_URL`이 있으면 그 주소(대역 `/oauth/authorize`)로 이동, 없으면 기존대로 카카오 SDK(운영) |
| `src/vite-env.d.ts` | 위 환경변수 선언 정리 |
| `src/pages/create/GiftStepPage.tsx` | m-03: 올린 사진을 못 불러오면 깨진 그림 대신 "선물 사진을 불러오지 못했어요" 안내(`GiftPhoto` 사용) |

- 안내서의 기본 틀(JWT 갱신 · `/auth/login`)은 이 서비스에 맞지 않아 그대로 쓰지 않음: 카카오 로그인 한 가지, 갱신 토큰 없음(401이면 저장소를 비우고 로그인으로 보냄)  
- API 타입 점검: 이번 흐름에서 호출한 요청 · 응답 모두 기존 타입과 어긋남 없음(tsc 0 오류). 응답 가로채기 같은 Mock 전용 코드는 없었음  
- 전환 방법: 프록시를 켠 뒤 `npm run dev:live`. 루트 `.env`의 `MOCK_MODE`는 이번 작업에서 건드리지 않음(`npm run dev`는 그대로 Mock).  
  `npm run dev`도 실제 서버를 쓰게 하려면 루트 `.env`의 `MOCK_MODE=false`로 바꿔야 함(담당자 판단)  

## 2. M-01 판정 (프로토타입 직접 확인)

- 프로토타입 `prototype-final/index.html`을 브라우저로 열어 추천 금액 칩(1만 원)을 누르자 주 버튼 글자가 "10,000원 보태기"로 바뀜.  
  소스(`updateAmt`: `v && !m ? won(v) + ' 보태기' : '다음'`)도 같음  
- 결론: 개발 화면(금액 고르면 "20,000원 보태기", 비우면 "다음")이 프로토타입과 같음. 사전 점검의 M-01은 프로토타입의 "금액 고른 뒤" 상태를  
  보지 않은 판정으로 보이며 코드는 고치지 않음. 가디언 확인 필요  
- 한계: 프로토타입의 s16 화면이 화면에 떠 있는 상태로 눈으로 본 것은 아니고, 칩 누르기 동작과 버튼 글자를 직접 확인함  

## 3. 흐름별 결과

| 흐름 | 결과 | 확인한 요청 · 응답 |
|------|:----:|------------------|
| F1 로그인(대역) → 만들기 7단계 → 열기 → 공유(링크 복사) | 통과 | 대역 인가 302 → `POST members/auth/kakao` 200 → `POST fundings` 200 → 단계별 `PATCH gift · target · rules · deadline` 200 → `POST share/photos` 201(실제 사진 올리기) → `POST fundings/{id}/open` 200 → `GET share/invite-messages` 200 → 링크 복사 후 `POST share/events` 202 |
| F2 친구 초대 링크 → 금액 → 보냈어요 | 통과 | `GET invitations/{token}` 200(사진 670 × 500 표시) → `POST amount-check` 200 → `GET receiver` 200 → 송금 앱 링크로 이동 → 돌아오면 "보내셨나요?" → `POST reports` 201 |
| F3 주인공 알림 확인 | 통과 | `GET fundings/{id}` 200: 합계 20,000원, "지수 님이 '보냈어요'를 눌렀어요" 알림 · 보낸 친구 목록 표시 |
| F4 정정 · 입금 더하기 | 통과 | `POST reports/{id}/corrections` 200(금액 고치기 5,000 → 7,000, "확인 안 됨" 처리) · `POST manual-deposits` 201. 합계 167,000원이 손계산(160,000 + 2,000 - 7,000 + 12,000)과 같음 |
| F5 마무리(다 받았어요) | 통과 | 확인 창 → `POST receipt-confirmation` 200, 계좌 정보 지움 안내 화면 |
| F6 감사 카드 | 통과 | `GET share/closing-card-phrases` 200 → `PUT share/fundings/{id}/closing-card` 200 → 링크 복사 + `POST share/events` 202. 친구 쪽 `GET share/invitations/{token}/closing-card` 200으로 카드 문구 표시 |
| F7 탈퇴 확인 창 | 통과(창까지) | "탈퇴할까요?" 창 · "아니요"로 닫힘. 실제 탈퇴(`DELETE members/me`)는 누르지 않음 |

- 친구 화면(초대 보기 · 보탤 금액 · 보내기 전 · 보냈어요 · 고마워요 · 상태 안내) 본문에서 선물 가격 · 목표 금액 · 남은 금액 · 모인 % 없음 확인  
  (글자 검사 + 스크린샷). 친구용 응답에도 해당 필드 없음  
- 콘솔 오류: 이번 확인 중 우리 화면 오류 0. 외부 요청 오류 2건만 있음  
  - 시드의 송금 앱 링크(`example.com/pay/...`)로 나간 페이지의 404(시드 데이터 값이라 정상)  
  - 처음 열 때 이전 Mock 시절 브라우저 저장값(주인공 펀딩 번호)이 남아 있어 토큰 없이 `GET fundings/{id}`가 401 1건(아래 5번)  
- 모든 응답 상태는 위 표에 적은 2xx(302는 대역 인가)이며 4xx · 5xx는 위 401 1건뿐  

## 4. 서버 쪽에서 찾은 것 (고치지 않음, 데브-백 확인)

| # | 내용 | 재현 | 영향 |
|---|------|------|------|
| S-1 | `PUT /api/v1/share/fundings/{id}/closing-card` 응답이 약 2초 걸림 | 103 계정으로 로그인 후 카드 화면에서 "단톡방에 보내기", 또는 같은 PUT을 직접 호출(2,047ms 측정) | 버튼이 2초 동안 돌아감. 다른 API는 체감 지연 없음 |
| S-2 | 로그인 응답 닉네임과 친구용 요약 닉네임이 다름 | 대역으로 계정 101 로그인 → 응답 닉네임 "로컬회원", 친구 화면 "민지" | 대역이 모든 계정에 같은 닉네임을 돌려주기 때문으로 보임(진짜 카카오면 같을 것). 감사 카드 서명 · 초대 미리보기가 "로컬회원"으로 나옴 |
| S-3 | 받음 확인이 끝난 계정(105)은 로그인 응답 `fundingId`가 비어 `/start`로 감 | 105로 로그인 | 설계 의도로 보이나, 화면에 끝난 펀딩의 탈퇴 · 카드 진입이 없음(확인 필요) |

## 5. 화면 쪽 남은 점

- 브라우저에 `wishmoa.owner`(펀딩 번호)만 남고 토큰이 없으면 로그인 화면에서 `GET fundings/{id}` 401이 한 번 나감(Mock 시절 저장값).  
  정상 경로(로그인 → 로그아웃)에서는 `tokenStore.clear`가 둘 다 지워 발생하지 않음. 고치지 않음  
- 카카오 JS 키가 비어 있어 카카오톡 공유 창은 확인 못 함. Playwright Chromium에는 `navigator.share`가 있어 기본 공유창이 뜨므로,  
  링크 복사 경로는 `navigator.share`를 비우고 확인함(F6 복사 · 알림 전송 통과)  

## 6. 빌드 · 검사

| 항목 | 결과 |
|------|------|
| `tsc -b` | 오류 0 |
| `oxlint` | 경고 · 오류 0 |
| `vite build` | 통과 |
| 첫 JS(index) | 346.41 kB, gzip 109.28 kB (이전 기록 107.9 kB) |
| 초대 경로(친구 첫 화면) | index 109.28 + api 22.57 + InvitationPage 1.99 + 공통 조각(Logo · BottomBar · AppBar · errors · format · runtime 등) 약 8 = gzip 약 142 kB(조각 크기를 더한 추정값, 네트워크로 합산한 값 아님) |

## 7. 확인하지 못한 것

- 실제 카카오 로그인 · 카카오톡 공유(키 없음), 실제 휴대폰 · 카카오톡 안 브라우저  
- 실제 탈퇴(삭제) 실행, 정정 기간 지난 뒤 동작, 토큰 만료(401) 후 로그인 복귀, 사진 실패(m-03) 대체 문구를 실제로 띄워 본 것  
  (코드는 `GiftPhoto` 재사용, tsc · lint 통과까지만)  
- 프록시 횟수 제한을 켠 상태의 화면(429) 안내  
- 시험 뒤 데이터 상태가 바뀜(101 펀딩 열림, 103 받음 확인 · 정정, 105 그대로). 처음 상태는 `python test-data/load.py`로 되돌림  
- 끝난 뒤 `run-local.py stop`(5/5 종료)과 개발 서버(3000) 종료함  

## 8. 커버리지 1회차 수정 (2026-12-12, 데브-프론트)

근거: `docs/develop/test/prototype-coverage-1.md`. 확인은 실제 서버 연동(`dev:live`, 375×812)에서 리포트 재현 방법으로 다시 눌러 봄.  
스크린샷: `.temp/coverage-fix1/`  

| 이슈 | 조치 | 확인 결과 |
|------|------|----------|
| M-01 | '직접 열어 보기'를 새 탭 링크(`target=_blank`, `rel=noopener noreferrer`)로 바꿈. 입력한 링크 · 열어 봄 · 확인 체크를 이 탭의 세션 저장소(`wishmoa.receiver-draft`)에 임시 보관, 저장 성공 · 로그아웃 때 지움. 받을 곳 실제 값은 기기(localStorage)에 남지 않음 | 새 탭이 열려도 원래 화면의 링크 유지, 확인 체크 켜짐, 새로 고침 뒤에도 복원. 저장 뒤 보관값 null |
| M-02 | 저장된 값이 있어도 '유형을 바꿨거나 칸에 입력이 있으면' 손댄 것으로 판정. 처음 유형은 저장된 유형으로 시작 | 101에서 계좌번호로 바꿔 빈 칸으로 다음 → 이동 없이 3칸 '이 칸을 채워 주세요.' |
| M-03 | 받을 곳 불러오기가 `PARTICIPANT_LIMIT`이면 상태 안내 화면(`/invite/status?kind=limit`, '참여 인원이 다 찼어요')으로 보냄 | 109에서 금액 → 다음 → 다 참 안내 화면 |
| M-05 | 고마움 카드 보내기 실패 시 링크 복사로 대신하고 '링크를 복사했어요. 단톡방에 붙여 넣어 주세요.' 안내(초대 화면과 같은 방식, 공유 기록은 LINK_COPY). M-04는 키가 들어오면 동작(코드 수정 없음), 초대 화면 실패 문구 '보내지 못했어요. 링크 복사를 눌러 보세요.' 유지 | 103에서 공유 창이 거절되는 상태로 눌러 클립보드에 초대 주소 복사됨(공유 거절은 `navigator.share` 거절로 재현) |
| m-01 | 금액 칸이 '0'을 빈 칸으로 바꾸기 전에 숫자를 쳤는지 알아 즉시 오류를 보임(목표 금액 · 보탤 금액). `Field`의 `onChange` 두 번째 값으로 원래 입력을 받음 | 목표 '0' → '목표 금액은 5만 원 이상…', 보탤 금액 '0' → '0원보다 큰 금액을 써 주세요.' |
| m-02 | 단톡방 미리보기 카드를 제목 바로 아래로 올려 첫 화면에서 보이게 함(문구 목록은 그 아래). 카드에 로고 · 선물 이름 줄(`{선물}, 함께 채워 주세요`) 추가, 카카오 공유 본문도 같은 순서 | 102에서 카드가 단추에 가려지지 않고 로고 · 선물 이름 줄 표시 |
| m-03 | 고른 인사 문구 번호를 펀딩별로 이 기기에 보관(`wishmoa.card-phrase.{펀딩}`)해 다시 열면 복원. 저장 응답에 고른 번호가 없고 주인공용 조회 API도 없어 서버 설계는 바꾸지 않음 | 103에서 3번째 선택 뒤 다시 열면 3번째 선택됨 |

- 손대지 않음: m-04(받음 확인 뒤 입구, 설계 공백), m-05(허용 차이). 친구 화면 가격 · 목표 · 남은 금액 · % 표시 없음 유지  
- m-03 한계: 다른 기기 · 저장소를 지운 뒤에는 첫 번째로 돌아감(서버에 조회가 생기면 교체)  
- 참고: M-03은 프로토타입이 안내 토스트 + 17화면 유지, 이번 수정은 담당자 지시대로 기존 '참여 인원 다 참' 안내 화면으로 이동  
- 자동 테스트: `frontend/`에는 단위 테스트 도구가 없어 추가하지 못함. 위 확인은 화면 직접 조작  
- 빌드: `tsc -b` · `oxlint` 통과, `vite build` 통과. 첫 JS(index) 346.50 kB, gzip 109.32 kB(이전 109.28). 초대 경로 합계는 6장 추정과 같고  
  InvitationPage · BeforeSendPage · AmountPage 변화 폭은 gzip 0.1 kB 안쪽이라 약 142 kB 유지(조각 크기 합산 추정)  
- 시험 뒤 정리: 시드(101 받을 곳 변경 등)는 `python test-data/load.py`로 되돌림, run-local stop, 3000 포트 프로세스 종료  

## 9. 커버리지 2회차 수정 (2026-12-12)

- M-03: 참여 인원 다 참 응답(`PARTICIPANT_LIMIT`)이면 17화면(보내기 전 확인)에 머물며 프로토타입 문구 '참여 인원이 다 찼어요. 마음만으로도 고마워요.' 토스트를 띄움(보내기 단추를 눌러도 같은 토스트, 받을 곳은 서버가 주지 않아 표시 없음). `/invite/status?kind=limit` 이동은 이 경로에서 제거(보냈어요 알리기 화면의 같은 코드 처리는 그대로). 시드 109로 확인, 스크린샷 `.temp/coverage-fix2/m03-stay17.png`  

## 10. E2E 1회차 수정 (2026-12-12, 데브-프론트)

리포트 `docs/develop/test/e2etest-1.md`의 화면 쪽 결함 D1 · D3 · D4 · D5를 고침. D2(되돌리기)는 데브-백 결과를 받은 뒤 따로 다룸(이번에 건드리지 않음).  

| 결함 | 조치 | 파일 |
|------|------|------|
| D1 송금 앱에서 돌아오면 멈춤 | 프로토타입(17화면에서 송금 앱으로 보내기를 누르면 18화면 "보내셨나요?"로 이어짐)과 같게, 송금 앱으로 나갈 때 `leftForRemit` 표시를 남기고 돌아오면(뒤로 가기 복원 · 새로 열림 모두) 한 번만 `/invite/report`로 이동. 17화면에서 "아직 안 보냈어요"로 다시 와도 표시가 없어 되돌아가지 않음 | `pages/invite/BeforeSendPage.tsx`, `store/inviteSession.ts`, `pages/invite/InvitationPage.tsx` |
| D3 글자색 대비 | 보조 글자 토큰을 어둡게, 큰 숫자 전용 토큰 추가, 화면 등장 효과에서 투명도 변화 제거(아래 표) | `styles/tokens.css`, `styles/components.css`, `pages/create/StartPage.tsx` |
| D4 허용되지 않은 ARIA | `.gap-4` 요소는 불러오는 중 뼈대(역할 없는 상자에 `aria-label` · `aria-busy`)였음. `role="status"` 추가 | `components/common/LoadState.tsx` |
| D5 사진 버튼 이름 | 사진이 없을 때는 보이는 글자("선물 사진 올리기")가 이름이 되도록 `aria-label` 제거. 사진이 있을 때는 보이는 글자로 시작하는 이름("다시 누르면 지워요. 올린 선물 사진 지우기") | `pages/create/GiftStepPage.tsx` |

바꾼 색과 대비(흰 면 · 바탕 #fff7f5 · 옅은 면 #fdece9 기준, 기준 4.5, 큰 글자 3)  

| 토큰 | 이전 | 이후 | 대비(이전 → 이후, 바탕 #fff7f5) |
|------|------|------|-------------------------------|
| ink2 보조 글자 | #6b655f | #625c56 | 5.44 → 6.07 |
| ink3 안내 글자 | #7a746e | #6f6963 | 4.37 → 5.13 (옅은 면 4.03 → 4.73) |
| numeral 큰 숫자(01 · 02 · 03, 22px 굵게) | peach #f8c4bc | #cf5f54 | 1.54 → 3.87(흰 면, 큰 글자 기준 3) |

- 브랜드 색(로지 코랄 #F4978E, 딥로즈 #9E4A43, 차콜 #34312E)은 그대로. 스크린샷으로 확인한 결과 시작 · 초대 화면의 따뜻한 톤 유지(`.temp/fix-e2e1/start.png`, `invite-amount.png` 등)  
- 화면 등장 효과(`wm-enter`)는 위로 6px 올라오는 움직임만 남기고 투명도 변화를 뺌. 1회차에서 일부 화면의 대비 지적(예: #7d7772, #938d88)은 글자가 옅어지는 전환 도중에 점검된 값이 섞인 것이었음  
- 사실 확인 못 한 것: 실제 휴대폰 · 화면 낭독기 · 카카오톡 안 브라우저의 뒤로 가기 복원(bfcache) 동작은 Playwright(Chromium)로만 확인  

재시험(`python test-data/load.py` → `run-local.py start --kakao stub`(요청 제한 끔) → `npm run dev:live` → `cd e2e && npx playwright test`)  

- 전체 36개 중 34 통과 · 1 건너뜀(TC-30 · 31 · 36 중 시험 코드가 건너뛰는 것) · 1 실패(TC-23, D2 백엔드 몫)  
- TC-19(TC-17 · 18 · 19 한 흐름): 통과. TC-33: 통과(axe 점검 26화면, 위반 0건). 앞뒤 흐름 TC-13 ~ 18 · 20 · 21 · 37 통과  
- 빌드: `tsc -b` · `oxlint` 통과, `vite build` 통과(첫 JS 346.52 kB, gzip 109.33 kB)  
- 시험 뒤 정리: 시드 `load.py`로 되돌림, run-local stop, 3000 포트 프로세스만 종료. 스크린샷 `.temp/fix-e2e1/`  

## 11. D2 되돌리기 연결 (2026-12-12, 데브-프론트)
- 원인: '되돌리기' 버튼이 금액 고치기(AMOUNT_FIX)로 대신 불러 항상 422. 실패해도 안내가 없었음  
- 조치(frontend/src/types/funding.ts, frontend/src/pages/funding/MyFundingPage.tsx)  
  - 정정 종류에 RESTORE 추가, 되돌리기는 `{ type: 'RESTORE' }`(금액 없음)로 호출  
  - 목록 안 버튼('확인 안 됨', '되돌리기')은 실패 시 토스트로 알리고, 성공 · 실패 모두 서버 값으로 화면을 다시 맞춤  
- 화면 확인(시드 103, 로컬 서버): 합계 160,000원(빠진 신고 2건) → 확인 안 됨 155,000원 → 되돌리기 160,000원(2건).  
  스크린샷 .temp/fix-e2e1/d2-1-before.png, d2-2-unconfirmed.png, d2-3-restored.png  
- E2E 전체: 33 통과 · 2 실패 · 1 건너뜀. TC-23은 되돌리기 · 고치기 단언까지 통과, 마지막 단계(108의 지난 펀딩 정정 기간 밖,  
  기대 409)가 404로 실패. TC-20(동시 50건, 기대 50 · 실제 20)도 실패. 둘 다 화면 밖 원인으로 보여 확인 필요(서버 · 시드 · 제한)  
- tsc · oxlint · build 통과  
- 참고: 프로토타입에는 '되돌리기' 문구가 없어 기존 화면 문구를 유지함

## 12. 제품 검증 1회차 개선 (2026-12-12, 데브-프론트)
담당자 결정이 필요 없는 화면 문제를 고침. 근거: verify-sp-2.md(도그냥), verify-po-2.md(피오)  

| 항목 | 조치 | 확인 |
|------|------|------|
| A1 체크 칸 굵은 검은 테두리 | `base.css`: `label:focus-within` 제거 → `label:has(input:focus-visible)`. 키보드 이동 때만 딥로즈 #9E4A43 2px, 모서리 12px | 375px 터치 누름: 테두리 없음, 키보드 Tab: 딥로즈 2px 실선. a1-check-tap.png, a1-check-keyboard.png |
| U2 카카오 키 없을 때 단추 이름 | `utils/share.ts`에 `isKakaoConfigured()`(런타임 KAKAO_JS_KEY + SDK 주소 유무), `kakaoShareLabel()`. 키 없음: "링크 받아 카카오톡으로 보내기"(손가락 기기에서 기본 공유 창이 있으면 "공유하기"), 키 있음: 원래 이름. 복사 안내 문구에 "카카오톡에 붙여 넣어" 추가 | 키 없는 로컬에서 이름 변경 확인(u2-invite.png). 키 있는 이름은 코드 분기로만 확인(키 없음) |
| 고마움 카드 멈춤 | 카카오 SDK 준비를 5초만 기다림(시간 초과 · 오류 · 공유 창 열기 실패 → 링크 복사). 휴대폰 기본 공유 창은 손가락 기기에서만 사용(PC 브라우저는 창이 열리지 않아 멈췄음). 단추 이름도 같은 방식 | 로컬에서 누른 뒤 138ms 만에 "링크를 복사했어요" 안내(card-fallback.png) |
| A2 눌린 색 고착 | `components.css`: 5개 단추의 hover 색을 `@media (hover: hover)` 안으로 | 터치 기기로 hover 뒤 배경 #F4978E 유지 |
| m-04 마감 기본값 | 생일을 고르면 전날 23:59로 맞춰지는 코드는 이미 있었음(생일 12-22 → 12-21 23:59 확인). 빠진 경로: 생일만 저장돼 있고 마감이 없을 때 → 전날 23:59로 채움. 마감은 서버가 정하지 않음(서버 기본값 없음). 3:56 PM은 검증 시 직접 넣은 값으로 보이며 재현 못 함 | m04-deadline.png |
| m-05 펀딩 열기 비활성 이유 | 체크 전에는 단추 위에 "위 확인 칸에 체크하면 열 수 있어요." 한 줄(빈 내용이 있을 때는 기존 오류 문구만) | 코드 · 타입만 확인(시험 계정에 완성된 작성 중 펀딩이 없어 화면 확인 못 함) |
| A6 로그인 실패 화면 | 마감 · 찾을 수 없음과 같은 형식(모래시계 아이콘 64px, 왼쪽 정렬, 아래 "처음으로") | a6-login-fail.png |
| A5 선물 사진 없음 | 사진 아래에 아이콘 + "선물 사진이 없어요"를 늘 깔아 둠. 사진이 없거나 불러오는 중이거나 실패하면 그대로 보임 | 사진 요청 차단 시 아이콘 표시(a5-photo-missing.png). 시험 자료 사진은 분홍 단색 이미지라 정상 표시 때 분홍 면만 보임(자료 문제) |

- 손대지 않음: U1 · M-04(받음 확인 뒤 입구), M-01 설문 링크, M-02 문의 · 처리방침 주소, M-03 토스 링크, 나머지 Minor  
- E2E(요청 제한 끔, 전체): 36개 중 35 통과 · 1 건너뜀 · 실패 0. axe 위반 0(TC-33 심각 · 보통 단언 모두 통과)  
- E2E 시험 코드 선택자(`카카오톡으로 보내기`, `단톡방에 보내기`)가 부분 일치로 계속 통과하도록 이름 안에 원래 문구를 유지함. 시험 코드는 수정 안 함  
- tsc · oxlint · build 통과(첫 JS 346.56 kB, gzip 109.36 kB). 스크린샷 `.temp/fix-verify1/`  
- 사실 확인 못 한 것: 카카오 키가 있는 실제 공유, 실제 휴대폰 기본 공유 창, m-05 화면  

## 13. 제품 검증 결정 ① ~ ④ 반영 (D-09 ~ D-12, 2026-12-12, 데브-프론트)
근거: `docs/develop/verify-fix-spec_20261212.md`(명세), `dev-plan.md` D-09 ~ D-12, `backend-result-funding.md` 10 · 11장.  
서버 · `docs/design/` · 프로토타입(`uiux/prototype-final`)은 고치지 않음  

### 13.1 바꾼 파일

| 결정 | 파일 | 내용 |
|------|------|------|
| 공통 | `frontend/src/utils/link.ts`(새) | `usableLink()`(빈 값 · https 아님 · 예약 도메인 → 없음), `checkTransferLink()`(송금 링크 미리 검사) |
| 공통 | `config/links.ts` · `vite-env.d.ts` | `terms`(`VITE_TERMS_URL`) · `ownerSurvey`(`VITE_OWNER_SURVEY_URL`) 추가, `usableLink` 내보냄 |
| ① D-09 | `components/owner/OwnerMenu.tsx`(새) · `WithdrawSheet.tsx`(새) | 메뉴 단추(44 × 44, `aria-label="메뉴"`) + 창: 내 펀딩 기록 · 문의 · 약관 · 처리방침(주소 있을 때만) · 탈퇴. 로그인 안 됐으면 그리지 않음 |
| ① | `pages/funding/HistoryPage.tsx`(새) · `router/index.tsx` | `/funding/history`(AuthGuard 안). 불러오는 중 · 실패 · 0건 · 목록, 카드 상태 글자 · 날짜 줄은 명세 2.3 표대로, 금액 없음 |
| ① | `services/api/fundingService.ts` · `types/funding.ts` | `listMyFundings()`(GET /api/v1/fundings), `MyFundingItem` · `MyFundingListResponse` |
| ① | `components/common/AppBar.tsx` | 선택 속성 `right` 추가(친구 화면은 그대로) |
| ① | `StartPage` · `MyFundingPage` · `ClosedPage` · `ThanksCardPage` · `InvitePage` | 머리 오른쪽 메뉴. 내 펀딩 화면의 탈퇴 창은 공통 부품으로 바꿈(아래 "탈퇴하기" 글자 유지) |
| ① | `pages/create/StartPage.tsx` | `go()`: 저장된 펀딩이 작성 중(DRAFT)일 때만 이어 씀. 그 밖은 `createFunding`으로 서버 판단을 따름 |
| ② D-10 | `pages/funding/ClosedPage.tsx` | 안내 한 줄 + "짧은 설문 하기"(선 단추 44px, 새 창). 주소 없으면 둘 다 숨김 |
| ② · ③ | `pages/invite/StatusPage.tsx` | 친구 설문 링크는 `usableLink(surveyUrl)` 있을 때만 |
| ③ D-11 | `components/common/SiteLinks.tsx` | 주소 있는 줄만, 둘 다 없으면 `null`. "주소 미정" 글자 삭제, 링크는 새 창 |
| ③ | `pages/auth/LoginPage.tsx` | 단추 아래 "시작하면 이용약관과 개인정보 처리방침에 동의하게 돼요."(12px, 주소 없으면 글자만) |
| ③ | `pages/funding/MyFundingPage.tsx` | 멈춤 문구: 문의 주소 있으면 "메뉴의 '문의하기'", 없으면 "운영자가 확인하는 중이에요."만 |
| ④ D-12 | `pages/create/ReceiverStepPage.tsx` | 계좌번호 먼저 · 처음 고른 값(저장값 있으면 그것), 문구 5.2 표대로, 미리 검사(호스트 · 사용자 정보 · 포트), toss.me 전용 문구, "계좌번호로 바꾸기", 허용 밖 주소면 "직접 열어 보기" 막힘, 서버 422 코드를 칸 아래로 |
| ④ | `config/policy.ts` · `utils/errors.ts` | `ALLOWED_TRANSFER_LINK_HOSTS = ['qr.kakaopay.com']`, `UNSUPPORTED_LINK_HOST` 문구 추가, `INVALID_LINK` 문구 바꿈, `TOSS_LINK_MESSAGE` |
| ④ | `ReviewStepPage.tsx` · `invite/BeforeSendPage.tsx` | "카카오페이 송금 링크 (확인함)", 친구 단추는 링크가 qr.kakaopay.com이면 "카카오페이로 보내기"(그 전 저장 링크는 "송금 앱으로 보내기" 유지). 금액 추가 없음 |
| 시험 | `frontend/tests/link.test.ts`(새) · `package.json` | 단위 시험 8개(`npm test` = `node --test`) |
| 시험 | `e2e/tests/scenarios.spec.ts` | 옛 링크를 `https://qr.kakaopay.com/wishmoa-e2e-107`로, 외부 대역에 qr.kakaopay.com 추가, TC-06(순서 · toss.me · 그 밖 호스트 · 바꾸기 · 서버 422 3건), TC-17(단추 이름), TC-25(재로그인 → 메뉴 → 기록 → 마무리, 설문 숨김), TC-32(안내줄 숨김 · 동의 줄) |
| 시험 | `test/design-contract/funding/받을곳저장.spec.ts` · `integration/03-받을곳연결펀딩열기.spec.ts` | 링크 예시를 qr.kakaopay.com으로. 내부 시퀀스 새 분기(UNSUPPORTED_LINK_HOST)에 `it` 1개 추가, 외부 03은 한 분기로 묶여 있어 기존 `it`의 기대 코드에 더함(it 256 → 257) |

### 13.2 검사 결과

| 검사 | 명령 | 결과 |
|------|------|------|
| 타입 | `frontend: npx tsc -b` | exit 0 |
| 린트 | `frontend: npx oxlint` | 파일 79개 · 규칙 116개, 진단 0 |
| 빌드 | `frontend: npm run build` | 통과. 첫 JS 346.99 kB, gzip 109.49 kB(이전 109.36 kB) |
| 단위 | `frontend: npm test` | tests 8, pass 8, fail 0 |
| 행위 계약 | `test/design-contract: npx tsc --noEmit` | exit 0, `it` 257개(실행하지 않는 참고 자료라 타입 검사만) |
| E2E 전체 | `E2E_ITER=fix2 npx playwright test`(실제 서버, `GATEWAY_RATE_LIMIT_ENABLED=false`, 카카오 대역) | 36개 중 35 passed · 1 skipped(TC-30 · 31 · 36 별도 환경) · 실패 0, 2.3분 |
| E2E 재실행 | TC-32만(동의 줄 정규식을 링크 있을 때도 맞게 고친 뒤) | 1 passed |
| 접근성 | TC-33 axe | 29화면(새 화면 `owner-menu` · `funding-history` · `login` 포함) 위반 0, 375px 가로 넘침 0 |

### 13.3 실제 서버 확인 (375 × 812, `npm run dev:live`, 프록시 8080)
스크린샷 `.temp/fix-verify2/`. 외부 주소(qr.kakaopay.com · toss.me)는 브라우저에서 대신 응답해 실제로 나가지 않음  

| 결정 | 확인 방법 | 결과 | 스크린샷 |
|------|-----------|------|----------|
| ④ | 회원 107 새 초안 → 받을 곳 | 선택지 순서 계좌번호 → 카카오페이 송금 링크, 계좌번호가 처음 고른 값 | receiver-default.png |
| ④ | toss.me 입력 → 다음 | "토스아이디 링크는 2024년 8월에…" 표시, "직접 열어 보기" 막힘, 저장 요청 0건, 화면 그대로 | receiver-toss.png |
| ④ | example.com 입력 → "계좌번호로 바꾸기" | 일반 문구 표시 → 계좌번호로 바뀌고 오류 지워짐 | receiver-other-host.png, receiver-switched-account.png |
| ④ | qr.kakaopay.com 입력 → 직접 열어 보기 → 체크 → 다음 | 새 탭 주소 그대로, PUT 200 `{"type":"TRANSFER_LINK","maskedValue":"연결됨"}`, `/new/rules`. 마지막 확인 "카카오페이 송금 링크 (확인함)" | receiver-kakaopay-ready.png, review-receiver-label.png |
| ④ | 서버 422 `UNSUPPORTED_LINK_HOST` 문구 | 화면 검사를 통과하는 값이라 서버 응답만 가로채 바꿈(모의). 칸 아래 문구 + "계좌번호로 바꾸기" 표시. 실제 서버 422는 E2E TC-06 API 3건으로 확인 | receiver-server-422-mock.png |
| ① | 회원 108 로그인 → 메뉴 | 창 "메뉴": 내 펀딩 기록 · 탈퇴하기(주소 없어 문의 · 약관 · 처리방침 숨김) | menu-108.png, menu-myfunding-108.png |
| ① | 내 펀딩 기록 | GET /api/v1/fundings 200, 4건, 키 6개(금액 없음). 카드 4장 "로봇 청소기 · 마감됐어요 · 11월 22일 끝남" 등, 화면에 원 · % 없음 | history-108.png |
| ① | 카드 누름 → 시작 화면 "선물 올리러 가기" | `/funding` 이동. 그 뒤 시작 화면에서 끝난 펀딩을 초안으로 보지 않고 POST → 409 YEARLY_LIMIT 안내 | history-108-open.png, start-after-history.png |
| ① | 회원 105(받음 확인 마침) 메뉴 → 기록 → "받기 마무리함" | 마무리 화면 이동, 메뉴 있음. 고마움 카드 화면 메뉴 있음. 메뉴 → 탈퇴하기 → 확인 창 문구 같음(누르지 않고 닫음) | closed-105-no-survey.png, card-105-menu.png, menu-withdraw-dialog.png |
| ② | 마무리 화면(105) | 주소 없음: "짧은 설문 하기" 0개, 안내 줄 0개 | closed-105-no-survey.png |
| ② · ③ | 친구 105 초대 링크(끝남 카드) | 응답 `surveyUrl: ""`, "친구용 짧은 설문" 링크 0, "주소 미정" 0, 문의 줄 0, 원 · % 없음 | friend-status-105-no-survey.png |
| ③ | 로그인 화면 | 동의 한 줄 보임, 링크 0(글자만) | login-consent.png |
| ② · ③ | 주소 값을 넣은 별도 실행(시험용 주소, 열지 않음. 문의는 예약 도메인 forms.example.com) | 동의 줄 링크 2(새 창 · noopener), 메뉴에 약관 · 처리방침만(예약 도메인 문의는 숨김), 친구 안내줄 문의 0 · 처리방침 1, 마무리 화면 설문 단추 1(새 창) | env-login-consent-links.png, env-menu-links.png, env-closed-survey-shown.png |

- 콘솔 오류: 확인 중 "Failed to load resource" 2건(409 YEARLY_LIMIT, 모의 422) 밖에 없음  
- 끝난 뒤: 화면 서버(3000)는 해당 프로세스만 종료, `python tools/run-local.py stop` 5/5 중지,  
  `python test-data/load.py`(옵션 없이) 재적재. 행 수 member 13 · funding 18 · report 115 · receiver 11 · closing_card 3 등 시작 전과 같음

### 13.4 확인 못 한 것 · 남은 점
- 진짜 카카오페이 송금 링크가 열리는지, 실제 휴대폰 · 카카오톡 안 브라우저에서 메뉴 · 새 창 동작  
- Mock 모드(`npm run dev`, Prism)에서 내 펀딩 기록: 실제 서버로만 확인함  
- 로그인 동의 줄 링크는 12px 글자라 누르는 자리가 44px보다 작음(명세 크기 그대로). 주소 있는 상태의 axe는 돌리지 않음  
- 코드상 링크 칸 안내는 입력 중에도 바로 바뀜(예: `https://qr.kakaopay.co`까지 치면 일반 문구, 화면으로는 확인 안 함).  
  붙여 넣기 위주라 그대로 둠  
- 행위 계약 `listMyFundings`는 추가하지 않음(명세 S-1: 데브-백 · 가디언 몫). 행위 계약은 실행하지 않고 타입 검사만 함  
- 운영 빌드 주소 비었을 때 배포 중단 검사(S-3), 운영 Gateway GET 등록(S-2)은 파이프 몫  

## 14. 개선 2회차 화면 수정 (2026-12-12, 데브-프론트)
근거: `docs/develop/test/verify-sp-3.md`(도그냥), `verify-po-3.md`(피오), `e2etest-3.md`(가디언).  
하지 않음(지시): 탈퇴 창 단추 위계, 공유 단추 이름, 금액 표시(D-04 · FR-27)  

### 14.1 바꾼 것

| # | 근거 | 파일 | 내용 |
|:-:|------|------|------|
| 1 | U-N1 · N-03 | `pages/create/StartPage.tsx` | 409 YEARLY_LIMIT이면 "생일 펀딩은 1년에 1번 열 수 있어요. 지난 펀딩은 '내 펀딩 기록'에서 볼 수 있어요." + 글자 단추 "내 펀딩 기록 보기"(44px) → `/funding/history` |
| 2 | QA M-2, 데브-백 변경 | `utils/link.ts` | 브라우저 URL 해석 대신 서버(urlparse)와 같은 방식으로 나눔. 역슬래시 · 전각 점 · 아스키 아닌 호스트 → UNSUPPORTED, 빈 포트(`host:`) → UNSUPPORTED, 전각 ＠ · ： · ／ 처럼 정규화하면 구분 글자가 되는 주소 → INVALID, 숫자 아닌 포트 · 범위 밖 → INVALID |
| 3 | QA M-3 · 도그냥 | `utils/link.ts` · `utils/errors.ts` · `ReceiverStepPage.tsx` | 결과 `SPACE` 추가(띄어쓰기 · 줄바꿈을 형식보다 먼저, 입력 즉시 안내). 문구: 띄어쓰기 "링크 중간에 띄어쓰기가 들어갔어요. 카카오페이에서 링크만 다시 복사해 붙여 넣어 주세요.", 그 밖 형식 "링크 모양이 맞지 않아요. 카카오페이 앱의 '송금 링크'를 그대로 붙여 넣어 주세요."(INVALID_LINK) |
| 4 | 도그냥 4.2 | `utils/errors.ts` | toss.me: "토스 송금 링크(toss.me)는 지금 쓸 수 없어요. 토스 계좌번호를 적으면 친구들이 토스로도 보낼 수 있어요." |
| 5 | U-N4 · A-N3 | `ReceiverStepPage.tsx` | 링크 칸 오류가 있으면 도움말 숨김. 저장된 링크 안내 "카카오페이 송금 링크가 저장돼 있어요. 바꿀 때만 새 링크를 붙여 넣어 주세요."(계좌 저장 안내는 그대로) |
| 6 | 피오 N-02 | `pages/create/DeadlineStepPage.tsx` | 오류가 뜬 칸만 바뀐 값으로 다시 검사해 맞으면 문구 지움(생일 바꿔 마감 자동 맞춤 · 마감 직접 고침 둘 다). 서버 오류 문구도 값이 바뀌면 지움 |
| 7 | U-N3 · A-N1 | `pages/funding/HistoryPage.tsx` | 날짜에 연도 늘 표시("2026년 11월 22일 끝남"). 상태 표시: 모으는 중 = 코랄 채움 + 차콜 굵게, 잠시 멈춤 = 옅은 면 + 딥로즈, 다 모였어요 · 마감됐어요 = 연한 회색 면 + 보조 글자, 받기 마무리함 = 연한 회색 면 + 안내 글자(가장 조용함). 상태 글자는 명세 2.3 그대로 |
| 8 | I-01 · 도그냥 | `ReviewStepPage.tsx` · `invite/BeforeSendPage.tsx` | "맨 아래 확인 칸에 체크하면 열 수 있어요.", 보내기 전 확인 상자 "확인해 주세요" · "물어봐 주세요" |
| 시험 | - | `frontend/tests/link.test.ts` | 10개. 그중 1개는 서버 `receiver_rules.validate_receiver`를 직접 불러 얻은 판정 31건과 화면 판정 대조(차이 0) |
| 시험 | - | `e2e/tests/scenarios.spec.ts` | TC-06(새 문구, 띄어쓰기, 역슬래시 · 전각 점 · 빈 포트 화면 막힘, 전각 ＠ 형식 안내, 오류 때 도움말 숨김, 서버 422 6건), TC-09(마감 바로잡으면 문구 사라짐), TC-10(YEARLY_LIMIT → "내 펀딩 기록 보기" → 기록, 마지막 확인 안내 문구) |

### 14.2 검사 결과

| 검사 | 결과 |
|------|------|
| `npx tsc -b` | exit 0 |
| `npx oxlint` | 파일 79개, 진단 0(중간에 난 제어 문자 정규식 경고 1건은 고침) |
| `npm run build` | 통과. 첫 JS gzip 109.50 kB |
| `npm test` | tests 10, pass 10, fail 0 |
| 행위 계약 `npx tsc --noEmit` | exit 0 |
| e2e 전체 `E2E_ITER=4`(요청 제한 끔, 카카오 대역) | 1차 29 passed · 6 failed · 1 skipped: TC-06 내 새 단언 잘못(전각 ＠는 형식 오류라 즉시 안내가 아니라 열기 눌러야 뜸)이 원인, 뒤 5개는 107 링크 저장이 안 돼 이어서 실패. 시험 코드 고친 뒤 2차 35 passed · 1 skipped · 실패 0. TC-10 안내 문구 단언 추가 뒤 3차(최종) 35 passed · 1 skipped · 실패 0 |
| axe | e2e TC-33: 29화면 위반 0. 별도 확인 16화면(시작 409, 기록 108 · 105 · 102 · 106, 받을 곳 오류 6상태 · 저장 안내, 마감 오류 · 사라짐, 보내기 전 확인 등) WCAG 2.1 A · AA 기준 위반 0. 기준 없이 돌리면 단계 화면들이 `page-has-heading-one`(제목이 h2, 모범 사례 규칙, moderate) 1건씩 나옴 |

### 14.3 실제 서버 확인 (375 × 812, 스크린샷 `.temp/iter-4/fix-*.png`)

| 항목 | 결과 | 스크린샷 |
|------|------|----------|
| 시작 409 + 단추(회원 108) | 안내 두 문장 + "내 펀딩 기록 보기" → 기록 화면 이동 | fix-start-yearly.png, fix-history-108-year.png |
| 기록 연도 · 상태 | 108 "마감됐어요 · 2026년 11월 22일 끝남" 등 4장, 105 "받기 마무리함 · 2026년 12월 10일 마무리", 102 "모으는 중 · 2026년 12월 15일 마감"(코랄 채움), 106 "잠시 멈춤" | fix-history-108-year.png, fix-history-105-done.png, fix-history-102.png, fix-history-106.png |
| 받을 곳 띄어쓰기 | `…/guar dian` → 띄어쓰기 문구, 도움말 0, 직접 열어 보기 막힘, 확인 칸 위 맨 위 요소가 칸 자신(가려지지 않음) | fix-receiver-space.png |
| 역슬래시 · 전각 점 | 둘 다 "카카오페이 송금 링크만 쓸 수 있어요…", 열어 보기 막힘, 확인 칸 보임 | fix-receiver-backslash.png, fix-receiver-fullwidth-dot.png |
| toss.me | 새 문구, 도움말 0, 확인 칸 보임 | fix-receiver-toss.png |
| 그 밖 형식(`abc`) | 열어 보기 누르면 "링크 모양이 맞지 않아요…", 확인 칸 보임 | fix-receiver-invalid.png |
| 오류 상태에서 다음 | 링크 문구 + "직접 열어서 확인해 주세요." 두 줄. 확인 칸은 보이나 그 아래 체크 오류 줄은 단추 바 뒤에 걸림(스크롤하면 보임) | fix-receiver-space-next.png |
| 저장 뒤 다시 열기 | PUT 200 → "카카오페이 송금 링크가 저장돼 있어요. 바꿀 때만 새 링크를 붙여 넣어 주세요." | fix-receiver-saved.png |
| 마감 오류 사라짐 | 지난 시각으로 다음 → 오류 → 생일 바꿈(마감 12-22 23:59로 맞춰짐) → 오류 0. 마감 칸 직접 고침은 e2e TC-09(tc-09-error-cleared.png) | fix-deadline-error.png, fix-deadline-error-cleared.png |
| 마지막 확인 안내 | e2e TC-10에서 체크 전 보임 · 체크 뒤 사라짐 확인. 별도 확인 화면(fix-review-hint.png)은 빈 항목이 있는 초안이라 이 문구 대신 "비어 있는 내용" 안내가 나온 상태 | tc-10-review-hint.png |
| 보내기 전 확인 상자 | "…확인해 주세요.", "…물어봐 주세요." | fix-before-send-copy.png |

- 콘솔 오류(리소스 실패 제외) 0  
- 끝난 뒤: 3000 vite 프로세스만 PID로 종료, `run-local.py stop` 5/5, `python test-data/load.py` 재적재.  
  행 수 member 13 · funding 18 · report 115 · receiver 11 · closing_card 3 등 시작 전과 같음  

### 14.4 남은 점 · 확인 못 한 것
- 받을 곳 오류 + 체크 오류가 함께 뜨면 체크 오류 줄이 단추 바 뒤에 걸림(A7 같은 뿌리). 확인 칸 자체는 보임  
- 상태 글자 짧게 바꾸기(다 모임 · 마감 · 받기 끝, 도그냥 4.2)는 명세 2.3 글자와 달라 하지 않음. 바꾸려면 명세 결정 필요  
- "다른 주소 오류" 문구 줄이기, 화면 읽기 "(새 탭으로 열림)" · "(새 창으로 열림)" 통일, 기록에서 들어간 화면의 뒤로 가기(U-N9),  
  안내 글 속 링크만 골라 넣기(P4)는 이번 지시 범위 밖이라 하지 않음  
- 실제 카카오페이 공유 문구 형식, 실제 휴대폰에서 붙여넣기 줄바꿈 처리  

## 15. 담당자 결정 4건 반영 (2026-12-12, 데브-프론트)

근거: `docs/develop/test/verify-sp-4.md` 4장. 담당자가 4건 모두 권장안으로 정함(2026-12-12, 클로니 전달)  

### 15.1 바꾼 것

| # | 결정 | 파일 | 바뀐 내용 |
|:-:|------|------|-----------|
| 1 | 탈퇴 확인 창 단추 위계(U-N6) | `frontend/src/components/owner/WithdrawSheet.tsx` | "아니요"를 글자 단추 → 테두리 단추(`btn-line`, 높이 44px, 15px 글자). "탈퇴하기"는 진한 52px 그대로 |
| 2 | 키 없을 때 공유 단추 이름(U-N5) | `frontend/src/utils/share.ts` | `kakaoShareLabel`: 초대 "링크 복사해서 카톡에 보내기", 고마움 카드 "링크 복사해서 단톡방에 보내기". 키 있을 때 "카카오톡으로 보내기" · "단톡방에 보내기", 공유 시트 있는 휴대폰 "공유하기"는 그대로 |
| 3 | 기록 상태 글자 | `frontend/src/pages/funding/HistoryPage.tsx` | 모으는 중 / 잠시 멈춤 / 다 모임 / 마감 / 받기 끝. 색 강약 · 날짜 줄은 그대로 |
| 3 | 명세 | `docs/develop/verify-fix-spec_20261212.md` | 2.3 표 글자를 같게 고치고 "담당자 결정 2026-12-12" 줄 추가. 5.4의 "계좌 정보 문구 그대로 둠" 줄도 결정 4에 맞춰 고침 |
| 4 | 마무리 화면 받을 곳 이름(U-N11) | `frontend/src/pages/funding/ClosedPage.tsx`, `MyFundingPage.tsx` | "계좌 정보(송금 앱 링크, 계좌번호)" → "받을 곳 정보(계좌번호, 송금 링크)". 나오는 곳 2곳(마무리 본문, "다 받았어요" 확인 창) |
| - | 시험 | `e2e/tests/scenarios.spec.ts` | TC-25 "받기 마무리함" → "받기 끝", TC-12 공유 단추 이름 정규식에 "카톡에 보내기" 추가, "링크 복사" 단추 찾기에 `exact: true`(새 이름 "링크 복사해서 …"와 겹쳐 strict mode 위반이 나서) |

- "아니요"를 누르면 창만 닫힘(동작 그대로)  
- 받을 곳 저장 뒤 알림 "계좌 정보를 지웠어요"와 입력 오류 "계좌 정보를 다시 확인해 주세요."는 마무리 화면 문구가 아니라 그대로 둠  

### 15.2 검사 결과

| 검사 | 결과 |
|------|------|
| `npx tsc -b` | exit 0 |
| `npm run lint`(oxlint) | exit 0, 출력 진단 없음 |
| `npm run build` | 통과. 첫 JS gzip 109.49 kB |
| `npm test` | tests 10, pass 10, fail 0 |
| 행위 계약 `npx tsc --noEmit` | exit 0(계약 파일은 고치지 않음) |
| e2e 전체 `E2E_ITER=5`(요청 제한 끔, 카카오 대역) | 1차 34 passed · 1 failed · 1 skipped: TC-12 `getByRole('button', { name: '링크 복사' })`가 새 단추 이름 "링크 복사해서 카톡에 보내기"와 같이 잡혀 strict mode 위반. 실수로 같은 상태에서 한 번 더 돌려 같은 결과(34 · 1 · 1). `exact: true`로 고치고 시드 다시 적재 뒤 최종 35 passed · 1 skipped · 실패 0. skipped는 TC-30 · 31 · 36(장애 주입 · 부하 · 역산 200건, 화면 시험 범위 밖) |
| axe | e2e TC-33: 29화면 위반 0. 별도 확인 10화면(탈퇴 확인 창, 기록 108 · 103 · 106 · 102 · 105, "다 받았어요" 창, 초대, 마무리, 고마움 카드) WCAG 2.1 A · AA 기준 위반 0 |

### 15.3 실제 서버 확인 (375 × 812, 스크립트 확인, 스크린샷 `.temp/iter-5/c-*.png`)

| 항목 | 결과 | 스크린샷 |
|------|------|----------|
| 탈퇴 확인 창(107) | "아니요" 높이 44 · 너비 335, class `btn btn-line h-11`, "탈퇴하기" 높이 52. "아니요" 누르면 창 닫히고 /start 그대로 | c-withdraw-dialog.png |
| 기록 108 | "마감 · 2026년 11월 22일 끝남" 등 4장 | c-history-108.png |
| 기록 103 | "다 모임 · 2026년 12월 11일 끝남" | c-history-103.png |
| 기록 106 · 102 | "잠시 멈춤 · 2026년 12월 15일 마감", "모으는 중 · 2026년 12월 15일 마감" | c-history-106.png, c-history-102.png |
| 기록 105 | "받기 끝 · 2026년 12월 10일 마무리" → 누르면 마무리 화면 | c-history-105.png |
| "다 받았어요" 창(103) | "받을 곳 정보(계좌번호, 송금 링크)를 바로 지워요." | c-done-sheet-103.png |
| 마무리 화면(105) | "…받을 곳 정보(계좌번호, 송금 링크)는 지웠어요." | c-closed-105.png |
| 초대 화면(102, 키 없음) | 단추 "링크 복사해서 카톡에 보내기" | c-invite-share.png |
| 고마움 카드(105, 키 없음) | 단추 "링크 복사해서 단톡방에 보내기" | c-thanks-card-share.png |

- e2e 화면 사진도 `.temp/iter-5/`에 같이 있음(tc-12-sheet.png, tc-25-history.png 등)  
- 끝난 뒤: 3000 vite 프로세스만 PID로 종료(명령줄 vite.js 확인), `run-local.py stop` 5/5, 포트 3000 · 8080 ~ 8083 · 8090 비어 있음.  
  `python test-data/load.py` 재적재, 행 수 member 13 · pending_deletion 2 · funding 18 · report 115 · report_correction 6 ·  
  receiver 11 · activity_log 567 · photo 9 · closing_card 3 · share.activity_log 10(시작 전과 같음)  

### 15.4 남은 점 · 확인 못 한 것
- 카카오 키를 넣은 상태의 단추 이름("카카오톡으로 보내기" · "단톡방에 보내기")은 키가 없어 화면에서 확인 못 함(코드만 그대로 둠)  
- 공유 시트가 있는 실제 휴대폰에서 "공유하기"로 나오는지, 실제 카카오톡 안 브라우저 표시는 확인 못 함  
- 기록 카드에서 "마감" 칩 옆 날짜 줄이 "○월 ○일 끝남", "모으는 중" 칩 옆이 "○월 ○일 마감"이라 "마감"이 칩과 날짜 줄에 함께 쓰임.  
  지시 범위 밖이라 그대로 둠(필요하면 도그냥 판단)  
- 화면 읽기 프로그램 실제 낭독은 확인 못 함(axe 자동 검사만)  
