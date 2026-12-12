# 프로토타입 사전 점검 결과 (Phase 3 / Step 1, iteration 1)

## 요약

- 점검자: 가디언(QA) / 점검일: 2026-12-12  
- 프로토타입 경로: docs/plan/design/uiux/prototype-final/index.html (화면 19개, s06 · s12 없음)  
- 검증 모드: 사전 점검 (프론트 3000 + Mock 4010, 뷰포트 375×812 한 가지)  
- 화면 커버리지: 19/19 (100%) — MISSING 0건, N/A 0건  
- 이슈: Critical 0 / Major 1 / Minor 5 (아래 이슈 목록)  
- 판정: 미통과 (통과 기준: 레이아웃 · 네비게이션 차이 0건인데 Major 1건 있음. 수정 1건이면 통과 가능)  
- 콘솔 오류: 자바스크립트 오류 0건. 'cdn.wishmoa.example' 사진 주소를 못 찾는 오류만 있음(Mock 샘플 주소라 정상)  
- 스크린샷: .temp/precheck/{화면ID}-proto.png, -dev.png (상태별 별도 이름은 5장 참고)  

## 1. 제외 파일

| 파일 | 제외 사유 |
|------|----------|
| README.md, 프로토타입_*.md 3개 | 설명 문서(화면 아님) |
| flow-script.html | 시연 흐름 소개 페이지. 화면 연결 확인은 전체 검증(Step 4)에서 사용 |
| 시연 영역(왼쪽 패널, 화면 목록 창 sheet-nav, 시연 배지, '(시연)' 버튼 3개, '다른 친구로' · '마감 상태로' 도구) | 시연 장치. dev-plan 0장 제외 범위 |

## 2. 화면 · 상태 인벤토리 (프로토타입에서 직접 추출)

- 화면 19개: s00 ~ s05, s07 ~ s11, s13 ~ s20 (`data-screen` 19개 확인)  
- 화면 안 상태: s02 사진 없음/있음, s05 링크형/계좌형, s11 진행 중/끝남, s15 처음/이미 알림, s17 링크형/계좌형,  
  s18 진행 중/끝난 뒤, s19 일반/목표 도달, s20 마감/다 모임  
- 보조 창 3개: sheet-share(s10), sheet-big(s16 · s18), sheet-done(s11). sheet-nav는 시연용이라 제외  
- 공통 요소(common.js Web Components): 없음. 프로토타입은 한 파일 안 스크립트이며 공통 부품은 위쪽 막대(.appbar)뿐  

## 3. 화면 매핑

| 화면 ID | 화면명 | 개발 라우트 | 페이지 컴포넌트 | 매핑 상태 | UI 비교 | 비고 |
|---|---|---|---|---|---|---|
| SCR-00 | s00 로그인 | / | LoginPage | MAPPED | MATCH | '친구가 보낸 링크로 왔어요'는 시연 전용이라 제외 |
| SCR-01 | s01 시작하기 | /start | StartPage | MAPPED | MATCH(위쪽 여백 m-01) | - |
| SCR-02 | s02 선물 올리기 1/7 | /new/gift | GiftStepPage | MAPPED | DIFF(m-03) | 사진 흉내 상자는 실제 업로드로 교체 |
| SCR-03 | s03 목표 금액 2/7 | /new/target | TargetStepPage | MAPPED | MATCH | 범위 오류 문구 2종 같음 |
| SCR-04 | s04 함께할 인원 3/7 | /new/people | PeopleStepPage | MAPPED | MATCH(A1) | 추천 금액 숫자 생략은 설계 결정 A1 |
| SCR-05 | s05 받을 곳 4/7 | /new/receiver | ReceiverStepPage | MAPPED | DIFF(m-04, m-05) | s06 계좌번호는 s05 안에 합쳐짐 |
| SCR-07 | s07 모자랄 때, 남을 때 5/7 | /new/rules | RulesStepPage | MAPPED | MATCH | 빈 상태: 오류 문구 + 다음 비활성 같음 |
| SCR-08 | s08 생일, 마감 6/7 | /new/deadline | DeadlineStepPage | MAPPED | MATCH | - |
| SCR-09 | s09 마지막 확인 7/7 | /new/review | ReviewStepPage | MAPPED | MATCH | 6줄 · 보여요/안 보여요 · 체크 · 버튼 모두 있음 |
| SCR-10 | s10 초대 알리기 | /funding/invite | InvitePage | MAPPED | MATCH | 보조 창 sheet-share 포함 |
| SCR-11 | s11 내 펀딩 | /funding | MyFundingPage | MAPPED | MATCH | 진행 중 · 끝남 두 상태 모두 확인 |
| SCR-13 | s13 마무리 | /funding/closed | ClosedPage | MAPPED | MATCH | '다 받았어요' 전에는 /funding으로 되돌림(프로토와 같은 동작) |
| SCR-14 | s14 고마움 카드 | /funding/card | ThanksCardPage | MAPPED | MATCH | 인사 3개 중 1개만 보임(Mock 데이터) |
| SCR-15 | s15 초대 보기 | /i/:inviteToken, /invite | InvitationPage | MAPPED | MATCH | 처음 · 이미 알림 · 끝남(→상태 안내) 확인 |
| SCR-16 | s16 보탤 금액 | /invite/amount | AmountPage | MAPPED | DIFF(M-01) | 큰 금액 확인 창 포함 |
| SCR-17 | s17 보내기 전 확인 | /invite/send | BeforeSendPage | MAPPED | MATCH | 링크형 · 계좌형 모두 확인 |
| SCR-18 | s18 보냈어요 알리기 | /invite/report | ReportPage | MAPPED | MATCH | 진행 중 · 끝난 뒤 안내 확인 |
| SCR-19 | s19 고마워요 | /invite/thanks | ThankYouPage | MAPPED | MATCH | - |
| SCR-20 | s20 상태 안내 | /invite/status | StatusPage | MAPPED | MATCH | 마감 · 다 모임 · 인원 참 · 못 찾음 확인 |

- EXTRA(프로토타입에 없는 개발 라우트, 판정 미반영): `/auth/kakao/callback`(로그인 처리 경로), `*`(404 화면),  
  `/invite`(초대 토큰을 주소에서 숨긴 뒤 쓰는 경로)  
- 담당자 결정 D-01 추가 4종(정정 · 입금 더하기 · 초대 문구 · 친구 마무리 카드)은 기존 화면 안 부품으로 구현되어 있음을 확인  
  (s11 끝남에 '고치기' · '+ 입금 더하기', s10 초대 문구 줄, s20 마무리 카드). 프로토타입에 없어서 비교 대상 아님  

## 4. 화면 UI 비교 결과

### 4.1 같다고 확인한 것
- 글자 크기 · 굵기 · 색 · 높이: s03에서 제목 24px 700, 입력 칸 높이 52px, 주 버튼 52px #F4978E, 안내문 13px 같음  
- 글꼴만 `Pretendard`(프로토) / `Pretendard Variable`(개발)로 이름이 다르며 보이는 모양은 같음  
- 안내 문구: 오류 문구(s02 · s03 · s07), 끝난 펀딩 안내(s18 · s20), 보조 창 3개의 문구가 프로토타입과 글자 단위로 같음  
- 친구 화면 s15 ~ s20에 선물 가격 · 목표 금액 · 남은 금액 · 모인 % 없음(D-04), 응원 인원 수 없음(D-05) 확인  

### 4.2 차이 요약
- Major 1건, Minor 5건. 상세는 6장 이슈 목록  

## 5. 스크린샷 목록 (.temp/precheck/)

| 화면 | 프로토타입 | 개발 |
|---|---|---|
| s00 | s00-proto.png | s00-dev.png |
| s01 | s01-proto.png | s01-dev.png |
| s02 | s02-proto.png | s02-dev.png |
| s03 | s03-proto.png | s03-dev.png |
| s04 | s04-proto.png | s04-dev.png |
| s05 | s05-proto.png | s05-dev.png |
| s07 | s07-proto.png | s07-dev.png |
| s08 | s08-proto.png | s08-dev.png |
| s09 | s09-proto.png | s09-dev.png |
| s10 | s10-proto.png | s10-dev.png |
| s11 | s11-proto.png | s11-dev.png |
| s13 | s13-proto.png | s13-dev.png |
| s14 | s14-proto.png | s14-dev.png |
| s15 | s15-proto.png | s15-dev.png |
| s16 | s16-proto.png | s16-dev.png |
| s17 | s17-proto.png | s17-dev.png |
| s18 | s18-proto.png | s18-dev.png |
| s19 | s19-proto.png | s19-dev.png |
| s20 | s20-proto.png | s20-dev.png |
| s05 계좌형 | s05acc-proto.png | s05acc-dev.png |
| s11 끝남 | s11c-proto.png | s11c-dev.png |
| s11 '다 받았어요' 창 | s11sheet-proto.png | s11sheet-dev.png |
| s16 추천 금액 고른 뒤 | s16b-proto.png | s16b-dev.png |
| s17 계좌형 | - | s17acc-dev.png |
| s10 공유 창 · s16 큰 금액 창 · s02 오류 · s03 오류 · s07 빈 상태 | - | s10sheet-dev.png, s16big-dev.png, s02err-dev.png, s03err-dev.png, s07-dev.png |
| s18 끝난 뒤 · s20 다 모임 · s15 이미 알림 · 404 | - | s18ended-dev.png, s20full-dev.png, s15after-dev.png, 404-dev.png |

- s11 끝남 · s13 · s17 · s19 · s20은 화면 이동이나 서버 응답 상태가 필요해서 Playwright 응답 가로채기로 재현함  
  (끝남: owner 응답 status를 CLOSED_DEADLINE으로, 계좌형: receiver 응답 type을 BANK_ACCOUNT로,  
  큰 금액: amount-check의 needsConfirm을 true로)  
- 프로토타입 s11 · s13 · s17 · s19는 화면 안 버튼을 눌러 이동해 촬영함  

## 6. 이슈 목록 (데브-프론트 수정용)

| 이슈 ID | 대상 | 심각도 | 파일 | 기대(프로토타입) | 실제(개발) | 담당 |
|---|---|---|---|---|---|---|
| M-01 | SCR-16 | Major | frontend/src/pages/invite/AmountPage.tsx | 금액을 고르면 아래 주 버튼 글자는 '다음'(0원일 때와 같은 글자) | 금액을 고르면 '30,000원 보태기'처럼 금액이 들어간 글자로 바뀜. 같은 화면에서 글자가 바뀌어 네비게이션 라벨 차이임 | 데브-프론트 (글자를 '다음'으로 맞추거나, 개선 의도면 도그냥 · 담당자 확인 후 프로토타입을 고침) |
| m-01 | 전 화면(SCR-01 ~ 20) | Minor | frontend/src/components/common/Screen.tsx 등 | 화면 맨 위 글자 · 막대가 위에서 약 57px에 시작(시연 배지 자리 32px 포함) | 약 25px에 시작해 모든 화면에서 32px 위로 붙어 있음. 시연 배지 자리라 실서비스에는 불필요할 수 있어 담당자 판단 필요 | 담당자 판단 후 데브-프론트 |
| m-02 | SCR-05 · 07 · 09 · 10 · 11 · 14 · 15 · 17 등 | Minor | frontend/src/styles/ (option · notice · 둥근 칸) | 선택지 · 안내 상자 · 설명 상자의 모서리가 왼쪽 4px, 오른쪽 12px(프로토타입의 `rounded-l` 도구 클래스가 만든 결과) | 네 모서리 모두 12px. 스타일 가이드의 12px 의도에는 개발이 맞고 프로토타입이 어긋난 것으로 보이나 확인 필요 | 담당자 판단(프로토타입 오류 vs 의도) |
| m-03 | SCR-02 | Minor | frontend/src/pages/create/GiftStepPage.tsx | 사진이 있으면 사진이 꽉 차게 보임 | 사진 주소를 못 불러오면 깨진 그림 아이콘과 대체 글자 '올린 선물 사진'이 그대로 노출됨(s15는 '선물 사진이 없어요'로 대체함). 불러오기 실패 대체 화면 필요 | 데브-프론트 |
| m-04 | SCR-05 계좌형 | Minor | frontend/src/pages/create/ReceiverStepPage.tsx | 은행: 글자 입력 칸 | 은행: 목록에서 고르는 칸(브라우저 기본 화살표 모양). 설계 결정 A2(은행 코드)에 따른 변경이라 모양만 다른 입력 칸과 맞출지 확인 필요 | 도그냥 확인 후 데브-프론트 |
| m-05 | SCR-05 | Minor | 같은 파일 | 받을 곳을 고르면 바로 입력 칸이 보임 | 두 선택지 아래에 '저장된 받을 곳: 신한 ****6789. 바꾸려면 아래에 다시 넣어 주세요.' 줄이 추가됨(프로토타입에 없음). 다시 들어온 사람용 안내로 보이며 UIUX 문서 근거 확인 필요 | 도그냥 확인 |

- 심각도 기준: Critical은 화면 MISSING 또는 Critical TC 플로우 기능 MISSING. 이번에는 해당 없음  
- 정상으로 판정한 차이(이슈 아님): s04 추천 금액 숫자 생략(A1), 친구 화면 금액 · % 없음(D-04), s05 '직접 열어 보기' 실제 링크 열기(A6),  
  '(시연)' 글자 없음, 시연 배지 · 화면 목록 단추 없음  

## 7. 확인하지 못한 것 (정직한 보고)

- 뷰포트 375px 한 가지만 확인. 390px · 데스크톱 1280px은 보지 않음(요청 범위가 375px)  
- 모든 값은 Mock 샘플 데이터라 숫자 차이(예: 30만 원 vs 18만 원)는 비교하지 않음. 선물 사진은 Mock 주소가 열리지 않아 사진이 있는 모양은 못 봄  
- s02 사진을 실제로 올린 상태, s08 날짜 오류 문구, s09-1 '열 수 없음' 창(프로토타입에 없는 설계 기준 화면)은 보지 않음  
- s10 초대 문구 고르기: Mock이 문구 1개만 주어 고르는 모양(D-01)을 확인하지 못함. s14 인사도 1개만 보임  
- s17 계좌형은 개발만 촬영함(프로토타입 계좌형 s17은 s05에서 계좌를 골라 들어가야 보여 이번에 촬영하지 못함)  
- 글자 하나하나의 줄바꿈 · 간격은 스크린샷 눈 비교와 s03 계산 값 비교까지. 전 화면 계산 값 비교는 하지 않음  
- 동작 확인(기능 커버리지)은 이번 모드 범위 밖. 화면에서 눈에 띈 동작(주 버튼 비활성, 보조 창 열고 닫기, 이동 가드)만 부수적으로 확인  

## 8. 반복 이력

| iteration | 화면 커버리지 | 주요 조치 |
|---|---|---|
| 1 | 19/19 (100%) | 최초 점검. Major 1 · Minor 5 기록, 수정 전달 대기 |
