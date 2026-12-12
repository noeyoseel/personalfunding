# 프론트엔드 개발 결과 (Prism Mock 기반)

- 작성: 데브-프론트, 2026-12-11  
- 범위: `frontend/` (Vite 8 + React 19 + TypeScript, react-router 7, TanStack Query, axios, Tailwind 4 빌드 시점)  
- 기준: `docs/plan/design/uiux/prototype-final/index.html`(프로토타입 수정 안 함), UIUX 설계 7장(프로토타입에 없는 화면 4개)  
- 연동 대상: Prism Mock 진입점 `http://localhost:4010` (실제 백엔드 연동은 Phase 3)  

## 1. 구현 결과 요약

| 항목 | 결과 |
|------|------|
| 라우트 | 20개 + 404 (`/invite` 별칭 1개 추가: 초대 토큰을 주소창에서 숨긴 뒤의 주소) |
| 주인공 화면 | 12개 (로그인 전 2개 제외, AuthGuard로 보호) |
| 프로토타입 화면 | 19개 전부 구현 (s00 ~ s20, s06 · s12는 프로토타입에도 없음) |
| D-01 새 화면(UIUX 기준) | 4개 구현: 정정(내 펀딩 끝남 상태 안), 입금 더하기(아래 창), 초대 문구 고르기(초대 알리기 안), 친구 마무리 카드(상태 안내 안) |
| D-02 탈퇴 | 내 펀딩 맨 아래 "탈퇴하기" 글자 버튼 + 확인 창(문구는 도그냥 확인 필요) |
| 보조 창 | 공유 직전 안내, 큰 금액 확인(친구 2곳), 다 받았어요 확인, 열 수 없음(09-1), 금액 고치기, 입금 더하기, 탈퇴 |
| API 연동 | 29개 중 27개 (미사용: `getMyReport` 아래 6장, `putOwnerContribution`은 범위 제외) |
| 빌드 · 린트 | `tsc -b` 통과, `npm run build` 통과, `oxlint` 경고 0 · 오류 0 |
| 초대(친구) 경로 첫 JS | 약 142.5KB(gzip) — 예산 150KB 이하, 여유 약 7.5KB |
| 하드코딩 점검 | `MOCK_` · `SAMPLE_` · `FAKE_` · TODO · FIXME 0건. API 주소 · 카카오 키는 환경변수 |

## 2. 구현 구조

| 구분 | 경로 | 내용 |
|------|------|------|
| 토큰 | `src/styles/tokens.css` | 현재 프로토타입 tailwind.config · style 값과 대조해 일치 확인(색 11, 모서리 4, 글꼴, 그림자). 수정 없음 |
| 공통 모양 | `src/styles/components.css` | 프로토타입 `.btn .field .card .option .chip .notice .check .sheet .toast` 이식 |
| 공통 컴포넌트 | `src/components/common/` | Screen, AppBar, BottomBar, Button, Field, Choice, Sheet, ToastProvider, GiftPhoto, Logo, LoadState, SiteLinks, StepScreen |
| 레이아웃 | `src/layouts/AppLayout.tsx` | 390px 폭 한 종류. 모든 화면 공통(헤더 · 하단 탭 없음, 프로토타입도 같음) |
| API | `src/services/api/` | memberService, fundingService(주인공 + 친구 invitationService), shareService. 타입은 `src/types/` (OpenAPI 1:1) |
| 훅 | `src/hooks/` | useOwner, useInvitation, useShareContent, useToast, useFromReview, useInitOnce, useInviteToken |
| 저장소 | `src/store/` | 토큰, 주인공 정보, 친구 진행 상태(sessionStorage), 친구 신고 기록(30일), 선물 임시 내용(24시간) |
| 정책 · 문구 | `src/config/policy.ts`, `src/utils/errors.ts`, `src/utils/rules.ts` | 정책 값 한 곳, 오류 코드 → 안내 문구 표, 기준 문구 표 |

- 화면별 코드 분할: 모든 페이지 `lazy`. 시연 도구(왼쪽 패널, 화면 목록, "(시연)" 버튼)는 만들지 않음  
- 이동: 한 파일 해시 이동 → 경로 이동. 초대 토큰은 진입 직후 `/invite`로 바꿔 주소창에서 숨김(탭 안 저장소에 보관)  
- 접근성: 화면 전환 시 문서 제목 변경 + 제목으로 포커스, 아래 창에 Esc 닫기 · 포커스 가두기 · 돌려놓기,  
  입력 오류는 `role=alert` 글로도 알림, 하나 고르기는 `role=radio`, 움직임 줄이기 설정 대응  

## 3. 화면 커버리지

범례: 완료 = 프로토타입과 같게 구현, 변경 = 의도적 차이(5장), UIUX = 프로토타입이 없어 UIUX 7장 기준

| # | 프로토타입 | 구현 페이지 | 경로 | 레이아웃 · 인증 | 상태 |
|---|-----------|-----------|------|---------------|------|
| 1 | s00 로그인 | LoginPage | `/` | AppLayout · 공개 | 완료 (시연 버튼 "친구가 보낸 링크로 왔어요" 제외) |
| 2 | 없음(처리 경로) | KakaoCallbackPage | `/auth/kakao/callback` | 공개 | 완료 |
| 3 | s01 시작하기 | StartPage | `/start` | 주인공 | 완료 |
| 4 | s02 선물 올리기 1/7 | GiftStepPage | `/new/gift` | 주인공 | 변경 (사진 실제 올리기, 시연 사진 제거) |
| 5 | s03 목표 금액 2/7 | TargetStepPage | `/new/target` | 주인공 | 완료 |
| 6 | s04 함께할 인원 3/7 | PeopleStepPage | `/new/people` | 주인공 | 변경 (추천 금액 숫자 제거, dev-plan A1) |
| 7 | s05 받을 곳 4/7 | ReceiverStepPage | `/new/receiver` | 주인공 | 변경 (은행 선택 목록, 실제 링크 열기) |
| 8 | s07 모자랄 때 · 남을 때 5/7 | RulesStepPage | `/new/rules` | 주인공 | 완료 |
| 9 | s08 생일 · 마감 6/7 | DeadlineStepPage | `/new/deadline` | 주인공 | 완료 |
| 10 | s09 마지막 확인 7/7 | ReviewStepPage | `/new/review` | 주인공 | 완료 + UIUX 09-1 열 수 없음 창 |
| 11 | s10 초대 알리기 + sheet-share | InvitePage | `/funding/invite` | 주인공 | 완료 + UIUX 문구 고르기 |
| 12 | s11 내 펀딩 + sheet-done | MyFundingPage | `/funding` | 주인공 | 완료 + UIUX 정정 · 입금 더하기 · 탈퇴 |
| 13 | s13 마무리 | ClosedPage | `/funding/closed` | 주인공 | 완료 |
| 14 | s14 고마움 카드 | ThanksCardPage | `/funding/card` | 주인공 | 완료 |
| 15 | s15 초대 보기 | InvitationPage | `/i/:inviteToken` → `/invite` | 친구 · 공개 | 완료 |
| 16 | s16 보탤 금액 + sheet-big | AmountPage | `/invite/amount` | 친구 | 완료 |
| 17 | s17 보내기 전 확인 | BeforeSendPage | `/invite/send` | 친구 | 완료 |
| 18 | s18 보냈어요 알리기 + sheet-big | ReportPage | `/invite/report` | 친구 | 완료 |
| 19 | s19 고마워요 | ThankYouPage | `/invite/thanks` | 친구 | 완료 |
| 20 | s20 상태 안내 | StatusPage | `/invite/status?kind=` | 친구 | 완료 + UIUX 20-A · B 마무리 카드 (볼 수 없음 C는 6장) |

## 4. 요소 커버리지 (프로토타입 공통 요소 → 구현)

| 프로토타입 요소 | 구현 | 일치 확인 |
|---------------|------|----------|
| `.btn-primary / dark / line / text`, 카카오 노랑 버튼 | Button (variant 5종) | 높이 52, 모서리 6, 비활성 색 |
| `.field` + 금액 칸(쉼표, "원") | Field (`money`) | 쉼표 자동, 오른쪽 "원" |
| `.option` + `.radio` 하나 고르기 | Choice, 받을 곳 · 은행 카드 | role=radio, 고르면 진한 테두리 |
| `.chip` 추천 금액(3칸) | AmountPage | "추천" 꼬리표 포함 |
| `.notice` 안내 상자, 확인 안내 상자 | 클래스 그대로 | |
| `.check` 확인 체크 | 받을 곳(열어 본 뒤 활성), 마지막 확인 | |
| 위쪽 막대(뒤로 · n / 7) | AppBar | 단계 1 ~ 7 |
| 아래 창 · 짧은 알림 | Sheet, ToastProvider | 2.2초 |
| 사진 상자 | GiftStepPage | 빈 상태 · 올리는 중 · 미리 보기 · 지우기 |
| 인원 스테퍼 1 ~ 50, 끝 값 흐림 | PeopleStepPage | |
| 6줄 요약 + 줄별 고치기, "확인으로 돌아가기" | ReviewStepPage + `?from=review` | 확인함 |
| 별명 글자 수 0/10 | ReportPage | |
| 알림 띠 · 별명 목록 · 통장과 맞춰 보기 칩 | MyFundingPage | 칩 문구 2종 |
| 로고(wishmoa.) | Logo (`branding` SVG 복사) | |

네비게이션: 하단 탭 · 사이드 메뉴 없음(프로토타입도 위쪽 막대 뒤로 버튼만) → 라벨 · 순서 대조 대상 없음

## 5. 프로토타입과 다른 점 (의도적)

| 구분 | 프로토타입 | 구현 | 이유 |
|------|-----------|------|------|
| 시연 요소 | 시연 배지, 화면 목록, "(시연)" 버튼, 예시 사진 | 제거 | README: 실제 서비스에 만들지 않음 |
| 위쪽 여백 | 시연 배지 자리로 약 32px 더 큼 | 그만큼 줄임(안전 영역 반영) | 배지가 없으므로 |
| 선물 사진 | 예시 사진 | 실제 올린 사진 또는 선물 그림 아이콘 | 예시 사진은 시연용 |
| 입력 기본값 | "무선 이어폰", "180,000", 예시 링크 · 계좌 등 | 빈 칸 + 안내 문구 | 시연 값 |
| 인원 화면 추천 금액 | "1만 · 2만 · 3만 원" 숫자 | "추천 금액 버튼으로만 보여요" | A1: 친구 추천 금액 복제 금지 |
| 은행 | 글자 입력 | 선택 목록(22곳) | API가 `bankCode` 3자리만 받음(A2) |
| 직접 열어 보기 | 흉내 알림 | 이 탭에서 링크로 이동 | A6, `window.open` 금지 |
| 보탤 금액 오류 | "목표 금액 초과" 판단 | 1원 이상 · 공통 상한 100만 원만 검사, 확인 창은 서버 `needsConfirm` | A4, D2 ~ D4 |
| 생일 기본값 | 오늘 + 12일 | 빈 칸(고르면 마감이 전날 23:59로 채워짐) | 시연 값 |
| 친구 화면 금액 | 없음 | 없음 확인(선물 가격 · 목표 · 남은 금액 · % 0건, 친구 응답 타입에 필드 없음) | FR-27 미승인 · D-04 |

## 6. API 연동 현황

| 구분 | 사용 | 비고 |
|------|------|------|
| member | `loginWithKakao`, `withdrawMember` | 키 없는 개발 환경은 개발용 인가 코드로 로그인 처리 경로 호출 |
| funding 주인공 | `createFunding`, `getOwnerFunding`, `updateGift`, `getBurdenEstimate`, `updateTarget`, `saveReceiver`, `updateRules`, `updateDeadline`, `openFunding`, `listFundingReports`, `createReportCorrection`, `createManualDeposit`, `confirmReceipt` | 열기 · 다 받았어요에 Idempotency-Key |
| funding 친구 | `getInvitationSummary`, `checkContributionAmount`, `getInvitationReceiver`, `createReport`, `updateMyReport`, `recordInvitationEvent` | 신고 ID는 화면 진입 시 한 번만 만들어 재전송해도 1건 |
| share | `listInviteMessages`, `listClosingCardPhrases`, `recordShareEvent`, `uploadPhoto`, `saveClosingCard`, `getClosingCardByInvitation` | |
| 미사용 | `getMyReport`: 서비스 함수는 있으나 화면에서 부르지 않음(이 휴대폰 저장 기록으로 "이미 알림" 판단) | 7장 |

개발 전용 환경변수(`frontend/.env.development`, 운영 빌드에는 안 들어감): `VITE_DEV_MEMBER_ID`(Mock이 요구하는 X-Member-Id),
`VITE_DEV_KAKAO_CODE`. 운영 환경변수: `VITE_API_BASE_URL`, `VITE_KAKAO_JS_KEY`, `VITE_KAKAO_SDK_URL`, `VITE_KAKAO_SDK_INTEGRITY`,
`VITE_ABUSE_CONTACT_URL`, `VITE_PRIVACY_POLICY_URL`(D-07 값 확정 전에는 "주소 미정"으로 보임).

## 7. 확인 결과 (Mock 켠 상태, dev 서버, 375 × 812, Playwright)

| 흐름 | 결과 |
|------|------|
| 로그인(개발 코드) → 내 펀딩, 이미 로그인 상태로 `/` 열기 → 내 펀딩으로 이동 | 통과 |
| 펀딩 만들기: 시작 → 선물(필수 검사 오류 · 가격 쉼표) → 목표(범위 오류) → 인원(+1, 한 사람 몫) → 받을 곳 → 기준 → 마감 → 마지막 확인 → 고치기 왕복 → 열기 | 통과 |
| 받을 곳 계좌 모드(검사 오류 3개 → 입력 → 저장), 링크 모드(열어 보기 전 확인 체크 비활성), 사진 올리기(파일 → 업로드 → 미리 보기) | 통과 |
| 초대 알리기 → 공유 직전 안내 → 보내기, 링크 복사 알림 → 내 펀딩 | 통과 (카카오 키 없는 환경의 보내기 폴백은 아래 미검증) |
| 친구: `/i/토큰` → `/invite`(토큰 숨김) → 보탤 금액(추천 칩 3개, 버튼 "30,000원 보태기") → 보내기 전 확인 → 보냈어요 알리기(별명 오류 · 금액 채움) → 고마워요 → 이미 알림 상태 → 상태 안내 | 통과 |
| 끝난 펀딩(응답 가로채기로 마감 상태 재현): 금액 고치기 · 입금 더하기 · 확인 안 됨 · 다 받았어요 확인 → 마무리 → 고마움 카드 → 탈퇴(토큰 삭제 후 로그인 화면) | 통과 |
| 09-1 열 수 없음 창(`YEARLY_LIMIT` 응답 가로채기) | 통과 |
| 친구 첫 화면에 금액 숫자 · % 없음 | 통과 |
| 가로 넘침(화면 폭을 넘는 요소) | 확인한 22개 화면 모두 0 |
| 콘솔 오류 | 앱 오류 0. Mock 응답의 가짜 사진 주소(`cdn.wishmoa.example`) 이름 풀이 실패 1건은 Mock 데이터 때문이며 사진 자리는 선물 그림으로 대체됨. 시험 중 일부러 만든 409 응답 1건 제외 |
| 스크린샷 | `.temp/frontend-compare/` 에 `app-*.png`(구현) 와 `proto-*.png`(프로토타입) 쌍. s15 · s17 · s09 는 눈으로 대조해 모양 · 문구 일치 확인(나머지는 파일만 저장, 전수 눈 대조는 못 함) |
| 초대 경로 JS(gzip) | 142,544 바이트 (`vite preview`에서 실제 요청된 JS 17개를 gzip -9로 합산) |

## 8. 미검증 · 남은 문제 · 확인 필요

미검증(실제로 확인하지 못함):  
- 실제 휴대폰 · 카카오톡 안 브라우저 · 아이폰 Safari 동작, 화면 읽기 프로그램(VoiceOver · TalkBack) 낭독, axe 자동 점검  
- 카카오 로그인 · 카카오 공유: 키(EXT-02) 미설정이라 SDK 연동 코드와 폴백(기본 공유 창 → 링크 복사)만 구현.  
  SDK 주소 · 무결성 해시는 환경변수이며 값 미설정. 데스크톱 헤드리스 시험에서는 첫 "보내기"가 복사 권한 거부로 실패 알림이 떴고 이후 "링크 복사" 버튼은 성공  
- 송금 앱에 다녀와 받을 곳 화면이 유지되는지(뒤로 가기 캐시 복원 여부는 브라우저마다 다름. 복원이 안 되면 링크를 다시 붙여야 함)  
- 사진 HEIC · 10MB 한도 · 큰 사진 축소 품질(1 × 1 PNG 업로드만 확인)  
- 서버가 상태를 바꿔 주는 흐름(실제로 끝남, 목표 도달, 신고 수정 3회 제한)은 Mock이 상태를 갖지 않아 응답 가로채기 또는 코드 확인만 함  

남은 문제 · 차이:  
- Mock `getOwnerFunding`은 항상 `DRAFT`를 돌려줘 내 펀딩에 "아직 열지 않았어요" 상자가 함께 보임(실제 서버에서는 상태에 맞게 바뀜)  
- 초대 경로 JS가 예산 150KB에 7.5KB 차이로 가까움. 화면을 더하면 먼저 점검 필요  
- `getMyReport`를 부르지 않음: 신고 기록이 이 휴대폰 저장소에만 있어 저장소를 지우면 "이미 알림"이 사라짐(HL 6.1.2가 알려 둔 한계와 같음)  
- "확인 안 됨" 되돌리기: API에 되돌리기 종류가 없어 `AMOUNT_FIX`(원래 금액)로 대신 호출함. 백엔드 확인 필요  
- 상태 안내 C(운영자가 멈춘 펀딩 "지금은 볼 수 없는 펀딩이에요")는 만들지 않음: 친구 API는 멈춘 펀딩도 404 `FUNDING_UNAVAILABLE`로 알려 "찾을 수 없어요"와 같은 화면이 됨(dev-plan 5.3)  
- 보탤 금액 칸에 "0"만 쓰면 프로토타입은 오류를 보이지만 구현은 칸을 비움(숫자 0은 빈 칸 처리)  
- 친구 응답의 `cheerCount`는 화면에 쓰지 않음(D-05)  

확인 필요(도그냥 · 담당자):  
- 탈퇴 확인 창 문구("내 펀딩과 올린 사진을 바로 지워요 / 한 번 지우면 되돌릴 수 없어요") 확정  
- 열 수 없음 창(09-1) 보조 문구, "고칠 수 있는 횟수를 모두 썼어요" 문구(D5, 설계 미기재)  
- FR-27 승인 여부(친구 화면 모인 %), 문의 · 신고 · 처리방침 주소(D-07)  

## 9. 수정 내역 (클로니 검토 반영, 2026-12-12)
- 제목 포커스 테두리: 화면 이동 때 제목으로 옮기는 포커스(tabindex=-1)는 테두리를 그리지 않게 함(base.css). 키보드 Tab 이동은 2px 테두리 유지 확인.
- 깨진 사진: GiftPhoto(사진 실패 시 선물 그림으로 대체)를 내 펀딩·초대 화면에 적용, /funding에서 깨진 이미지 0개 확인.
- 흐림: s10 · s16은 등장 애니메이션 중 촬영된 것. 끝난 뒤 불투명도 1, 남은 애니메이션 0 확인 후 다시 촬영. s16의 "다음"이 회색인 것은 금액 미입력 때문에 정상으로 꺼진 버튼임.
- 초대 · 마무리 · 감사카드 화면: 내 펀딩 번호가 저장소에 없으면 "불러오지 못했어요" 대신 내 펀딩 화면으로 보냄. 저장소를 직접 만져 번호 없이 연 경우의 원인이며 정상 로그인 흐름에서는 재현되지 않음(호출 200, 토큰 유지).
- 토큰 삭제: 응답 인터셉터가 401 응답에서만 지움. Mock은 Authorization 헤더가 없으면 401을 주므로, 값을 직접 넣어 헤더가 빠진 요청이 나가면 지워질 수 있음. 정상 로그인 뒤 호출은 모두 200이었음.
