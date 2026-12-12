# 제품 검증 1회차 결정 반영 화면 명세 (D-09 ~ D-12)

- 작성: 아키(소프트웨어 아키텍트), 2026-12-12  
- 대상 독자: 데브-프론트(화면 구현), 데브-백(서버 항목 확인), 가디언(시험 영향)  
- 근거: `docs/develop/test/verify-po-2.md`(M-01 ~ M-04), `verify-sp-2.md`(U1),  
  `verify-po-2-M03-사실확인_20261212.md`(F1 ~ F15), `docs/develop/local-integration.md` 9장  
- 결정: 2026-12-12 담당자 "모두 권장안대로" → `docs/develop/dev-plan.md` 담당자 결정 결과 D-09 ~ D-12  
- 이 문서는 명세만 담음. 코드 · 프로토타입(`uiux/prototype-final`)은 고치지 않았음  
- 지키는 규칙: 친구 화면에 선물 가격 · 목표 금액 · 남은 금액 · %를 보이지 않음(D-04). 이번 변경은 친구 화면에 금액을 더하지 않음

## 0. 한눈에 보기

| 결정 | verify ID | 화면 변경 | 서버 변경 |
|------|-----------|-----------|-----------|
| D-09 메뉴 입구 | M-04 · U1 | 주인공 화면 머리 오른쪽 메뉴, 새 화면 '내 펀딩 기록' | **필요**: funding 내 펀딩 목록 API 1개(2.3) |
| D-10 주인공 설문 | M-01 | 마무리 화면 "짧은 설문 하기" | 없음(웹 앱 설정값) |
| D-11 주소 숨김 · 동의 | M-02 | 안내줄 · 친구 설문 · 로그인 동의 한 줄 | 없음(실제 주소 값만 D-07대로 담당자 제공) |
| D-12 송금 링크 호스트 | M-03 | 받을 곳 화면 순서 · 문구 · 오류 안내 | 데브-백 진행 중(`UNSUPPORTED_LINK_HOST` 422) |

## 1. 공통: 주소 설정값과 "쓸 수 있는 주소" 규칙

### 1.1 설정값 (`frontend/src/config/links.ts`)

| 키 | 환경변수(빌드 시점) | 쓰는 곳 | 상태 |
|----|---------------------|---------|------|
| `abuseContact` | `VITE_ABUSE_CONTACT_URL` | 안내줄, 메뉴 '문의하기' | 기존 |
| `privacyPolicy` | `VITE_PRIVACY_POLICY_URL` | 안내줄, 메뉴, 로그인 동의 | 기존 |
| `terms` | `VITE_TERMS_URL` | 메뉴, 로그인 동의 | **추가** |
| `ownerSurvey` | `VITE_OWNER_SURVEY_URL` | 주인공 마무리 화면 | **추가** |

- 친구 설문 주소는 지금처럼 share 응답 `surveyUrl`(서버 설정 `share/config/content.json`)을 씀. 서버 변경 없음  
- 빌드 시점 값으로 둔 이유: 기존 `links.ts`와 같은 방식이라 새 장치가 필요 없음.  
  대신 주소가 바뀌면 웹 앱을 다시 빌드해야 함(시범 운영 전 1회 확정이라 허용). 런타임 설정(`runtime.ts`)으로 옮기는 것은 필요 시 검토  
- `.env.development` · `.env.live`에는 값을 넣지 않음(빈 값 = 숨김 상태로 개발 · 시험)

### 1.2 쓸 수 있는 주소 판정 `usableLink(url): string`

- 위치 후보: `frontend/src/config/links.ts` 안 함수 1개. 모든 외부 주소(설정값 4개 + share `surveyUrl`)는 이 함수를 거쳐 씀  
- 아래 중 하나면 빈 문자열(= 없음)을 돌려주고, 아니면 주소를 그대로 돌려줌

| 조건 | 예 | 이유 |
|------|----|------|
| 비었거나 공백뿐 | `''` | 값 미정(D-07) |
| URL로 읽을 수 없음 | `forms` | 잘못된 값 |
| `https:`가 아님 | `http://…`, `javascript:…` | 안전하지 않은 주소 차단 |
| 호스트가 예약 · 시험용 이름 | `example.com` · `example.net` · `example.org`와 그 하위, `*.example` · `*.test` · `*.invalid` · `*.localhost`, `localhost` | 임시 주소 숨김(`forms.example.com` 등) |

- 예약 이름 목록 근거: 문서 예시 · 시험용으로 따로 떼어 둔 도메인 이름(RFC 2606 · 6761). 실제 서비스 주소가 될 수 없음  
- 주소가 "없음"이면 **글자째 숨김**("주소 미정" 글자를 어디에도 보이지 않음). 예외는 로그인 동의 한 줄(4.3)  
- 외부 주소는 모두 새 창: `target="_blank" rel="noopener noreferrer"` + 화면 읽기용 `(새 창으로 열림)`  
- 주소 뒤에 펀딩 ID · 별명 등 어떤 값도 붙이지 않음(개인정보를 주소에 싣지 않음)

## 2. D-09 받음 확인 뒤 입구: 메뉴 → '내 펀딩 기록' · '탈퇴'

### 2.1 기존 API로 되는지 확인 결과

| 기능 | 기존 API | 판정 | 근거 |
|------|----------|------|------|
| 탈퇴 | `DELETE /api/v1/members/me` (`withdrawMember`) | **가능**. 토큰만 있으면 됨, 펀딩 ID 불필요 | member-api.yaml 104줄, 화면 `MyFundingPage.tsx` 탈퇴 창 |
| 내 펀딩 기록 | `GET /api/v1/fundings/{fundingId}` (`getOwnerFunding`) | **불가(공백)**. 펀딩 ID를 알아야 함 | 아래 |

- 받음 확인을 마친 주인공이 다시 로그인하면 `nextRoute=GIFT_CREATE` · `fundingId=null`
  (funding 내부 `/internal/v1/fundings/active`는 진행 중 · 정정 기간 안만 돌려줌)  
- 웹 앱은 로그인 때 `ownerStore.fundingId`를 이 값(null)으로 덮어씀(`KakaoCallbackPage.tsx`). 그래서 지난 펀딩 ID를 얻을 길이 없음  
- `createFunding`의 409 `YEARLY_LIMIT` 오류 본문에도 펀딩 ID가 없음  
- 결론: '내 펀딩 기록'에는 **funding 새 조회 API 1개가 필요**(2.3). 탈퇴는 지금 바로 구현 가능

### 2.2 메뉴 입구

- 새 부품 `frontend/src/components/owner/OwnerMenu.tsx`(파일 후보): 메뉴 단추 + 아래에서 올라오는 창(`Sheet`)  
- 단추: 아이콘 `~icons/solar/hamburger-menu-linear`, 크기 44 × 44, `aria-label="메뉴"`, 화면 머리 오른쪽 끝

| 화면 | 파일 후보 | 위치 |
|------|-----------|------|
| 시작 | `pages/create/StartPage.tsx` | 인사말("○○ 님, 반가워요") 줄 오른쪽 끝 |
| 내 펀딩 | `pages/funding/MyFundingPage.tsx` | 로고 줄 오른쪽, D-day 표시 뒤 |
| 마무리 | `pages/funding/ClosedPage.tsx` | 맨 위 "다 모였어요 / 마감됐어요" 줄 오른쪽 끝 |
| 고마움 카드 | `pages/funding/ThanksCardPage.tsx` | `AppBar` 오른쪽 빈 칸 |
| 초대 알리기 | `pages/funding/InvitePage.tsx` | 맨 위 "펀딩을 열었어요" 줄 오른쪽 끝 |
| 내 펀딩 기록(새 화면) | `pages/funding/HistoryPage.tsx` | 두지 않음(뒤로 가기만) |

- 넣지 않는 화면: 선물 올리기 7단계(`pages/create/*StepPage.tsx`) · 로그인 · 로그인 중 · 친구 화면 전부 · 없는 화면.  
  이유: 7단계는 한 단계 한 질문 흐름을 지키고, 뒤로 가면 시작 화면에서 메뉴가 보임. 친구는 로그인이 없음  
- `AppBar`는 친구 화면(`invite/*`)도 씀. 그래서 `AppBar`에 선택 속성 `right?: ReactNode`만 더하고,
  메뉴는 주인공 화면이 넘길 때만 그림(친구 화면은 그대로)

메뉴 창 내용 (창 제목 "메뉴")

| 순서 | 항목 | 보일 조건 | 누르면 |
|:----:|------|-----------|--------|
| 1 | 내 펀딩 기록 | 늘 | `/funding/history`로 이동 |
| 2 | 문의하기 | `usableLink(LINKS.abuseContact)` 있음 | 새 창 |
| 3 | 이용약관 | `usableLink(LINKS.terms)` 있음 | 새 창 |
| 4 | 개인정보 처리방침 | `usableLink(LINKS.privacyPolicy)` 있음 | 새 창 |
| 5 | 탈퇴하기 | 늘. 맨 아래, 작은 회색 글자(지금 내 펀딩 화면의 탈퇴 글자와 같은 모양) | 탈퇴 확인 창 |

- 탈퇴 확인 창은 `MyFundingPage.tsx` 안의 창을 공통 부품 `components/owner/WithdrawSheet.tsx`(후보)로 빼서 함께 씀.  
  문구 · 동작은 지금과 같음: 제목 "탈퇴할까요?", "내 펀딩과 올린 사진을 바로 지워요." "한 번 지우면 되돌릴 수 없어요.",  
  "탈퇴하기"(어두운 단추) / "아니요". 204 → 토큰 · 화면 캐시 지움 → `/`  
- 내 펀딩 화면 아래 기존 "탈퇴하기" 글자는 남김(TC-34 시험 경로 유지, D-02)

로그인 상태별 동작

| 상태 | 동작 |
|------|------|
| 로그인 안 됨 | 메뉴를 그리지 않음. 주인공 화면은 이미 `AuthGuard`가 `/`로 보냄 |
| 토큰 만료(서버 401) | 기존 처리 그대로: `client.ts`가 토큰을 지우고 `AuthGuard`가 로그인 화면으로 보냄 |
| 탈퇴 실패(네트워크 등) | 창 안에 `errorMessage()` 문구(지금과 같음) |

### 2.3 '내 펀딩 기록' 화면과 필요한 서버 API

새 경로 `/funding/history`(로그인 필요, `router/index.tsx`의 `AuthGuard` 안). 화면 파일 후보 `pages/funding/HistoryPage.tsx`

| 상태 | 보일 문구 · 동작 |
|------|-----------------|
| 불러오는 중 | `ScreenSkeleton` |
| 실패 | `LoadError` "기록을 불러오지 못했어요." + 다시 시도 |
| 0건 | 제목 "내 펀딩 기록", 본문 "아직 연 펀딩이 없어요.", 단추 "선물 올리러 가기" → `/start` |
| 1건 이상 | 카드 목록(최근 것부터). 카드 1장 = 선물 이름, 상태 글자, 날짜 한 줄 |

카드 상태 글자 (주인공 본인 화면이라 금액은 넣지 않고 상태만 보임)

| 서버 값 | 글자 | 날짜 줄 |
|---------|------|---------|
| `OPEN` | 모으는 중 | `deadlineAt` "○월 ○일 마감" |
| `PAUSED` | 잠시 멈춤 | `deadlineAt` |
| `CLOSED_GOAL` · `CLOSED_DEADLINE` + `receiptConfirmedAt` 없음 | 다 모임 / 마감 | `closedAt` "○월 ○일 끝남" |
| 위 + `receiptConfirmedAt` 있음 | 받기 끝 | `receiptConfirmedAt` "○월 ○일 마무리" |

- 상태 글자: 담당자 결정 2026-12-12(verify-sp-4 4장 #1) — 짧은 명사로 통일(모으는 중 / 잠시 멈춤 / 다 모임 / 마감 / 받기 끝)  

카드를 누르면

1. `ownerStore.update({ fundingId })`  
2. `receiptConfirmedAt` 있으면 `/funding/closed`(마무리 → "고마움 카드 만들기"), 없으면 `/funding`

주의(데브-프론트): 기록에서 고른 끝난 펀딩 ID가 `ownerStore.fundingId`에 남으면 시작 화면의  
"초안이 있으면 이어 씀" 판단(`StartPage.tsx` `go()`)이 끝난 펀딩을 초안으로 착각함.  
`go()`는 그 펀딩 상태가 `DRAFT`일 때만 이어 쓰고, 그 밖이면 `createFunding`을 불러 서버 판단(`YEARLY_LIMIT` 등)을 따름

필요한 서버 API (2026-12-12 데브-백 구현 완료, 설계 반영 완료)

| 항목 | 내용 |
|------|------|
| 경로 | `GET /api/v1/fundings` (`listMyFundings`). 같은 경로의 `POST`(`createFunding`)와 짝 |
| 인증 | 주인공 토큰(`bearerAuth`), Gateway가 `X-Member-Id` 전달 |
| 조회 조건 | `owner_member_id = 회원 ID`, `status <> 'DRAFT'`, 최근 만든 순. 정리된 펀딩(PURGED)은 회원 ID가 지워져 자동 제외 |
| 색인 | 기존 `idx_funding_member_created (owner_member_id, created_at DESC)` 사용. DB 변경 없음 |
| 응답 200 | `{ items: [{ fundingId, status, giftName, deadlineAt, closedAt, receiptConfirmedAt }] }`. 금액 필드 없음. `status`는 OPEN · PAUSED · CLOSED_GOAL · CLOSED_DEADLINE. 마감 지난 진행 중은 CLOSED_DEADLINE, 이때 `closedAt`이 비면 마감 시각 |
| 페이지 나눔 | 없음(1년에 1번 열기 규칙 + 보관 기간 정리로 건수가 적음) |
| 그 밖 | 401, `Cache-Control: no-store`, 응답 로그에 선물 이름 남기지 않음 |
| 로컬 Gateway | `tools/local-gateway/local_gateway/routes.py`가 `/api/v1/fundings` 정확 일치 · 모든 메서드를 funding으로 보냄. 변경 없음 |
| 운영 Gateway | AWS API Gateway는 아직 미구축. 구축 때 이 경로에 `GET` 메서드 등록 필요 |

- 설계 반영: `funding-api.yaml`(`listMyFundings`, `MyFundingListResponse` · `MyFundingItem`), `class/funding.puml`,
  `sequence/inner/funding-내펀딩기록조회.puml`. 서버 구현 근거 `docs/develop/backend-result-funding.md` 11장  
- 화면은 이 API가 있다고 보고 구현함(따로 "준비 중" 처리 불필요). 실패 시 위 표의 실패 상태를 따름

## 3. D-10 주인공 사후 설문: 마무리 화면 "짧은 설문 하기"

- 화면: 마무리 `pages/funding/ClosedPage.tsx` (UIUX L32, PRD FR-23)  
- 주소 출처: 웹 앱 설정값 `LINKS.ownerSurvey`(`VITE_OWNER_SURVEY_URL`).  
  **고른 이유: 서버 변경 0이고 D-07 주소들과 같은 방식이며, 마무리 화면은 `getOwnerFunding`만 읽어  
  "다 받았어요" 응답의 `surveyLinkCode`(v0.1 서버는 항상 null)를 다시 받을 수 없기 때문**  
- `funding-api.yaml`의 `surveyLinkCode`는 "예약, 웹 앱은 쓰지 않음"으로 설명을 고침(삭제하지 않음, 계약 유지)

| 항목 | 내용 |
|------|------|
| 위치 | 본문 "미리 정한 기준" 상자 아래, 마지막 안내("선물을 샀다면 …") 위 |
| 안내 한 줄 | "원하는 선물을 받았는지 알려 주세요. wishmoa를 더 낫게 만드는 데 써요." |
| 단추 | "짧은 설문 하기" + 바깥으로 나가는 화살표 아이콘(`arrow-right-up-linear`), 선 단추(`btn btn-line`, 높이 44) |
| 열기 | 새 창, 화면 읽기 `(새 창으로 열림)` |
| 숨김 조건 | `usableLink(LINKS.ownerSurvey)`가 빈 값이면 안내 한 줄과 단추를 함께 숨김 |
| 아래 막대 | 그대로 "고마움 카드 만들기"(주 단추 유지) |
| 누름 기록 | 없음(설문 응답 수로 셈). 기록이 필요하면 별도 결정 |

## 4. D-11 문의 · 처리방침 · 임시 주소 숨김, 로그인 동의 한 줄

### 4.1 화면 아래 안내줄 `components/common/SiteLinks.tsx`

| 줄 | 보일 조건 | 문구 |
|----|-----------|------|
| 문의 | `usableLink(LINKS.abuseContact)` 있음 | "문의, 신고: 문의하기"(밑줄 링크, 기존 `onAbuseOpen` 기록 유지) |
| 처리방침 | `usableLink(LINKS.privacyPolicy)` 있음 | "개인정보 처리방침"(밑줄 링크) |
| 둘 다 없음 | - | 부품 전체를 그리지 않음(`null`) |

- "주소 미정" 글자를 만드는 `text()` 함수와 링크 없는 "개인정보 처리방침" 글자는 지움  
- 쓰는 곳: `invite/InvitationPage.tsx`, `invite/StatusPage.tsx`(변경 없음, 부품만 바뀜)

### 4.2 그 밖에 숨길 곳

| 화면 | 파일 후보 | 바꿀 점 |
|------|-----------|---------|
| 친구 끝남 화면 마무리 카드 | `invite/StatusPage.tsx` | "친구용 짧은 설문" 링크는 `usableLink(card.data.surveyUrl)` 있을 때만. 지금 로컬 값 `forms.example.com`이면 숨김 |
| 내 펀딩(멈춤 상태) | `funding/MyFundingPage.tsx` | 문구 "문의가 필요하면 아래 안내줄로 알려 주세요."는 이 화면에 안내줄이 없어 맞지 않음. 문의 주소 있으면 "문의가 필요하면 메뉴의 '문의하기'로 알려 주세요.", 없으면 이 문장 없이 "운영자가 확인하는 중이에요."만 |

### 4.3 로그인 동의 한 줄 `pages/auth/LoginPage.tsx`

- 위치: "카카오로 시작하기" 단추 바로 아래, 가운데 정렬, 12px · 회색(`text-ink3`)  
- 문구: "시작하면 **이용약관**과 **개인정보 처리방침**에 동의하게 돼요."  
- 주소 있음: 두 이름이 각각 밑줄 링크(새 창)  
- 주소 없음: 그 이름만 링크 없이 보통 글자. 줄 자체는 숨기지 않음(동의 안내는 늘 보여야 하므로)  
- 시범 운영 배포 조건: 운영 빌드에서 `VITE_TERMS_URL` · `VITE_PRIVACY_POLICY_URL` · `VITE_ABUSE_CONTACT_URL`이
  `usableLink` 기준으로 비어 있으면 배포를 멈추는 검사 필요(파이프 담당, 5장). 글자만 보이는 상태는 개발 · 시험 전용  
- 확인 못 한 것: 이 문구가 개인정보 수집 동의로서 충분한지(별도 동의 절차 필요 여부)는 법률 판단이라 인사이트 확인 필요

## 5. D-12 받을 곳 송금 링크: 카카오페이만, 계좌번호 먼저

### 5.1 서버 규칙 (설계 반영 완료, 구현은 데브-백)

- 허용 호스트: `funding/app/domain/receiver_rules.py` 상수 `ALLOWED_TRANSFER_LINK_HOSTS = ("qr.kakaopay.com",)`  
- 판정: https + 소문자로 바꾼 호스트가 목록과 **정확히 같음**. 끝 일치 · 하위 도메인 허용 없음  
  (`qr.kakaopay.com.evil.com`, `pay.qr.kakaopay.com` 거절)  
- 호스트가 같아도 사용자 정보(`https://a@qr.kakaopay.com/…`)나 포트(`https://qr.kakaopay.com:8443/…`)가 붙으면
  `UNSUPPORTED_LINK_HOST`(데브-백 구현 기준, 2026-12-12)  
- 검사 순서: 형식(`INVALID_LINK`) → 호스트(`UNSUPPORTED_LINK_HOST`) → 직접 확인(`SELF_CHECK_REQUIRED`)  
- 이미 저장된 값은 다시 검사하지 않음(시범 운영 전)

### 5.2 받을 곳 화면 `pages/create/ReceiverStepPage.tsx`

| 항목 | 지금 | 바뀐 뒤 |
|------|------|---------|
| 선택지 순서 | 송금 앱 링크 → 계좌번호 | **계좌번호 → 카카오페이 송금 링크** |
| 처음 고른 값 | `TRANSFER_LINK` | `BANK_ACCOUNT`(임시 보관값 · 저장값이 있으면 그것) |
| 계좌번호 설명 | "송금 앱을 쓸 수 없을 때" | "추천 · 어느 송금 앱으로도 받을 수 있어요" |
| 링크 선택지 이름 | "송금 앱 링크" | "카카오페이 송금 링크" |
| 링크 설명 | "토스, 카카오페이 같은 송금 앱의 내 링크" | "qr.kakaopay.com으로 시작하는 내 송금 링크" |
| 입력 칸 이름 | `송금 앱의 "나에게 보내기" 링크` | "카카오페이 송금 링크" |
| 입력 칸 예시 | `https://` | `https://qr.kakaopay.com/` |
| 입력 칸 도움말 | "링크를 붙인 뒤 직접 열어서 내 이름이 나오는지 확인해 주세요." | "붙인 뒤 직접 열어 보세요. 내 이름이 안 나오면 계좌번호로 등록해 주세요." |

화면 안 미리 검사 (서버가 최종 판단, 화면은 빠른 안내용)

- 상수 `ALLOWED_TRANSFER_LINK_HOSTS = ['qr.kakaopay.com']`를 `config/policy.ts`에 두고
  주석 "서버 receiver_rules와 같게 유지"  
- `LINK_PATTERN` 정규식 대신 `new URL()`로 읽어 `protocol === 'https:'`, 호스트 정확 일치,
  `username` · `password` · `port`가 모두 빈 값인지 봄(서버와 같은 조건)  
- 형식은 맞지만 호스트가 다르면 "직접 열어 보기" 전에 바로 칸 아래 오류를 보이고 "직접 열어 보기"는 누를 수 없음  
- 호스트가 `toss.me`면 전용 문구(아래 표), 그 밖은 일반 문구

### 5.3 오류 코드별 안내 문구 (`utils/errors.ts` 표 + 받을 곳 화면)

| 코드 · 경우 | 보일 곳 | 문구 |
|-------------|---------|------|
| `UNSUPPORTED_LINK_HOST` (새로 추가) | 링크 칸 아래 | "카카오페이 송금 링크만 쓸 수 있어요. 계좌번호로 등록해 주세요." |
| 위 + 입력 호스트가 `toss.me`(화면 미리 검사) | 링크 칸 아래 | "토스아이디 링크는 2024년 8월에 서비스가 끝났어요. 토스는 계좌번호로 등록해 주세요." |
| `INVALID_LINK` (문구 바꿈) | 링크 칸 아래 | "링크 주소를 다시 확인해 주세요. https://qr.kakaopay.com/ 으로 시작해야 해요." |
| `SELF_CHECK_REQUIRED` | 체크 칸 아래 | "직접 열어서 확인해 주세요."(지금과 같음) |
| `INVALID_ACCOUNT` | 계좌 칸 아래 | "계좌 정보를 다시 확인해 주세요."(지금과 같음) |
| `FUNDING_ALREADY_OPEN` | 화면 아래 오류 | "이미 열린 펀딩이에요. 연 뒤에는 바꿀 수 없어요."(지금과 같음) |
| 연결 실패 | 화면 아래 오류 | `NETWORK_MESSAGE`(지금과 같음) |

- `UNSUPPORTED_LINK_HOST` · `INVALID_LINK`는 화면 아래 공통 오류가 아니라 **링크 칸 오류(`errors.payLink`)**로 보임  
- 두 오류 문구 아래에 글자 단추 "계좌번호로 바꾸기" → 선택지를 `BANK_ACCOUNT`로 바꾸고 오류를 지움  
- toss.me 근거: 2024-08-01 종료(사실확인 F3, 공식 안내는 검색 요약으로만 확인), 오늘 열면 종료 공지로 이동(F1, 직접 확인)

### 5.4 같이 바꿀 문구

| 화면 | 파일 후보 | 지금 | 바뀐 뒤 |
|------|-----------|------|---------|
| 마지막 확인 | `create/ReviewStepPage.tsx` 126줄 | "송금 앱 링크 (확인함)" | "카카오페이 송금 링크 (확인함)" |
| 친구 보내기 전 확인 | `invite/BeforeSendPage.tsx` | "송금 앱으로 보내기" | 선택: 링크면 "카카오페이로 보내기". 금액 · 목표는 더하지 않음(D-04) |

- 마무리 · 내 펀딩의 "계좌 정보(송금 앱 링크, 계좌번호)"는 "받을 곳 정보(계좌번호, 송금 링크)"로 바꿈  
  (담당자 결정 2026-12-12, verify-sp-4 4장 #4)

## 6. 서버 쪽 추가 구현 목록 (데브-백 ④ 범위 밖)

| # | 항목 | 담당 후보 | 필수 여부 | 근거 |
|:-:|------|-----------|-----------|------|
| S-1 | funding `GET /api/v1/fundings`(`listMyFundings`). 서버 · 설계 반영 완료(2026-12-12). 남은 것: 행위 계약 시험 추가 | 데브-백 · 가디언 | 계약 시험만 남음 | 2.1 · 2.3 |
| S-2 | 운영 Gateway에 `GET /api/v1/fundings` 메서드 등록 | 파이프 | 배포 단계 | 2.3 |
| S-3 | 운영 빌드 배포 검사: 문의 · 약관 · 처리방침 주소 비면 중단 | 파이프 | 시범 운영 전 | 4.3 |
| S-4 | `share/config/content.json` `surveyUrl`을 실제 친구 설문 주소로(그 전까지는 빈 값 권장, share-api 예시는 `''`로 바꿈) | 담당자 값 → 데브-백 설정 | 시범 운영 전(값만) | 4.2, D-07 |
| S-5 | 시험 자료 송금 링크를 허용 호스트로: `test-data/load.py` 38 ~ 47줄(`example.com/pay/…`) | 데브-백 | 권장(시드는 DB에 바로 넣어 지금도 동작) | 5.1 |
| S-6 | e2e `e2e/tests/scenarios.spec.ts` 278 · 662줄 `https://example.com/pay/wishmoa-e2e-107` → 화면 저장 시 422로 실패 예상, 허용 호스트 시험값 + 바깥 이동 가로채기 필요 | 가디언 | ④ 적용 시 필수 | 5.1 |
| S-7 | 행위 계약 `test/design-contract/integration/03-받을곳연결펀딩열기.spec.ts` 38 · 46줄 toss.me 예시 교체 | 데브-백 또는 가디언 | 권장 | 사실확인 F13 |

- S-5 ~ S-7은 이번에 실행해 보지 않은 예상임(코드 읽기로 판단)

## 7. 확인 못 한 것

- 진짜 카카오페이 송금 링크로 보내기 화면이 열리는지, 링크 유효 기간(사실확인 F10)  
- 카카오페이가 `qr.kakaopay.com` 밖의 주소 형식도 쓰는지  
- 로그인 동의 한 줄의 법적 충분성(4.3)  
- 실제 휴대폰 · 카카오톡 안 브라우저에서 메뉴 · 새 창 동작
