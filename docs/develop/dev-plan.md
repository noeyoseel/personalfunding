# 종합 개발 계획서 - wishmoa (생일 선물 펀딩 서비스)

- 작성일: 2026-12-11  
- 단계: `/npd:develop` Phase 1 / Step 1-1 종합 개발 계획 수립 (진행 모드: 단계별 승인)  
- 작성: 데브-백(백엔드 영역) · 데브-프론트(프론트엔드 영역) · 마법사(AI 영역) / 통합 · 검증: 아키  
- 문서 지위: 개발 단계의 유일한 통합 맥락 문서. 이후 개발 에이전트는 원본 설계 대신 이 문서를 입력으로 씀  
- 표기: "설계 미기재" = 설계 문서에서 확인되지 않은 값. "[통합 결정]" = 근거 문서를 대조해 아키가 이 문서에서 정한 것  
- 실제 키 · 비밀번호 값은 적지 않음. 이름과 출처만 기록함  
- 근거 문서 (경로 앞 `docs/design/` 생략 표기는 설계 폴더 기준)

| 구분 | 문서 |  
|------|------|  
| 범위 · 기술 | `docs/design/high-level-architecture.md`(이하 HL) 6 · 7 · 8 · 11 · 12 · 13 · 14장 |  
| 담당자 판단 | `docs/design/high-level-architecture-review.md`(이하 review) 5장 D1 ~ D7 |  
| 서비스 · 패턴 | `docs/design/logical-architecture.md` 2장, `docs/design/pattern-definition.md` |  
| API | `docs/design/api/member-api.yaml`, `funding-api.yaml`, `share-api.yaml` |  
| 시퀀스 | `docs/design/sequence/outer/01 ~ 10`, `sequence/inner/*.puml` 26개, `sequence/api-sequence-traceability.md` |  
| 클래스 | `docs/design/class/common-base.puml`, `{service}.puml`, `package-structure.md` |  
| 데이터 | `docs/design/database/{service}.md` · `{service}-schema.md` · `{service}-erd.puml`, `cache-db-design.md` |  
| 외부 연동 · AI | `docs/design/external-integrations.md`, `docs/design/ai-service-design.md` |  
| 기획 | `docs/plan/design/userstory_20261209.md`(이하 US), `PRD_20261209.md`, `uiux/uiux_20261209.md`(이하 UIUX) |  
| 프로토타입 | `docs/plan/design/uiux/prototype-final/` (`index.html`, README, 정합성 검토 · 수정내역 · 시연 검증결과) |  
| 영역 초안 | `.temp/dev-plan/be.md`, `fe.md`, `ai.md` (통합 후 이 문서가 대체) |

---

## 0. 개발 범위

- **선택된 개발 단계**: HL 14.1 Phase 1 스프린트 1 ~ 4 전체 (2027-01) — 마일스톤 "시범 운영 시작 판단"  
  - 스프린트 1: `member`(카카오 로그인), JWT 인가자, 설정 저장소, 상태 점검, 통합 시험 틀 — 로그인 → 토큰 → 인가 경로 통과  
  - 스프린트 2: `funding` 펀딩 · 수취정보 모듈(KMS), 주기 작업 경로 — 펀딩 열기 · 마감 종료  
  - 스프린트 3: 참여 모듈(합계 · 자동 종료 · ADR-017), `share` 초대 카드 · 미리보기 — 12.4.2 · 12.4.4 통과  
  - 스프린트 4: 정정 · 다 받았어요 · 삭제, 사진 처리 · 마무리 카드, 규모 · 장애 시험 — 12.4.1 S4 · 12.4.3 통과  
- **범위 요약**: 백엔드 서비스 3개(`member` · `funding` · `share`)의 API 41개(42개 중 주인공 몫 1개 제외, 1.1),  
  웹 앱 페이지 20개(프로토타입 화면 19개 + 로그인 콜백 1개, UIUX 기준 화면 4종은 D-01 확정으로 기존 페이지 안에 추가),  
  유저스토리 꼭 필요(Must) UFR 27개 + 비기능 스토리 8개(US 9장 시범 운영판 138점)  
- **정책 기준**: review 5장 D1 ~ D7은 아키 권장안으로 개발(담당자 결정). D6은 FR-27 미승인이므로 친구용 응답에서  
  `progressPercent` 제거, 주인공 화면 %는 유지. D1(EKS/ECS 예산)은 배포 단계 사안이라 이 계획에 영향 없음  
- **제외 범위**

| 제외 항목 | 사유 · 근거 |  
|----------|------------|  
| HL 14.1 준비 · 시범 운영 · Phase 2 확장 · Phase 3 고도화 | 선택하지 않은 단계 |  
| 인프라 구축(EKS · RDS · API Gateway · WAF · CloudFront · Route 53) | 배포 단계(`/npd:deploy` · `/npd:cicd`) 범위 |  
| Terraform · ArgoCD 구성, CronJob 매니페스트 | 배포 단계 범위(안내서 주의사항) |  
| CI/CD 파이프라인(NFR-SYS-080의 배포 부분), 실기기 3초 측정 · 복구 연습의 운영 환경 실행 | 배포 · 운영 환경 필요. 개발은 시험 코드 · 스크립트까지 |  
| AI 서비스(`ai`), LLM 키(X-01) | AI SKIP (4장) |  
| UFR-FUND-080 주인공 몫 먼저 채우기(`putOwnerContribution`) | US 8장 있으면 좋음(S5), UIUX 13.2 "공개판 자리" |  
| UFR-SHAR-030 대신 알릴 친구, UFR-SHAR-040 산 물건 사진, UFR-FUND-040 1인 부담 안내의 **화면** | US S5, UIUX 13.2. API 필드는 명세대로 받되 화면 없음 |  
| UFR-FUND-090 펀딩 등급 화면, NFR-SYS-060 | US 나중에 묶음. 등급 값은 열기 응답에 기록만 |  
| 프로토타입 시연 도구(왼쪽 패널, `sheet-nav`, "(시연)" 버튼, 다른 친구로 · 마감 상태 만들기) | README "실제 서비스에 만들지 않음" |

- **담당자 결정으로 확정된 범위**(2026-12-11): D-01(UIUX 기준 화면 4종 구현), D-02(탈퇴 최소 진입점),  
  D-03(있으면 좋음 API 4개 포함)

---

## 1. 마이크로서비스 목록

| 서비스명 | 설명 | API 수 (공개 + 내부) | 의존 서비스 | 패턴 | 포트 (로컬 / 컨테이너) |  
|---------|------|-------------------|-----------|------|---------------------|  
| member | 카카오 로그인 위임, 자체 JWT 발급, 탈퇴, 삭제 대기 재요청 | 3개 (2 + 1) | funding (S1-a · S1-b) | Layered (DIP) | 8081 / 8080 |  
| funding | 펀딩 생애, 참여 신고 · 합계 · 정정, 받을 곳 암호화 · 삭제, 주기 작업 | 31개 (21 + 10) | 없음 (호출만 받음) | Layered (DIP) | 8082 / 8080 |  
| share | 초대 · 인사 문구, 공유 기록, 미리보기, 사진 처리, 마무리 카드 | 8개 (7 + 1) | funding (S2) | Layered (DIP) | 8083 / 8080 |  
| **합계** | | **42개 (30 + 12)** | | | |

- 서비스 목록은 `logical-architecture.md` 2.1(member · funding · share)과 일치. AI 서비스 없음(ADR-011)  
- API 수: `api/*.yaml` `paths`의 경로 + 메서드 쌍을 스크립트로 직접 셈(통합 검증 결과 표 V-02)  
- 포트 [통합 결정]: 컨테이너는 8080 고정(HL 7.2.1). 로컬은 각 명세 `servers` 기준 member 8081 · funding 8082 · share 8083.  
  funding 명세의 8080은 "로컬 API Gateway" 자리로 기재돼 있어 로컬 개발 프록시(10-3)가 8080을 씀  
- 실행 방식(ADR-019, HL 6.1.1.1): 동기 `def`, psycopg 3 + psycopg_pool(Pod당 1 ~ 5, 대기 2초), ORM 없음  
- 서비스 외 코드 구성요소: JWT 인가자 함수(Lambda용 Python, HL 6.1.1 표). 서비스가 아니며 검증 로직 · 단위 시험만  
  개발 범위, 배포 연결은 배포 단계 [통합 결정]

### 1.1 API 범위와 스프린트 배치

- 배치 기준 [통합 결정]: HL 14.1(사용자가 지정한 개발 범위 문서, 서비스 의존 순서 반영)을 마일스톤 기준으로 씀.  
  US 9장은 스토리 인수 시점 참고로만 씀(아래 "스프린트 어긋남" 참고)  
- 표의 "범위" 열: O = 구현, X = 제외. "O (D-03)"은 담당자 결정 D-03(2026-12-11)으로 포함 확정된 것

| 서비스 | operationId | 근거 스토리 | 범위 | 스프린트 |  
|--------|-------------|-----------|:---:|:------:|  
| member | `loginWithKakao` | UFR-MEM-010 · 020 | O | 1 |  
| member | `withdrawMember` | NFR-SYS-070 | O (화면 D-02) | 4 |  
| member | `retryPendingDeletions` (내부) | NFR-SYS-070 | O | 4 |  
| funding | `createFunding` · `getOwnerFunding` · `updateGift` | UFR-FUND-010 | O | 2 |  
| funding | `getBurdenEstimate` · `updateTarget` | UFR-FUND-020 · 030 | O | 2 |  
| funding | `saveReceiver` · `updateRules` | UFR-RECV-010 · 020, FUND-050 | O | 2 |  
| funding | `updateDeadline` · `openFunding` | UFR-FUND-060 · 070 | O | 2 |  
| funding | `putOwnerContribution` | UFR-FUND-080 (S) | X | - |  
| funding | `getActiveFunding` (내부) | UFR-MEM-020 | O | 2 |  
| funding | `getPublicSummaryByInviteToken` · `getPublicSummaryByFundingId` (내부) | UFR-SHAR-020 · 050 | O | 2 |  
| funding | `closeExpiredFundings` (내부) | UFR-FUND-110 | O | 2 |  
| funding | `deleteMemberFundings` (내부) | NFR-SYS-070 | O | 2 |  
| funding | `pauseFunding` · `resumeFunding` (내부) | AFR-FUND-010 (S) | O (D-03) | 4 |  
| funding | `getInvitationSummary` · `checkContributionAmount` · `getInvitationReceiver` | UFR-JOIN-010 ~ 050 | O | 3 |  
| funding | `createReport` · `getMyReport` | UFR-JOIN-060 · 070 · 090, FUND-100 | O | 3 |  
| funding | `updateMyReport` | UFR-JOIN-080 (S) | O (D-03) | 3 |  
| funding | `recordInvitationEvent` | UFR-JOIN-100 (S) | O (D-03) | 3 |  
| funding | `listFundingReports` · `createReportCorrection` · `createManualDeposit` | UFR-JOIN-110 · 120 | O | 4 |  
| funding | `confirmReceipt` · `purgeExpiredReceivers` (내부) | UFR-FUND-120, RECV-030 | O | 4 |  
| funding | `purgeExpiredFundings` · `getPhotoKeyStatus` (내부) | NFR-SYS-070 | O | 4 |  
| share | `listInviteMessages` · `recordShareEvent` · `getInvitationPreview` | UFR-SHAR-010 · 020 | O | 3 |  
| share | `uploadPhoto` | UFR-FUND-010 (선물 사진) | O | 2 |  
| share | `listClosingCardPhrases` · `saveClosingCard` · `getClosingCardByInvitation` | UFR-SHAR-050 | O | 4 |  
| share | `cleanupPhotos` (내부) | NFR-SYS-070 | O | 4 |

- 합계: 구현 41개(D-03 확정 4개 포함), 제외 1개(`putOwnerContribution`)  
- `uploadPhoto` [통합 결정]: 선물 사진(UFR-FUND-010, Must, 스프린트 1 화면)이 쓰므로 HL 14.1 "스프린트 4 사진 처리"보다  
  앞당겨 스프린트 2에 둠. 스프린트 1 화면은 Mock으로 진행  
- 명세에 있으나 화면이 없는 값(구현은 명세대로, 화면은 쓰지 않음): `getBurdenEstimate.guideCode`(FUND-040),  
  `recordShareEvent.shareType=INVITE_DELEGATE`(SHAR-030), `saveClosingCard`의 사진(SHAR-040), `openFunding.grade`(FUND-090)  
- 주인공 몫 제외 영향: 합계 · %의 주인공 몫 항은 0으로 계산됨(컬럼은 DDL 0001대로 유지). FUND-080을 당기면  
  (US 9장 NFR-SYS-020 이동 승인 시) API 1개와 화면 11 · 12의 공개판 자리를 추가

### 1.2 스프린트 어긋남 정리 [통합 결정]

| 항목 | US 9장 | HL 14.1 · UIUX 5장 | 이 계획 |  
|------|--------|-------------------|--------|  
| 펀딩 열기 흐름(FUND-010 ~ 070, RECV-010) | 스프린트 1 | funding은 스프린트 2 | 화면은 스프린트 1에 Mock으로 완성, 실연동 · 인수는 스프린트 2 |  
| 친구 참여(JOIN-010 ~ 090) | 스프린트 2 | 참여 모듈 스프린트 3, UIUX 화면 15 ~ 19는 S2 | 화면은 스프린트 2 Mock, 실연동 · 인수는 스프린트 3 |  
| 정정(JOIN-110 · 120) | 스프린트 3 | 스프린트 4 | 스프린트 4 (화면은 D-01) |  
| 진행 중 펀딩으로 바로 가기(MEM-020) | 스프린트 4 | 로그인 응답은 스프린트 1 | API는 스프린트 1(가짜 funding), 실연동 스프린트 2, 인수 4 |

- 근거: 호출받는 `funding`이 먼저 있어야 실연동 가능(2장 의존관계). 전체 범위(스프린트 1 ~ 4)는 같아 범위 증감 없음  
- 영향: US 스프린트별 인수 시점이 1 스프린트씩 늦어지는 스토리가 생김. 시범 운영 시작 판단 시점(스프린트 4 끝)은 같음

---

## 2. 서비스 간 의존관계

```mermaid
graph LR
  WEB[웹 앱] --> GW[API Gateway + JWT 인가자<br/>로컬은 개발 프록시]
  GW --> M[member]
  GW --> F[funding]
  GW --> S[share]
  M -->|S1-a 진행 중 펀딩 조회<br/>S1-b 탈퇴 펀딩 삭제| F
  S -->|S2 공개 요약 · 사진 키 상태| F
  JOB[주기 작업 트리거 5분] -->|삭제 대기 재요청| M
  JOB -->|마감 종료 · 받을 곳 삭제 · 보관 정리| F
  JOB -->|사진 정리| S
  OP[운영자 내부 절차] -->|멈춤 · 되돌리기| F
  M --> KAKAO[카카오 로그인 EXT-01]
  F --> KMS[KMS EXT-03]
  S --> S3[S3 · CloudFront EXT-04 · 05]
```

- 근거: 외부 시퀀스 01(S1-a), 04 · 09(S2), 10(S1-b · S2 일괄 · 주기 작업). 호출받는 쪽은 항상 `funding`, 순환 없음  
- 서비스 간 호출 3종 (동기 HTTP, `X-Internal-Token`, 시간 제한 2초, Retry 1회, 멱등)

| ID | 호출 | 경로 | 실패 시 |  
|----|------|------|--------|  
| S1-a | member → funding | `GET /internal/v1/fundings/active` | 로그인은 성공, 이동 대상 `GIFT_CREATE` |  
| S1-b | member → funding | `POST /internal/v1/fundings/member-deletions` | 삭제 대기 기록, 주기 작업이 재요청 |  
| S2 | share → funding | `GET .../public-summary`, `POST .../photo-key-status` | 미리보기 기본 카드 / 카드 저장 503 / 정리 건너뜀 |

- 사진 키는 웹 앱이 `share` 업로드 응답의 `photoKey`를 `funding`에 넘김(클라이언트 조합). funding → share 호출 없음  
- 호출 방향 규칙 [통합 결정]: `funding`은 다른 서비스를 호출하지 않음(밖으로 나가는 호출은 KMS뿐).  
  `funding`에 `InternalHttpClient`를 두지 않음(10-1 표와 같음). share · member 쪽 데이터 정리는 각 서비스 주기 작업이  
  `funding` 내부 경로를 조회해 처리(결과적 일관성, 최대 5분 + 재시도)

### 2.1 비동기(MQ) 필요 여부

- **판정: 불필요 (MQ 없음)**, ADR-007  
- 근거 1) 외부 시퀀스 01 ~ 10에 서비스 간 비동기 메시지 없음. 서비스 간 호출은 S1 · S2 동기 3종뿐  
- 근거 2) 비동기처럼 보이는 것은 주기 작업 트리거(CronJob 5분)의 내부 HTTP 호출뿐이며 멱등 + 다음 주기 재시도  
- 근거 3) 규모 하루 수십 건. 구독자가 둘 이상 생기면 Phase 3에서 Publisher-Subscriber 검토(HL 8.3.1)  
- 개발 영향: 주기 작업은 별도 프로세스가 아니라 `/internal/v1/**/jobs/*` 경로. 로컬은 스크립트 · 수동 호출로 실행

### 2.2 3개 영역 의존관계 충돌 점검

| 점검 | 결과 |  
|------|------|  
| 백엔드 순서(funding 먼저, member · share는 가짜 포트) ↔ 프론트 순서(Mock 먼저, 서비스 나오는 대로 실연동) | 충돌 없음. 프론트 실연동 시점이 백엔드 완료 스프린트 이후 |  
| 백엔드 ↔ AI | AI SKIP. 연동 지점 0개 |  
| 사진 업로드(share) ↔ 선물 저장(funding) | `uploadPhoto`를 스프린트 2로 당겨 해소(1.1) |  
| share 미리보기 · 카드 ↔ funding 공개 요약 | 공개 요약을 스프린트 2에 먼저 둠 |

### 2.3 요청 경로 · 인증 헤더 경로 [통합 결정]

- 근거: HL 7.2.3 · 8.1.1 · 11.1.1 · 11.2.1, `api/*.yaml` `securitySchemes`, 내부 시퀀스 `funding-*`의 머리 note  
- 서비스 코드는 아래 헤더만 신뢰함. JWT 검증 · 요청 횟수 제한은 Gateway(로컬은 개발 프록시) 책임

| 호출자 | 진입 | 인증 · 식별 값 | 서비스가 받는 헤더 | 대상 경로 |  
|--------|------|---------------|-------------------|----------|  
| 주인공(로그인) | 웹 앱 → Gateway → 서비스 | Bearer JWT(ES256). 인가자가 검증 후 `sub` 추출, 들어온 `X-Member-Id`는 버림 | `X-Member-Id` | funding 주인공용 14, share 5, member 1 |  
| 친구(로그인 없음) | 웹 앱 → Gateway → funding | 경로의 초대 토큰. 내 신고 조회 · 수정은 `X-Edit-Token` 추가. Gateway가 IP + 초대 토큰 단위 횟수 제한 | `X-Edit-Token`(해당 경로만) | `/api/v1/invitations/**` 7 |  
| 서비스 간 | member · share → funding (내부망) | `INTERNAL_TOKEN`(EXT-07) 공유값. `InternalTokenGuard` 상수 시간 비교 | `X-Internal-Token` | S1-a · S1-b · S2 |  
| 주기 작업 | 트리거(로컬은 스크립트) → 각 서비스 (내부망) | 위와 같은 내부 호출 토큰 | `X-Internal-Token` | `/internal/v1/**/jobs/*` 5개 |  
| 운영자 | 내부 절차 → funding (내부망) | 내부 호출 토큰 + 운영자 식별값(감사 기록용) | `X-Internal-Token`, `X-Operator-Id` | `pause` · `resume` |

- 내부 경로 `/internal/v1/**`는 Gateway를 거치지 않으며 외부에 공개하지 않음. 토큰 불일치 401 `INTERNAL_TOKEN_INVALID`  
- 주기 작업 경로 5개: funding `jobs/close-expired` · `jobs/purge-receivers` · `jobs/purge-expired`,  
  member `jobs/deletion-retry`, share `jobs/photo-cleanup`  
- 신고 수정 토큰 = HMAC(`EDIT_TOKEN_SECRET`, 신고 ID). 서버에 저장하지 않고 매번 다시 만들어 비교(재전송 시 같은 값)  
- 로컬 · 시험: 서비스 직접 호출 시 시험 코드가 `X-Member-Id` · `X-Internal-Token`을 직접 붙임(10-3 "로컬 시험")

---

## 3. 백킹서비스 요구사항

| 백킹서비스 | 종류 | 용도 | 사용 서비스 |  
|-----------|------|------|-----------|  
| 데이터베이스 | PostgreSQL 1개, 스키마 3개(서비스별 계정, 자기 스키마만) | 업무 데이터, 측정 기록(`activity_log`) | member · funding · share |  
| 캐시 | 없음 (v0.1 Redis 미도입, ADR-006) | 서비스 메모리 설정값 캐시만 | - |  
| MQ | 없음 (ADR-007) | 2.1 판정 | - |  
| 키 관리 | KMS (로컬 LocalStack 또는 가짜 구현) | 받을 곳 봉투 암호화 | funding |  
| 객체 저장소 | S3 사진 버킷 (로컬 LocalStack S3 또는 MinIO) | 처리된 사진 저장 · 삭제 | share |  
| 설정 저장소 | SSM Parameter Store (로컬 LocalStack SSM, share는 파일 구현) | funding 정책 한도, share 문구 | funding · share |  
| CDN 무효화 | CloudFront (로컬 가짜 구현, 호출 기록만) | 지운 사진 캐시 무효화 | share |  
| API Mock | Prism | 프론트 선행 개발, member · share의 funding 계약 대역 | 개발용 |

- DB 테이블(DDL 0001 기준): member `member` · `pending_deletion` / funding `funding` · `report` · `report_correction` ·  
  `receiver` · `activity_log` / share `photo` · `closing_card` · `activity_log`  
- 서비스 간 외래 키 없음(값만 보관). 마이그레이션은 Alembic(`op.execute` SQL 원문), 현 DDL = 버전 0001  
- 요청 횟수 제한(RL-01 ~ 04)은 WAF가 보관(배포 단계). 서비스 코드는 429를 만들지 않음

---

## 4. AI 서비스 범위

- **포함 여부: 제외 (AI SKIP)** — 2단계 검증 결과

| 단계 | 확인 대상 | 결과 |  
|------|----------|------|  
| 1. 파일 | `docs/design/ai-service-design.md` | 있음 (v1.0 이후 도입 시 설계 기준) |  
| 1. 파일 | `docs/design/api/ai-*-api.yaml` | 없음 (yaml은 member · funding · share 3개) |  
| 2. 내용 | AI 서비스 설계서 0장 | v0.1 AI 기능 0개, AI 서비스 0개, 외부 AI API 호출 0개 |  
| 2. 내용 | HL 9장 · ADR-011 · 14.1 | v0.1 AI 서비스 없음, `ai` 서비스 후보는 Phase 3 고도화(범위 밖) |  
| 2. 내용 | 교차 확인 | 논리 아키텍처 4.1 AI 0개, 외부 시퀀스 AI 호출 0건, 클래스 AI 0개, Redis DB 4 예약(미사용) |

- 엔드포인트: 없음. 설계서 3.1 확장 후보 3개(선물 정보 추출 · 나쁜 글 거르기)는 구현 금지  
- 사용 모델: 없음 (도입 시 후보는 설계서 2장, 범위 밖)  
- 주의: 추천 금액(FR-14) · 1인 부담 안내(FR-28)는 정해진 계산 규칙이며 AI가 아님 → `funding` 범위  
- 이후 건너뛸 단계: Step 1-2 AI 행위 계약, Phase 1 Step 5 AI 환경 구성, Phase 2 Step 3 AI 서비스 개발,  
  Phase 3 Step 2 백엔드-AI 연동. 개발 범위가 Phase 3까지 넓어지면 재판정  
- `GiftInfoExtractor` · `TextModerator` 포트와 어댑터는 만들지 않음(논리 아키텍처 4.3은 이름 예약만)

---

## 5. 프론트엔드 범위

- **프로토타입 경로(`{PROTOTYPE_DIR}`)**: `docs/plan/design/uiux/prototype-final` (하위 모든 파일 참조)  
  - 선택 근거: 후보 `prototype` · `prototype-v2` · `prototype-final` 중 이름에 `final` 포함(1순위) + README "팀 확정본, 개발 기준"  
  - 구성: `index.html` 1개(화면 19개, `data-screen="s00"` ~ `"s20"`) + 문서 3개. 로고 `../branding/wishmoa-logoA*_20261211.svg` 4종  
  - 화면 열 표기: 파일이 1개라 `index.html#sNN` 형식  
- `docs/design/frontend/` 설계서 없음. 이 장이 페이지 목록 · API 매핑 역할을 대신함  
- 화면 기준 우선순위 [통합 결정]: 프로토타입 최종본(화면 · 문구) → UIUX 7장 와이어프레임(프로토타입에 없는 화면 · 상태) →  
  HL 6.1.2 · 6.3.2 · 7.2.2.1(기술 · 정책) → `api/*.yaml`(연동)

### 5.1 프로토타입 화면 19개 (s06 · s12 없음)

- README · 정합성 검토의 "21개"는 번호 범위 표기이며 실제 화면은 19개 (`grep data-screen` 확인)  
  - s06 계좌번호 등록: s05 안 "송금 앱을 쓸 수 없어요" 전환(`id=recvAccount`)으로 합쳐짐 → 합친 상태로 구현 [통합 결정]  
  - s12 통장과 맞춰 보기: s11 끝난 상태(`id=myEnded`)의 읽기 전용 목록으로 축소(정합성 D-06) → D-01 확정으로 UIUX 12 · 12-1 기준 구현

| ID | 화면 | 대상 | 상태 변형 | 시연 전용(구현 제외) |  
|----|------|------|----------|-------------------|  
| s00 | 로그인 | 주인공 | 단일 | "친구가 보낸 링크로 왔어요" 버튼 |  
| s01 | 시작하기 | 주인공 | 단일 | - |  
| s02 | 선물 올리기 (1/7) | 주인공 | 사진 없음 · 있음, 필수 검사 오류 | 사진 상자 흉내 |  
| s03 | 목표 금액 (2/7) | 주인공 | 가격 미리 채움, 범위 밖 안내 | - |  
| s04 | 함께할 인원 (3/7) | 주인공 | 1 ~ 50명, 한 사람 몫 | - |  
| s05 | 받을 곳 (4/7) | 주인공 | 송금 앱 링크 / 계좌번호 전환, 링크 확인 체크 | "직접 열어 보기 (시연)" |  
| s07 | 모자랄 때 · 남을 때 (5/7) | 주인공 | 두 가지 모두 골라야 다음 | - |  
| s08 | 생일 · 마감 (6/7) | 주인공 | 생일 오늘 ~ 30일, 마감 기본 생일 전날 23:59 | - |  
| s09 | 마지막 확인 (7/7) | 주인공 | 6줄 요약 + 줄별 고치기, 기준 지키기 체크 | - |  
| s10 | 초대 알리기 | 주인공 | 단일 | "선물 카드 열기" 모형 |  
| s11 | 내 펀딩 | 주인공 | 진행 중(0명 · n명) / 끝남 | "(시연) 마감 시각이 지난 상태로 보기" |  
| s13 | 마무리 | 주인공 | 단일 ("다 받았어요" 뒤) | - |  
| s14 | 고마움 카드 | 주인공 | 인사 3개 선택 | - |  
| s15 | 초대 보기 | 친구 | 처음 / 이미 알림("내 신고 고치기") | 쇼핑몰 링크 토스트 |  
| s16 | 보탤 금액 | 친구 | 추천 칩 + 직접 쓰기, 0원 오류 | - |  
| s17 | 보내기 전 확인 | 친구 | 송금 앱 링크형 / 계좌번호형 | "복사했어요 (시연)" |  
| s18 | 보냈어요 알리기 | 친구 | 진행 중 / 끝난 뒤, 별명 · 금액 오류 | - |  
| s19 | 고마워요 | 친구 | 일반 / 목표를 다 채웠어요 | - |  
| s20 | 상태 안내 | 친구 | 다 모였어요 / 마감됐어요 | "wishmoa 알아보기" 이동 |

| 보조 창 | 뜨는 곳 | 내용 | UIUX 번호 |  
|--------|--------|------|----------|  
| `sheet-share` | s10 | 공유 직전 안내 | 10-1 |  
| `sheet-big` | s16 · s18 | 큰 금액 다시 확인 | 16-1 |  
| `sheet-done` | s11 | "다 받았어요" 확인 | 12-2 |  
| (프로토타입 없음) | s09 | 열 수 없음 안내(진행 중 1건 · 1년 1번) | 09-1, UIUX 기준 구현 |  
| `sheet-nav` | 전체 | 화면 목록 — 시연 전용, 구현 제외 | - |

### 5.2 페이지 목록

- 경로는 제안값(설계 미기재). 초대 토큰은 진입 직후 `history.replaceState`로 주소창에서 숨김(HL 7.2.2.1)  
- 스프린트 = 프론트 완료 시점. "M" = Prism Mock 연동, "실" = 실제 서비스 연동. 우선순위는 US 8장 기준

| # | 페이지 | 경로(제안) | 프로토타입 화면 | 우선순위 | 스프린트 |  
|---|-------|-----------|---------------|:------:|:------:|  
| 1 | LoginPage | `/` | `index.html#s00` | Must | 1 실 |  
| 2 | KakaoCallbackPage | `/auth/kakao/callback` | 없음 (화면 없는 처리 경로, member 명세 예시) | Must | 1 실 |  
| 3 | StartPage | `/start` | `#s01` | Must | 1 M / 2 실 |  
| 4 | GiftStepPage | `/new/gift` | `#s02` | Must | 1 M / 2 실 |  
| 5 | TargetStepPage | `/new/target` | `#s03` | Must | 1 M / 2 실 |  
| 6 | PeopleStepPage | `/new/people` | `#s04` | Must | 1 M / 2 실 |  
| 7 | ReceiverStepPage | `/new/receiver` | `#s05` (UIUX 06 흡수) | Must | 1 M / 2 실 |  
| 8 | RulesStepPage | `/new/rules` | `#s07` | Must | 1 M / 2 실 |  
| 9 | DeadlineStepPage | `/new/deadline` | `#s08` | Must | 1 M / 2 실 |  
| 10 | ReviewStepPage | `/new/review` | `#s09` (+ UIUX 09-1) | Must | 2 실 |  
| 11 | InvitePage | `/funding/invite` | `#s10` + `sheet-share` | Must | 3 실 |  
| 12 | MyFundingPage | `/funding` | `#s11` + `sheet-done` | Must | 2 진행 중 / 4 끝남 |  
| 13 | ClosedPage | `/funding/closed` | `#s13` | Must | 4 실 |  
| 14 | ThanksCardPage | `/funding/card` | `#s14` | Must | 4 실 |  
| 15 | InvitationPage | `/i/:inviteToken` | `#s15` | Must | 2 M / 3 실 |  
| 16 | AmountPage | `/invite/amount` | `#s16` + `sheet-big` | Must | 2 M / 3 실 |  
| 17 | BeforeSendPage | `/invite/send` | `#s17` | Must | 2 M / 3 실 |  
| 18 | ReportPage | `/invite/report` | `#s18` | Must | 2 M / 3 실 |  
| 19 | ThankYouPage | `/invite/thanks` | `#s19` | Must | 3 실 |  
| 20 | StatusPage | `/invite/status` | `#s20` (+ UIUX 20-C · D · E 상태) | Must | 3 실 |

- 페이지 20개 = 프로토타입 화면 매핑 19개 + 화면 없는 처리 경로 1개(2번)  
- D-01 확정(2026-12-11)에 따른 추가: 정정 화면(UIUX 12 · 12-1, MyFundingPage 끝남 상태 안 또는 `/funding/reports`),  
  초대 문구 고르기(UIUX 10, InvitePage 안), 마무리 카드 영역(UIUX 20-A · B, StatusPage 안). 새 페이지가 아니라  
  기존 페이지 안 부품으로 넣어 페이지 수는 20개 유지  
- 공통(페이지 아님): ApiClient(오류 `code` → 안내 문구), AuthGuard, 토스트, SheetDialog, 위쪽 막대, 하단 안내줄,  
  금액 · 날짜 서식, 수집기 판별 함수(HL 6.3.1 프론트 시험 대상, CloudFront Function 탑재는 배포 단계)

### 5.3 페이지별 주요 기능 · 연동 API

| # | 주요 기능 | 연동 API (operationId) |  
|---|----------|---------------------|  
| 1 | 카카오 인가 이동(`Kakao.Auth.authorize`), `state` 발급 | (SDK 이동만) |  
| 2 | `code` · `state` 대조, JWT 저장, `nextRoute` 분기, 동의 거절 처리 | `loginWithKakao` |  
| 3 | 소개 3단계, "선물 올리러 가기"에서 초안 만들기 | `createFunding` |  
| 4 | 사진(브라우저 축소 · 업로드) · 이름 · 가격 · 쇼핑몰 주소, 사진/주소 중 하나 필수 | `uploadPhoto`, `updateGift`, `getOwnerFunding` |  
| 5 | 가격으로 목표 미리 채움, 범위 검사(서버 422가 최종) | `updateTarget` |  
| 6 | 인원 1 ~ 50 스테퍼, 한 사람 몫 표시 | `getBurdenEstimate` |  
| 7 | 링크형 / 계좌형 전환, 링크 직접 열어 보기 · 확인 체크, 은행 · 번호 · 이름 | `saveReceiver` |  
| 8 | 모자랄 때 · 남을 때 기준 2가지 | `updateRules` |  
| 9 | 생일 · 마감 고르기, 기본 마감값 | `updateDeadline` |  
| 10 | 6줄 요약 · 줄별 고치기, 기준 지키기 체크, 열 수 없음 창(09-1) | `getOwnerFunding`, `openFunding` |  
| 11 | 공유 카드 미리보기, 카카오톡 보내기, 링크 복사, 공유 직전 안내, 문구 고르기(D-01) | `listInviteMessages`, `recordShareEvent` |  
| 12 | 진행 중: 합계 · 별명 · % · 기준 | `getOwnerFunding` |  
| 12 | 끝남: 결과 기준 · 별명별 금액, 다 받았어요 | `listFundingReports`, `confirmReceipt` |  
| 12 | 끝남: 정정 · 입금 더하기(D-01) | `createReportCorrection`, `createManualDeposit` |  
| 13 | 마무리 안내(합계 · 인원 · 결과 기준, 계좌 정보 지움) | `getOwnerFunding` |  
| 14 | 인사 3개 선택, 카드 미리보기, 단톡방 공유 | `listClosingCardPhrases`, `saveClosingCard`, `recordShareEvent` |  
| 15 | 선물 · 별명 · 마감 · 기준 한 줄, 이미 알린 경우 "내 신고 고치기" | `getInvitationSummary`, `getMyReport` |  
| 15 | 문의 · 신고 안내줄 열람 기록(D-03) | `recordInvitationEvent` |  
| 16 | 추천 칩 · 직접 쓰기, `needsConfirm`이면 큰 금액 창 | `checkContributionAmount` |  
| 17 | 고른 방법만 표시(송금 앱 버튼 또는 계좌 복사) | `getInvitationReceiver` |  
| 18 | 별명 · 금액 입력, 신고 · 같은 친구 수정(3회), 끝난 뒤 안내 | `createReport`, `updateMyReport`, `getMyReport` |  
| 19 | 감사 화면, 응답 `closed: true`면 "목표를 다 채웠어요" | (`createReport` · `updateMyReport` 응답) |  
| 20 | 다 모였어요 · 마감됐어요 · 볼 수 없음 · 찾을 수 없음 · 인원 다 참 | `getInvitationSummary` 상태 · 오류 코드 |  
| 20 | 마무리 카드 영역(D-01) | `getClosingCardByInvitation` |

- 페이지 12의 % 등 금액 정보는 주인공 화면만. 모든 응답 `Cache-Control: no-store`  
- 친구 경로 404 `FUNDING_UNAVAILABLE`은 없는 펀딩과 같은 안내(작성 중 · 멈춤 · 정리됨 구분 없음)

### 5.4 API 매핑 커버리지

- 앱이 부르는 공개 API 29개(공개 30개 - 수집기용 `getInvitationPreview` 1개) 기준

| 구분 | 개수 | 목록 · 처리 |  
|------|:---:|-----------|  
| 프로토타입 화면에 매핑 | 23 | 5.3 표의 나머지 API (29 - 4 - 1 - 1) |  
| UIUX 기준 화면으로 매핑 (프로토타입 없음) | 4 | `listInviteMessages` 외 3개 (아래) → D-01 |  
| 화면 설계 없음 | 1 | `withdrawMember` → D-02 |  
| 범위 제외 | 1 | `putOwnerContribution` (FUND-080, S5) |  
| 프론트 비대상 | 1 + 12 | `getInvitationPreview`(수집기가 호출), 내부 API 12개 |

- UIUX 기준 4개: `listInviteMessages` · `createReportCorrection` · `createManualDeposit` · `getClosingCardByInvitation`

### 5.5 프로토타입 ↔ API 불일치 처리 [통합 결정]

| # | 화면 | 불일치 | 처리 | 근거 |  
|---|------|--------|------|------|  
| A1 | s04 | 친구용 추천 금액 미리 보기(주인공 API에 없음) | 숫자 없이 "추천 금액 버튼으로만 보여요"만, FR-14 복제 금지 | UIUX 7.4, FR-14 |  
| A2 | s05 | 은행 목록 출처 미기재 | 정적 상수(은행명 + `bankCode` 3자리) | API가 `bankCode`만 받음 |  
| A3 | s15 · s20 | 문의 · 신고 주소, 처리방침 링크 값 "주소 미정" | 빌드 시점 설정값으로 분리, 값은 D-07 | NFR-SYS-040 |  
| A4 | s16 · s18 | "목표 금액 초과 불가"를 화면이 판단 | 1원 이상 · 공통 상한만 검사, 확인 창은 `needsConfirm`만 | D2 ~ D4, ADR-017 |  
| A5 | s15 ~ s20 | 친구 화면 %, 축하 인원 | 표시하지 않음 | D6, 정합성 D-01 |  
| A6 | s00 · s05 · s11 · s02 · s17 | 시연 흉내 | 구현 제외. s05 "직접 열어 보기"는 실제 링크 열기(`location.href`)로 교체 | README |

### 5.6 상태 · 저장소 · 화면 규칙

| 항목 | 구현 | 근거 |  
|------|------|------|  
| 상태 | 서버 상태 TanStack Query, 화면 상태 React 기본. 전역 상태 라이브러리 없음 | HL 6.1.2 |  
| 정책 값 | 상수 1곳(즉시 안내용) + 서버 422 `code`가 최종 기준 | API 오류 표준 |  
| 임시 저장 | 단계별 저장(PATCH)한 값은 서버 초안이 기준. localStorage는 아직 저장 안 한 선물 단계 글자 + `photoKey`만 24시간 [통합 결정] | HL 6.1.2 저장소 표 |  
| 그 밖의 저장 | localStorage: JWT 7일, 친구 신고 ID · 수정 토큰 · 진행 단계(30일) / `state`는 sessionStorage | HL 6.1.2 |  
| 저장 금지 | 받을 곳(계좌 · 링크), 금액 합계, 친구 목록. `pagehide`에서 메모리 값도 지움 | NFR-09 |  
| 송금 앱 다녀오기 | `location.href` 이동(`window.open` 금지), `visibilitychange` · `pageshow`로 재조회 | HL 6.1.2 |  
| 사진 | 브라우저에서 긴 변 2048px JPEG로 줄여 전송, 서버가 1280px · 품질 85로 다시 저장(2단계 축소 정상) | HL 6.1.2, share 명세 |  
| 스타일 | 프로토타입 색 · 글꼴 · 라운드를 CSS 변수로 이식, Tailwind는 빌드 시점만(CDN 금지) [통합 결정] | HL 6.1.2 |  
| 외부 자원 | 프로토타입 CDN 4종(Tailwind · jsdelivr · Google Fonts · iconify) 제거, 글꼴 · 아이콘 자체 포함 | CSP(HL 7.2.2.1) |  
| 이동 | 한 파일 해시 이동 → React Router 경로 이동 + `replaceState` | HL 7.2.2.1 |  
| 카카오 키 미설정 기간 | 로그인 이후 화면은 개발 프록시에서 개발용 토큰으로 진행, 공유는 링크 복사 · 기본 공유 창 | external-integrations EXT-02 |

### 5.7 정책 반영 (담당자 지시 · review D2 ~ D7)

| 항목 | 프론트 반영 | 백엔드 반영 (8.1 정책 반영 목록) |  
|------|-----------|-------------------------------|  
| 친구 화면 선물 가격 · 목표 · 남은 금액 미노출 | s15 ~ s20 글자에 금액 숫자 없음 시험 | 친구용 스키마에 필드 없음(현행) |  
| D6 친구용 모인 % 제거 | 표시 안 함, 타입은 수정된 명세 기준(D-04) | C1 ~ C5 |  
| D2 한 사람 상한 = 공통 상한 | 422 `INVALID_AMOUNT` 문구가 목표를 암시하지 않게 | C6 |  
| D3 남은 금액 초과 미리 안내 제거 | 목표 초과 문구 없음, 신고 응답 `closed: true`이면 종료 안내 | C7 |  
| D4 확인 금액 10만 원 | `needsConfirm`일 때만 `sheet-big` | C8 (설정값) |  
| D5 친구 신고 수정 3회 | 409 `EDIT_LIMIT_REACHED` 안내(문구 설계 미기재, 도그냥 확인) | C9 |

---

## 6. 개발 순서 (Phase별)

- 스프린트 기간: HL 14.1은 전부 "2027-01", US 9장은 스프린트 1개 = 2주 가정. 일 단위 일정은 설계 미기재  
- 원칙: 호출받는 서비스(`funding`)를 먼저 도메인까지 만들고, 호출하는 서비스(member · share)와 프론트는  
  포트 가짜 구현 · Prism Mock으로 먼저 개발한 뒤 실연동으로 바꿈

### Phase 1: 환경 구성

- 백엔드  
  - 서비스 3개 골격: `package-structure.md` 3장 5계층, `run_api.py`, `pyproject.toml`(PEP 621, pip), 공통 규약 복제(10-1)  
  - 서비스별 `GET /health`(내부, 상세 없음, HL 10.1.2 · 12.2.2), API 수에는 넣지 않음  
  - 정적 점검 · 시험 틀: ruff · mypy(domain · application 엄격) · import-linter · pytest-cov · testcontainers,  
    `test_common_contract.py` 3개 서비스 동일 파일 검사, application · domain의 외부 기술 import 0건 점검  
  - JWT 인가자 검증 함수 + 로컬 개발 프록시(10-3), ES256 키 쌍은 로컬에서 직접 생성  
- 프론트엔드  
  - Vite + React 19 + TypeScript(`web/`), React Router, TanStack Query, 화면별 `React.lazy` 분할  
  - 디자인 토큰 CSS 변수 이식(로지 코랄 #F4978E, 페이퍼 #FFF7F5, 차콜 #34312E, 딥로즈 #9E4A43), 로고 SVG 4종  
  - 글꼴(Pretendard · Plus Jakarta Sans) · 아이콘 자체 포함, ApiClient(`VITE_API_BASE_URL`, 오류 `code` 매핑, 401 처리),  
    명세 기반 타입 생성(도구는 Step 2에서 정함)  
  - 품질 틀: ESLint(`jsx-a11y`), Vitest + Testing Library, Playwright(모바일 크기), axe, 첫 JS 150KB(gzip) 검사  
- AI: SKIP  
- 백킹서비스: docker-compose로 PostgreSQL(18, 불가 시 17) + 스키마 3개 · 서비스별 계정 · DDL 0001,  
  LocalStack(KMS · S3 · SSM), Prism Mock(명세 3개). CDN 무효화 · 카카오는 가짜 구현

### Phase 2: API 계약 기반 병렬 개발

| 순서 | 백엔드 | 선행 조건 |  
|:---:|-------|----------|  
| S1 | member 로그인(funding은 Prism · 가짜), 인가자 검증 함수 | 카카오 키 없으면 `KakaoAuthPort` 가짜 |  
| S2 | funding 주인공용 · 수취정보 · 공개 요약 · 마감 종료 · 탈퇴 삭제, share `uploadPhoto` | LocalStack KMS, 정책값 시드 |  
| S3 | funding 참여(친구용 7개, 동시성 · ADR-017), share 초대 문구 · 공유 기록 · 미리보기 | funding 열기 · 공개 요약(S2) |  
| S4 | funding 정정 · 다 받았어요 · 삭제 작업 · 멈춤(D-03), member 탈퇴 · 재요청 | funding 정정 대상 신고 |  
| S4 | share 마무리 카드 · 사진 정리 | funding 공개 요약 · `photo-key-status` |

| 순서 | 프론트엔드 (5.2 페이지 번호) |  
|:---:|----------------------------|  
| S1 | 공통 부품 → 1 · 2(member 실연동) → 3 ~ 9(Mock) |  
| S2 | 10 → 3 ~ 9 실연동 → 12(진행 중) → 15 ~ 18(Mock) |  
| S3 | 11(공유 · 문구) → 15 ~ 18 실연동 → 19 · 20 |  
| S4 | 12(끝남 · 정정) → 13 → 14 → 탈퇴 진입점(D-02) |

- 병렬 가능: S1 member ↔ S2 funding 도메인 선행 개발, S3 funding 참여 ↔ share 미리보기, S4 funding 정정 ↔ share 카드  
- 백엔드 서비스별 절차: domain → application(DTO · 포트 · 서비스) → infrastructure → presentation → bootstrap,  
  시험 먼저(파이썬 Layered 가이드 §5.8)  
- 프론트 선후 규칙: 페이지 4는 `createFunding` 초안에 의존, 10은 앞 6단계 저장 뒤, 친구 5페이지는 15가 토큰 · 상태를 정한 뒤  
- AI: SKIP

### Phase 3: 통합 연동

- 백엔드 간: member ↔ funding(S1-a · S1-b · 삭제 대기 재요청), share ↔ funding(S2 3종) 실제 연결.  
  내부 호출 2회 같은 결과, 내부 토큰 불일치 → 401 `INTERNAL_TOKEN_INVALID`  
- 프론트 실연동 점검 시점: S1 말 로그인 → JWT → 보호 경로 1건 / S2 말 열기 흐름 전체 / S3 말 친구 흐름 + `/i/*` 수집기 판별 함수 /  
  S4 말 사진 · 마무리 카드 · 다 받았어요 후 받을 곳 삭제 반영  
- 백엔드-AI 연동: 해당 없음

### Phase 4: 테스트 및 QA

- 백엔드(HL 6.3.1): 단위(가짜 포트) → 통합(testcontainers, 동시 신고 50 스레드, 마감 경계, `SKIP LOCKED`) →  
  계약(명세 응답 · `no-store` · 친구용 금지 필드)  
- 필수 시험: 동시 신고 경합 7가지(HL 12.4.2), 로그 마스킹, 목표 금액 역산(HL 12.4.4, 200건 표본 확신 0건), 사진 압축 폭탄 거부,  
  수집기 판별 사람 UA 오판 0건  
- 프론트: Vitest(금액 · 날짜 검사, 오류 코드 → 문구, 친구 화면 금액 미노출), Playwright 흐름 F1 ~ F10(HL 5.1.2 표),  
  프로토타입 시연 검증 TC-01 ~ TC-09 실 앱 이식, axe + VoiceOver · TalkBack 수동(스프린트 4)  
- 브라우저: 카카오톡 안 브라우저, 안드로이드 · 아이폰 최근 2개 버전(NFR-20), `100dvh` · 안전 영역  
- 시나리오: 9장 표

---

## 7. 아키텍처 결정사항 (ADR 요약)

| 결정 | 선택지 | 결정 사유 | 영향 범위 |  
|------|--------|----------|----------|  
| ADR-001 서비스 3개 | 3개 / 펀딩 · 참여 분리 | 합계 · 종료 단일 트랜잭션, 분산 트랜잭션 회피 | 전 서비스 |  
| ADR-002 · 019 실행 | 동기 `def` + psycopg_pool, ORM 없음 / SQLAlchemy | 행 잠금 · `SKIP LOCKED`를 SQL로, HL 우선 | 백엔드 3개 |  
| ADR-005 DB | RDS PostgreSQL 1개 · 스키마 3개 / 서비스별 인스턴스 | 비용 우선, 서비스별 계정으로 격리 | 백엔드 3개 |  
| ADR-006 · 007 Redis · MQ | 없음 / 도입 | 공유 상태가 카운터뿐(WAF), 주기 작업은 멱등 내부 호출 | 백킹서비스 |  
| ADR-008 받을 곳 암호화 | KMS 봉투 암호화 / 앱 고정 키 | DB 유출만으로 복호화 불가(NFR-09) | funding |  
| ADR-009 웹 앱 | React SPA + 미리보기는 share / Next.js SSR | 정적 제공, SSR 서버 불필요 | 프론트, share |  
| ADR-015 JWT 서명 | ES256 / HS256 | 인가자가 서명 권한을 갖지 않음. 데브-백 확정 위임 사항을 이 문서에서 확정 | member, 인가자 |  
| ADR-017 역산 방지 | D2 ~ D5 확정안 + D6 친구용 % 제거 | 422 · 확인 창 · % 가 목표 판별기가 되지 않게 | funding, 프론트 |  
| [통합] 로컬 진입 | 로컬 개발 프록시가 JWT 검증 후 `X-Member-Id` 주입 / 서비스가 직접 검증 | 서비스 코드는 운영과 같게 헤더만 신뢰. EXT-09 테스트 대체 수단 | 인가자, 프론트 |  
| [통합] 로컬 포트 | 8081 · 8082 · 8083 + 프록시 8080 | 명세 `servers` 기준 | 전 서비스 |  
| [통합] 로컬 AWS 대체 | LocalStack + CDN 가짜 / 파일 구현 추가 | 설계 클래스(`ConfigStorePolicyConfig` 등) 그대로 사용 | funding, share |  
| [통합] 스프린트 기준 | HL 14.1 / US 9장 | 호출받는 funding 선행 필요. 범위 증감 없음 | 전 영역 |  
| [통합] 화면 기준 | 프로토타입 → UIUX 7장 | 프로토타입 없는 Must 화면은 UIUX 와이어프레임 사용(D-01) | 프론트 |  
| [통합] 내부 호출 인증 | 공유 내부 호출 토큰 + 내부망 / 서비스별 mTLS · 서명 | 호출 3종 · 주기 작업 5개 규모에 맞춤. Gateway 미경유(2.3) | 전 서비스 |  
| [아키 판단] 신고 수정 토큰 | HMAC(비밀키, 신고 ID) 무상태 / DB 저장 토큰 | 응답 유실 후 재전송에도 같은 값, 저장 · 유출 대상 없음 | funding, 프론트 |  
| [통합] 호출 방향 | funding은 호출만 받음 / funding → share 정리 호출 | 순환 없음, 정리는 share · member 주기 작업이 조회해 처리(2장) | 전 서비스 |

---

## 8. 서비스별 입력 파일 매핑

| 서비스 | API 명세 | DB 설계 | 패키지 구조 | 행위 계약 테스트 |  
|--------|---------|---------|-----------|----------------|  
| member | `api/member-api.yaml` | `member.md` · `member-schema.md` | #4.1 | `test/design-contract/member/` |  
| funding | `api/funding-api.yaml` | `funding.md` · `funding-schema.md` | #4.2 | `test/design-contract/funding/` |  
| share | `api/share-api.yaml` | `share.md` · `share-schema.md` | #4.3 | `test/design-contract/share/` |  
| 웹 앱 | 위 3개 중 공개 API | - | 5장 | Step 1-2에서 정함 |

- 경로는 `docs/design/` 기준, DB 설계 열은 `database/` 아래, 패키지 구조 열은 `class/package-structure.md` 절 번호  
- funding 명세는 D-04 설계 변경(2026-12-11, 8.2) 반영본  
- 행위 계약 테스트 폴더는 다음 Step 1-2(행위 계약 생성)가 만듦(npd 규약 경로)  
- 서비스별 추가 입력  
  - 클래스: `class/{service}.puml`(상세), `{service}-simple.puml`(요약), 공통 규약 `class/common-base.puml`  
  - 내부 시퀀스: member 3개(카카오로그인 · 회원탈퇴 · 탈퇴삭제재요청)  
  - 내부 시퀀스: funding 17개(펀딩열기 · 선물정보저장 · 받을곳저장 · 받을곳조회 · 보냈어요신고 · 신고수정 · 친구용요약조회 ·  
    주인공화면조회 · 주인공몫채우기(제외) · 처리기준마감저장 · 정정 · 다받았어요 · 펀딩멈춤 · 마감일괄종료 · 보관기한정리 ·  
    탈퇴삭제 · 공개요약조회)  
  - 내부 시퀀스: share 6개(공유기록저장 · 초대미리보기응답 · 사진올리기 · 마무리카드저장 · 마무리카드조회 · 사진정리)  
  - 외부 시퀀스: `sequence/outer/01 ~ 10`, 추적표 `sequence/api-sequence-traceability.md`  
  - 외부 연동 `external-integrations.md` 3장, 정책 review 5장, 시험 기준 HL 12.4

### 8.1 정책 반영 목록 (D2 ~ D7, 데브-백 작성 · 아키 검증)

- 현재 `api/funding-api.yaml`(ADR-017 반영)은 D2 · D4 · D5를 이미 담고, D3은 "남은 금액 초과 안내 없음"으로 반영됨.  
  D6(친구용 %)은 D-04 확정(가: 명세 먼저 수정)에 따라 2026-12-11 설계에 반영함(8.2). 이제 명세와 개발 사이 차이 없음

| # | 결정 | 변경 전 명세 | 변경 후 (명세 · 개발 동일) | 영향 위치 |  
|---|------|----------|-------------|----------|  
| C1 | D6 | `InvitationSummaryResponse.progressPercent` 필수 | 친구용 요약에서 제거(명세 반영) | `getInvitationSummary` |  
| C2 | D6 | `ReportCreateResponse.progressPercent` 필수 | 제거(`reportId` · `editToken` · `cheerCount` · `closed`) | 신고 |  
| C3 | D6 | `ReportUpdateResponse.progressPercent` 필수 | 제거. 남는 필드 `reportId` · `closed` | `updateMyReport` |  
| C4 | D6 | 요약 조회 선택 헤더 `X-Report-Id` · `X-Edit-Token` | 명세에서 삭제(용도 소멸), 보내도 무시 | 요약 조회 |  
| C5 | D6 | 친구용 합계 규칙 `friend_progress_step`(처음 신고 금액 · 20 단위) | 클래스에서 삭제(FR-27 승인 시 재설계), DB 컬럼 유지 | `funding_rules` |  
| C6 | D2 | 목표 한도 = 한 사람 상한(`target_max_amount`, 시범 100만 원) | 변경 없음. 422는 1원 미만 · 공통 상한 초과만 | 금액 확인 · 신고 |  
| C7 | D3 | amount-check 응답 `needsConfirm` 한 비트 | 변경 없음 | `checkContributionAmount` |  
| C8 | D4 | `confirm_floor_amount` 10만 원, 목표 50% 초과 또는 하루 150회 초과면 true | 변경 없음(설정값) | `check_amount` |  
| C9 | D5 | 신고 1건당 수정 3회, 넘으면 409 `EDIT_LIMIT_REACHED` | 변경 없음(`report.edit_count`) | `check_edit_count` |

- 주인공 응답(`FundingOwnerResponse` · `FundingReportListResponse` · `CorrectionResponse` · `ManualDepositResponse`)의  
  `progressPercent`는 정확한 값으로 유지. `OwnerContributionResponse`는 범위 제외 API  
- 422 검증 순서 고정: `VALIDATION_FAILED`(형식) → `INVALID_AMOUNT`(1원 미만 · 공통 상한) → `NICKNAME_REQUIRED`.  
  응답이 목표 금액에 따라 달라지지 않음  
- UFR-JOIN-020 인수 조건은 "주인공 화면 %, 친구 쪽 % 없음"으로 시험함(TC-14)

### 8.2 설계 변경 기록 (D-04 가, 2026-12-11 아키)

- 사유: FR-27 미승인에 따른 친구용 % 제거(review D6 · D7, 담당자 결정). D-05에 따라 `cheerCount`는 유지  
- 제거한 응답 스키마 필드: `InvitationSummaryResponse.progressPercent`, `ReportCreateResponse.progressPercent`,  
  `ReportUpdateResponse.progressPercent` (각 `required`에서도 제거). 주인공용 5개 스키마의 `progressPercent`는 유지  
- 함께 제거: 요약 조회 선택 헤더 파라미터 `OptionalReportIdHeader`(`X-Report-Id`) · `OptionalEditToken`(`X-Edit-Token`),  
  클래스 `friend_progress_step`, `ReportTotals.friend_first_total` · `friend_view_total`, 요약 조회의 신고 ID · 토큰 인자

| 파일 (`docs/design/` 기준) | 바뀐 내용 |  
|---------------------------|----------|  
| `api/funding-api.yaml` | 위 3개 스키마 필드 · 헤더 파라미터 2개 삭제, 설명문 정리, 근거 수준 절에 변경 이력 한 줄 |  
| `sequence/inner/funding-친구용요약조회.puml` | 선택 헤더 · 토큰 확인 · 친구용 합계 단계 삭제, 축하 인원 조회로 대체, 응답에서 % 삭제 |  
| `sequence/inner/funding-보냈어요신고.puml` | 신고 뒤 친구용 % 계산 단계 삭제, 201 · 200 응답에서 % 삭제 |  
| `sequence/inner/funding-신고수정.puml` | 수정 뒤 친구용 % 계산 단계 삭제, 200 응답 `{reportId, closed}` |  
| `sequence/outer/05-보태기보냈어요.puml` | 요약 · 신고 · 수정 응답에서 % 삭제, 안내 노트 갱신 |  
| `sequence/outer/06-모으기끝내기.puml` | 종료 뒤 친구 요약 응답에서 % 삭제(주인공 응답은 유지) |  
| `class/funding.puml` | 친구용 DTO 3개 · `InvitationView`의 `progress_percent` 삭제, 위 메서드 · 인자 삭제, 노트에 변경 이력 |

| 검증 | 결과 |  
|------|------|  
| `npx -y @apidevtools/swagger-cli validate docs/design/api/funding-api.yaml` | `funding-api.yaml is valid` |  
| PlantUML 문법(`check-plantuml.sh`, 설계 때와 같은 Docker 방식) | 6개 파일 모두 "PlantUML syntax is valid", 종료 코드 0 |  
| 잔여 참조 검색 | 고친 파일의 친구용 경로에 `progressPercent` · `X-Report-Id` · `friend_progress_step` 0건 |

- puml 파일에는 변경 이력 절이 없어 이력 줄은 yaml(근거 수준 절)과 class 노트에만 넣음  
- 고치지 않은 문서(지시 범위 밖, 옛 친구용 % 규칙 서술이 남음): HL 12.4.4 · 13.2.5, `database/funding.md` ·  
  `funding-schema.md` · `funding-erd.puml`(`first_amount` 용도 설명), `sequence/api-sequence-traceability.md` 9.3.  
  개발 기준은 이 문서와 수정된 yaml · 시퀀스 · 클래스임. 위 문서 정리는 별도 지시 시 반영

---

## 9. 테스트 시나리오 (유저스토리 기반)

- 범위: US 8장 꼭 필요(Must) UFR 27개 전부 + 비기능 스토리 8개 + D-03 확정 포함분  
- 시퀀스 약어: `o/NN` = outer, `i/m-` · `i/f-` · `i/s-` = inner `member-` · `funding-` · `share-`

| TC-ID | 유저스토리 | 시나리오 | 검증 포인트 | 시퀀스 |  
|-------|-----------|---------|-----------|-------|  
| TC-01 | UFR-MEM-010 | 카카오 인가 코드로 로그인 | JWT 7일, 닉네임만 저장, 동의 거절 400 | i/m-카카오로그인, o/01 |  
| TC-02 | UFR-MEM-020 | 진행 중 펀딩 있는 주인공 로그인 | `FUNDING_HOME`, S1-a 실패면 `GIFT_CREATE`로 성공 | i/m-카카오로그인, o/01 |  
| TC-03 | UFR-FUND-010 | 초안 → 사진 · 이름 · 가격 · 주소 저장 | 사진/주소 중 하나 필수, 회원당 초안 1건(200) | i/f-선물정보저장, o/02 |  
| TC-04 | UFR-FUND-020 | 목표 금액 저장 | 5만 ~ 100만 원 밖이면 422 `TARGET_OUT_OF_RANGE` | i/f-선물정보저장, o/02 |  
| TC-05 | UFR-FUND-030 | 인원 바꿔 1인 예상액 보기 | 1 ~ 50명, 천 원 단위, 친구 화면 · 카드에 없음 | i/f-선물정보저장, o/02 |  
| TC-06 | UFR-RECV-010 | 송금 앱 링크 저장 | 암호문만 저장, 가린 값 표시, 422 `INVALID_LINK` | i/f-받을곳저장, o/03 |  
| TC-07 | UFR-RECV-020 | s05 안 계좌번호로 전환 저장 | 422 `INVALID_ACCOUNT`, 친구 조회에 은행 · 번호 · 이름 | i/f-받을곳저장, o/03 |  
| TC-08 | UFR-FUND-050 | 모자랄 때 · 남을 때 기준 저장 | 두 가지 필수, 친구 화면 기준 한 줄 | i/f-처리기준마감저장, o/03 |  
| TC-09 | UFR-FUND-060 | 생일 · 마감 저장 | `BIRTHDAY_*` · `DEADLINE_*` 4종 422 | i/f-처리기준마감저장, o/03 |  
| TC-10 | UFR-FUND-070 | 마지막 확인 후 열기 | 422 `MISSING_ITEMS` 등, 409 한도 → 09-1 창 | i/f-펀딩열기, o/03 |  
| TC-11 | UFR-SHAR-010 | 초대 문구 목록에서 고르기 | 설정 저장소 문구 반환, 화면은 D-01 | o/04 |  
| TC-12 | UFR-SHAR-020 | 공유 · 링크 복사, 수집기 요청 | 공유 기록 `INVITE`, 미리보기에 금액 없음 | i/s-공유기록저장, o/04 |  
| TC-13 | UFR-JOIN-010 | 가입 없이 초대 링크 열기 | 토큰 숨김, 선물 · 별명 · 마감 · 기준만, 404 같은 안내 | i/f-친구용요약조회, o/05 |  
| TC-14 | UFR-JOIN-020 | 모인 정도 보기 | 주인공 화면 정확한 %, 친구 응답 · 화면 % 없음(D6) | i/f-주인공화면조회 |  
| TC-15 | UFR-JOIN-030 | 추천 금액 3개 보기 | 1인 예상액 1/4 · 1/2 · 1배, 1만 원 단위, 미리 선택 없음 | i/f-친구용요약조회 |  
| TC-16 | UFR-JOIN-040 | 보탤 금액 정하기 | `needsConfirm`이면 확인 창, 422가 목표와 무관(C6) | i/f-친구용요약조회 |  
| TC-17 | UFR-JOIN-050 | 송금 앱으로 보내기 | 진행 중에만 복호화, `location.href`, 인원 다 참 → 20-E | i/f-받을곳조회, o/05 |  
| TC-18 | UFR-JOIN-060 | "보냈어요" 신고 | 신고 ID · 수정 토큰, 합계 반영, 응답에 % 없음 | i/f-보냈어요신고, o/05 |  
| TC-19 | UFR-JOIN-070 | 송금 앱 다녀와 이어서 신고 | localStorage 진행 단계 복원, `pageshow` 재조회 | i/f-신고수정, o/05 |  
| TC-20 | UFR-JOIN-090 | 신고 · 수정 · 정정 후 합계 | 동시 50건 합계 = 금액 합, 행 수 = 성공 수 | i/f-보냈어요신고 |  
| TC-21 | UFR-FUND-100 | 신고로 목표 도달 | 같은 트랜잭션 `CLOSED_GOAL`, `closed: true`, 이후 막힘 | i/f-보냈어요신고, o/06 |  
| TC-22 | UFR-FUND-110 | 마감 시각 지남 | 주기 작업 `CLOSED_DEADLINE`, 재기동 따라잡기, 멱등 | i/f-마감일괄종료, o/06 |  
| TC-23 | UFR-JOIN-110 | 이름별 목록에서 고치기 · 확인 안 됨 | 기간 밖 `CORRECTION_CLOSED`, 합계 재계산 | i/f-정정, o/07 |  
| TC-24 | UFR-JOIN-120 | 신고 없는 입금 더하기 | 합계 반영, 정정 건수 · 비율 기록 | i/f-정정, o/07 |  
| TC-25 | UFR-FUND-120 | "다 받았어요" 확인 | 받을 곳 즉시 삭제, 이후 정정 불가 | i/f-다받았어요, o/08 |  
| TC-26 | UFR-RECV-030 | 삭제 기한 지난 받을 곳 | 주기 작업이 삭제, 친구 조회 불가 | i/f-보관기한정리, o/08 |  
| TC-27 | UFR-SHAR-050 | 마무리 카드 저장 · 공유 | 친구 링크에 카드(D-01), 공개 요약 실패 503 | i/s-마무리카드저장, o/09 |  
| TC-28 | NFR-SYS-080 | 로컬 · CI 시작 준비 | `/health` 3개, 마이그레이션 0001 2회 실행 성공 | - |  
| TC-29 | NFR-SYS-030 | 측정 기록 | 개인 정보 · 링크 · 토큰 없음, 금액은 비율만, 이탈은 D-06 | i/f-선물정보저장 |  
| TC-30 | NFR-SYS-010 | 장애 주입 · 복구 | HL 12.4.3, 내부 호출 2초 · Retry 1회 | o/10 |  
| TC-31 | NFR-SYS-020 | 몰려도 버티기 | k6 스크립트(HL 12.4.1, 실행 환경은 배포 단계) | o/05 |  
| TC-32 | NFR-SYS-040 | 준법 준비 | 문의 · 처리방침 안내줄(D-07), 돈 보관 구성요소 없음 | - |  
| TC-33 | NFR-SYS-050 | 지원 범위 | 카카오톡 안 브라우저, 최근 2개 버전, axe · 낭독 | - |  
| TC-34 | NFR-SYS-070 | 탈퇴 · 보관 기간 삭제 | S1-b 삭제, 실패 시 대기 → 재요청, 사진 정리 | i/m-회원탈퇴, o/10 |  
| TC-35 | NFR-SYS-090 | 기록 뽑아 보기 | `activity_log`로 KPI 항목 산출 | - |  
| TC-36 | ADR-017 | 목표 금액 역산 시험 | 200건 확신 0건, 적중 ≤ 기준선 + 25건(HL 12.4.4) | i/f-친구용요약조회 |  
| TC-37 | UFR-JOIN-080 | 종료 전 내 신고 수정(D-03) | 수정 토큰 필요, 3회 초과 409 `EDIT_LIMIT_REACHED` | i/f-신고수정, o/05 |  
| TC-38 | AFR-FUND-010 | 운영자 멈춤 · 되돌리기(D-03) | 멈춘 펀딩 친구 조회 404 `FUNDING_UNAVAILABLE` | i/f-펀딩멈춤 |

---

## 10. 환경 구성 정보 (Step 2 가이드용)

### 10-1. 공통 모듈 구성

| 컴포넌트 | 위치 (`{service}/` 아래) | 설명 |  
|----------|----------------|------|  
| 공통 응답 · 오류 모델 | `app/application/models.py` | `{Service}Error`, `ErrorResponse`, `ErrorDetail`, `CamelModel` |  
| 예외 처리기 · `no-store` | `app/presentation/errors.py` | 오류 → 공통 응답 변환, `Cache-Control: no-store`, 422 입력값 되울림 금지 |  
| 보안 의존성 | `app/presentation/security.py` | `current_member_id`, `InternalTokenGuard`(상수 시간 비교) |  
| 앱 조립 | `app/presentation/api.py` | `create_app()`에서 예외 처리기 연결, `/health` |  
| 설정 로딩 | `app/infrastructure/settings.py` | `Settings`, `load_settings`(pydantic-settings, 환경변수 대문자) |  
| 로그 마스킹 | `app/infrastructure/logging_setup.py` | `PersonalDataMaskingFilter`, `configure_logging`(계좌 · 링크 · 토큰 가림) |  
| 내부 호출 클라이언트 | `app/infrastructure/internal_http.py` | `InternalHttpClient`(토큰 · 2초 · 재시도 1회). member · share만 |  
| 공통 포트 | `app/application/ports.py` | `ClockPort` · `UnitOfWorkPort`(3개), `ActivityLogPort`(funding · share) |  
| ORM 공통 필드 | 해당 없음 | ORM 없음. `id` · `created_at` · `updated_at`은 DDL 컬럼 기준, 행 → dataclass 변환 |  
| 공통 계약 시험 | `tests/test_common_contract.py` | 3개 서비스 같은 파일, CI 차이 0건 |

- 공통 모듈(`common/`) 없음. common-base.puml 규약을 각 서비스가 직접 정의(서비스 간 import 금지, `package-structure.md` 2장)  
- 오류 코드: 검증 실패 `VALIDATION_FAILED`, 429 `TOO_MANY_REQUESTS`, 내부 토큰 `INTERNAL_TOKEN_INVALID` — 명세 3개 모두 반영됨  
  (member-api.yaml · share-api.yaml에서 확인). 선택 필드는 funding `missingFields`, member · share `details`

### 10-2. 백킹서비스 요구사항

| 백킹서비스 | 필요 여부 | 판단 근거 | 설정 정보 |  
|-----------|:-------:|----------|----------|  
| PostgreSQL | O | 3개 서비스 모두 DB 사용 | 18(불가 시 17), 스키마 `member` · `funding` · `share`, 서비스별 계정 |  
| Redis | X | `cache-db-design.md`: v0.1 인스턴스 없음, 키 0개 | `REDIS_*` 읽지 않음 |  
| MQ | X | 2.1 판정 | 큐 · exchange 없음 |  
| Prism Mock | O | 프론트 선행 개발, member · share의 funding 계약 대역 | 명세 3개 마운트, 포트는 Step 2(설계 미기재) |  
| LocalStack | O | EXT-03 · 04 · 06 로컬 대체(external-integrations 3.1) | KMS 키, S3 사진 버킷, SSM 정책값 시드 |  
| 로컬 개발 프록시 | O | EXT-09 로컬 대체 | 8080, Bearer JWT 검증 → `X-Member-Id` 덮어쓰기 → 8081 · 8082 · 8083 라우팅 |

- PostgreSQL 버전 정리: 데이터 설계서의 "15 이상"은 최소 호환 조건이고 HL은 제품 버전을 18로 정함 → 충돌 아님  
- funding 정책값 13개(PolicyLimits, 환경변수가 아니라 설정 저장소 값): `target_min_amount` · `target_max_amount` ·  
  `active_funding_limit` · `birthday_interval_days` · `birthday_max_days` · `participant_limit` · `correction_days` ·  
  `receiver_delete_days` · `report_retention_days` · `job_batch_size` · `confirm_floor_amount` ·  
  `amount_check_daily_limit` · `report_edit_limit`  
  `report_edit_limit`  
- share 문구: 로컬 · CI는 `CONTENT_CONFIG_PATH` 파일 구현(설계대로), 운영은 SSM

### 10-3. 보안 구성

| 항목 | 설정 | 근거 |  
|------|------|------|  
| 인증 방식 | 자체 JWT(`sub` = 회원 ID, 7일, 갱신 없음), ES256. 인가자가 검증, 서비스는 `X-Member-Id`만 신뢰 | HL 11.2.1 · 13.2.4 |  
| 보안 구성 요소 1 | `TokenIssuerPort`(member, 발급만), `current_member_id`, `InternalTokenGuard` | 클래스 설계서 |  
| 보안 구성 요소 2 | `EditTokenPort`(funding HMAC), `KeyCipherPort`(KMS), `PersonalDataMaskingFilter`, `no-store` | 클래스 설계서 |  
| JWT 인가자 | 서명 · 만료 검증 후 `sub` 반환, 들어온 `X-Member-Id`는 버림. 검증 함수를 Lambda · 로컬 프록시가 공유 | HL 8.1.1, EXT-09 |  
| CORS | API Gateway 담당(웹 앱 도메인만, Max-Age 7200초). 서비스에는 넣지 않음. 로컬은 Vite 프록시로 같은 출처 | HL 8.1.1 |  
| 보호 대상 API (Bearer) | 20개: funding 주인공용 14, member `DELETE /api/v1/members/me` 1, share 5 | 명세 `bearerAuth` |  
| 공개 API | 10개: funding 친구용 7(초대 토큰 + 수정 토큰), member 로그인 1, share 미리보기 · 카드 조회 2 | 명세 `security: []` |  
| 내부 API | 12개 `/internal/v1/**`(`internalToken`): funding 10, member 1, share 1. Gateway 미경유 | HL 7.2.3 · 11.1.1 |  
| 소유자 검사 | `owner_member_id` = `X-Member-Id`인 펀딩만. 실패 응답은 명세 값 | HL 11.2.1 |  
| 민감 데이터 | 받을 곳 암호문만 저장, 주인공 화면은 가린 값, 진행 중 친구 조회에만 복호화. 측정 기록에 개인 정보 컬럼 없음 | HL 11.2.2, NFR-09 · 21 |  
| 웹 앱 헤더 | `Referrer-Policy: no-referrer`, CSP(자기 도메인 · API · 카카오 SDK · 사진 CDN), `noindex` | HL 7.2.2.1 |  
| 로컬 시험 | 단위 · 통합 시험은 `X-Member-Id` 직접 주입. 로컬 실행은 프록시 경유 | [통합 결정] |

### 10-4. AI 서비스 구조

- **해당 없음** (AI SKIP, 4장). 주요 클래스 · 의존성 방향 · LLM 제공자 · 포트 모두 해당 없음  
- 참고(범위 밖): 확장 시 구조는 `ai-service-design.md` 5.5, 포트는 HL 6.1.1 "(확장) `ai` — v0.1 없음"

### 10-5. 기술스택 정보

| 영역 | 항목 | 값 | 근거 |  
|------|------|------|------|  
| 백엔드 | Python 버전 | 3.14 (Pillow · psycopg · cryptography · boto3 휠 없으면 3.13) | HL 6.1.1 |  
| 백엔드 | 프레임워크 | FastAPI(최신 GA), Pydantic v2, 동기 `def` | HL 6.1.1 · 6.1.1.1 |  
| 백엔드 | DB 접근 | psycopg 3 + psycopg_pool, **ORM · SQLAlchemy 미사용**, 명시적 SQL → dataclass | ADR-019 (안내서 기본값과 다름) |  
| 백엔드 | 마이그레이션 | Alembic(`op.execute` SQL 원문), 마이그레이션 실행 환경에만 설치, 앱 코드는 SQLAlchemy import 없음 | HL 6.1.1.1 |  
| 백엔드 | 의존성 관리 | pip + `pyproject.toml`(PEP 621) | 안내서 기본, 설계에 poetry 지정 없음 |  
| 백엔드 | 외부 라이브러리 | httpx(동기), PyJWT[crypto], boto3(KMS · S3 · CloudFront · SSM), Pillow | HL 6.1.1 |  
| 백엔드 | 시험 · 점검 | pytest · pytest-cov · testcontainers-python · schemathesis 등, ruff · mypy · import-linter | HL 6.3 |  
| 백엔드 | 사진 처리 한도 | 업로드 10MB, 4천만 화소, 처리 10초, Pod당 동시 2건, 저장 긴 변 1280px · 품질 85 | HL 6.3.1, share 명세 |  
| 프론트엔드 | Node.js | 최신 LTS(빌드 전용). 안내서 예시 20.x 아님, 착수 시점 확인 | HL 6.1.2 |  
| 프론트엔드 | 언어 · 프레임워크 | TypeScript(최신 GA), React 19 + Vite SPA, React Router | HL 6.1.2 |  
| 프론트엔드 | 상태 | TanStack Query + React 기본 기능 | HL 6.1.2 |  
| 프론트엔드 | 외부 SDK | 카카오 JavaScript SDK(로그인 · 공유 화면에서만 지연 로드, 무결성 해시 고정) | HL 6.1.2 |  
| 프론트엔드 | 스타일 | CSS 변수 토큰 + 빌드 시점 Tailwind, 글꼴 Pretendard + Plus Jakarta Sans 자체 포함 | HL 6.1.2, [통합 결정] |  
| 프론트엔드 | 시험 · 점검 | Vitest + Testing Library, Playwright, axe, `eslint-plugin-jsx-a11y`, 번들 크기 검사 | HL 6.3.1 · 6.3.2 |  
| 프론트엔드 | 성능 · 접근성 | 초대 경로 첫 JS 150KB(gzip), KWCAG 2.2(WCAG 2.1 AA) | HL 6.3.2 |  
| AI | Python · 프레임워크 | v0.1 해당 없음 | HL 6.1.1, ADR-011 |

- 라이브러리 정확한 버전은 착수(2027-01) 시점 공식 페이지로 최신 GA 확인(HL 6.1.1 버전 원칙). 이 문서는 버전을 고정하지 않음

### 10-6. 외부 연동 · 환경 변수

- 크리덴셜 상태: EXT-01 ~ EXT-11 전부 미설정(담당자 전달). 실제 값은 기록하지 않음  
- 개발 범위 외부 연동: EXT-01 ~ EXT-09. EXT-10(ECR · EKS · OIDC) · EXT-11(Route 53 · ACM · SNS)과 CI 변수  
  (`WEB_BUCKET` · `WEB_DISTRIBUTION_ID` 등)는 배포 단계라 행 생략. X-01(LLM)은 v0.1 해당 없음

| 환경변수 | 용도 | 사용 서비스 | 외부 연동 ID | 크리덴셜 상태 |  
|----------|------|-------------|:-----------:|---------------|  
| `SERVICE_NAME` · `APP_ENV` · `LOG_LEVEL` | 서비스 이름 · 환경 · 로그 수준 | 전 서비스 | - | 로컬 구성 |  
| `DB_DSN` | PostgreSQL 접속(서비스별 계정) | 전 서비스 | EXT-08 | 로컬 구성(docker-compose), 운영 미설정 |  
| `DB_SCHEMA` | 자기 스키마 이름 | 전 서비스 | EXT-08 | 로컬 구성 |  
| `INTERNAL_TOKEN` | 내부 호출 토큰 | 전 서비스 | EXT-07 | 로컬 구성(직접 생성) |  
| `FUNDING_BASE_URL` | funding 내부 주소 | member · share | - | 로컬 구성 |  
| `INTERNAL_TIMEOUT_SECONDS` · `INTERNAL_RETRY_COUNT` | 내부 호출 2.0초 · 재시도 1 | member · share | - | 로컬 구성 |  
| `KAKAO_REST_API_KEY` | 카카오 인가 코드 교환 | member | EXT-01 | 미설정 |  
| `KAKAO_CLIENT_SECRET` | 카카오 토큰 교환 | member | EXT-01 | 미설정 |  
| `KAKAO_ADMIN_KEY` | 탈퇴 시 연결 끊기 | member | EXT-01 | 미설정 |  
| `KAKAO_AUTH_BASE_URL` · `KAKAO_API_BASE_URL` | 카카오 주소(로컬은 대역) | member | EXT-01 | 로컬 구성 |  
| `KAKAO_TIMEOUT_SECONDS` · `KAKAO_RETRY_COUNT` | 카카오 호출 2.0초 · 재시도 1 | member | EXT-01 | 로컬 구성 |  
| `ALLOWED_REDIRECT_URIS` | 허용 리다이렉트 주소 | member | EXT-01 | 로컬 구성(카카오 등록값 미설정) |  
| `JWT_SIGNING_KEY` | JWT 서명(ES256 개인 키 PEM) | member | EXT-07 | 로컬 구성(직접 생성) |  
| `JWT_EXPIRES_SECONDS` | 토큰 만료 604800 | member | - | 로컬 구성 |  
| `DELETION_RETRY_BATCH_SIZE` · `DELETION_ALERT_THRESHOLD` | 탈퇴 삭제 재요청 상한 · 경보 | member | - | 로컬 구성(기본값 설계 미기재) |  
| `JWT_VERIFY_KEY_SECRET_ID` | 인가자 공개 키 위치(로컬 프록시의 공개 키 변수 이름은 설계 미기재) | 인가자 | EXT-07 · 09 | 미설정 |  
| `KMS_KEY_ID` | 받을 곳 암호화 키 | funding | EXT-03 | 미설정(로컬 LocalStack 키) |  
| `AWS_DEFAULT_REGION` | AWS SDK 리전 | funding · share | EXT-03 · 04 · 05 · 06 | 미설정 |  
| `AWS_ENDPOINT_URL` | 로컬 대체(LocalStack) 주소 | funding · share | EXT-03 · 04 · 06 | 로컬 구성 |  
| `EDIT_TOKEN_SECRET` | 신고 수정 토큰 서명(256비트) | funding | EXT-07 | 로컬 구성(직접 생성) |  
| `POLICY_PARAMETER_PREFIX` · `POLICY_CACHE_SECONDS` | 정책값 경로 · 메모리 캐시 | funding | EXT-06 | 미설정(로컬 LocalStack SSM) |  
| `INVITE_BASE_URL` · `PHOTO_BASE_URL` | 초대 · 사진 주소 접두 | funding | EXT-05 | 미설정(로컬 값) |  
| `CONTENT_PARAMETER_PREFIX` · `CONTENT_CACHE_SECONDS` | 문구 설정 경로 · 캐시 | share | EXT-06 | 미설정 |  
| `CONTENT_CONFIG_PATH` | 문구 설정 파일(로컬 · CI) | share | EXT-06 | 로컬 구성 |  
| `PHOTO_BUCKET` | 사진 버킷 | share | EXT-04 | 미설정(로컬 LocalStack S3) |  
| `PHOTO_CDN_BASE_URL` | 사진 주소 | share | EXT-04 · 05 | 미설정 |  
| `CDN_DISTRIBUTION_ID` | 지운 사진 캐시 무효화 | share | EXT-05 | 미설정(로컬 가짜 구현) |  
| `STORAGE_TIMEOUT_SECONDS` | 저장소 호출 5.0초 | share | EXT-04 | 로컬 구성 |  
| `PHOTO_MAX_BYTES` · `PHOTO_MAX_LONG_EDGE` | 사진 크기 한도 | share | - | 로컬 구성 |  
| `PHOTO_JPEG_QUALITY` · `PHOTO_PROCESS_TIMEOUT_SECONDS` | 사진 품질 · 처리 시간 | share | - | 로컬 구성 |  
| `CLEANUP_BATCH_SIZE` · `CLEANUP_GRACE_HOURS` | 사진 정리 상한 · 유예 | share | - | 로컬 구성(기본값 설계 미기재) |  
| `VITE_API_BASE_URL` | API 진입 주소(로컬은 프록시 8080 또는 Prism) | 웹 앱 | EXT-09 | 미설정 |  
| `VITE_KAKAO_JS_KEY` | 카카오 JavaScript 키(공개 값, 등록 도메인만 동작) | 웹 앱 | EXT-02 | 미설정 |  
| `REDIS_HOST` · `REDIS_PORT` · `REDIS_DATABASE` · `REDIS_PASSWORD` | v0.1 미사용(예약) | 없음 | - | 해당 없음(넣지 않음) |

- EXT-07(Secrets Manager)은 `INTERNAL_TOKEN` · `JWT_SIGNING_KEY` · `EDIT_TOKEN_SECRET` · 카카오 비밀값의 운영 보관처.  
  로컬은 Git 제외 `.env`(값은 팀원이 직접 생성), 저장소에는 `.env.example`에 이름만  
- 크리덴셜 미설정 대체: 카카오는 `KakaoAuthPort` 가짜 + 개발용 토큰, AWS는 LocalStack · 가짜 구현.  
  실제 연동 확인은 크리덴셜 설정 뒤 별도로 하고, 미확인 상태를 완료 보고에 남김

---

## 통합 검증 결과

| # | 검증 항목 | 방법 | 결과 |  
|---|----------|------|------|  
| V-01 | 서비스 목록 = `logical-architecture.md` | 2.1 서비스 3개와 1장 대조 | 일치 (member · funding · share) |  
| V-02 | API 수 = yaml 실제 수 | `paths` 경로 + 메서드를 스크립트로 직접 셈 | 일치: member 3 · funding 31 · share 8 = 42 (공개 30 · 내부 12) |  
| V-03 | 보호 · 공개 · 내부 구분 | 명세 `security` 값 집계 | Bearer 20 · 공개 10 · 내부 12 = 42 |  
| V-04 | 서비스 간 의존관계 = 외부 시퀀스 | outer 01 · 04 · 09 · 10 대조 | S1-a · S1-b · S2 3종, 순환 없음 |  
| V-05 | 3개 영역 의존 충돌 | 2.2 표 | 충돌 0건 (사진 업로드 시점 1건은 스프린트 2로 당겨 해소) |  
| V-06 | MQ · Redis 판정 = 설계 | 외부 시퀀스, `cache-db-design.md`, ADR-006 · 007 | 둘 다 불필요, 일치 |  
| V-07 | AI SKIP 명확성 | 파일 존재 + 내용 2단계 | SKIP, 엔드포인트 0 · 모델 없음 · 건너뛸 단계 명시 |  
| V-08 | Must 커버 | US 8장 Must UFR 27개 ↔ 9장 TC | 27개 전부 TC 있음(TC-01 ~ 27), 비기능 8개(TC-28 ~ 35) |  
| V-09 | 10-6 외부 연동 · 백킹 변수 | external-integrations 3.1 · 3.3 대조 | EXT-01 ~ 09 전부 행 있음, 백킹 변수 포함 |  
| V-10 | 범위 외 혼입 | 0장 제외 표 ↔ 1.1 · 5장 · 6장 | 제외 API 1개 · S5 화면 미포함. D-03 4개는 담당자 확정으로 포함 |  
| V-11 | 서비스별 입력 매핑 | 8장 | 서비스 3개 + 웹 앱 모두 채움 |  
| V-12 | 오류 코드 통일 | 명세 3개 `INTERNAL_TOKEN_INVALID` 검색 | 3개 모두 반영됨 (초안 Q9 해소) |  
| V-13 | 문서 스타일 | 줄 길이 · 줄 끝 공백 · '~' 띄움 스크립트 점검 | 120자 초과 0줄, 줄 끝 공백 누락 0줄 |

### 확인 필요 32건 처리 결과

- 합계: 근거로 확정 24건, 담당자 결정 8건(결정 표 7개 항목, 2026-12-11 모두 가)로 확정)

| 출처 | 번호 | 처리 | 결론 · 근거 |  
|------|------|:---:|------------|  
| 데브-백 | Q1 ORM · 의존성 | 확정 | ORM 없음(ADR-019), pip + `pyproject.toml` (10-5) |  
| 데브-백 | Q2 funding 로컬 포트 | 확정 | 8082. 8080은 명세상 "로컬 API Gateway" → 개발 프록시 (1장) |  
| 데브-백 | Q3 API별 스프린트 | 확정 | 1.1 표. 주인공 몫은 US S5라 제외, `purgeExpiredReceivers`는 RECV-030과 함께 S4 |  
| 데브-백 | Q4 Prism | 확정 | 사용, 명세 3개 마운트. 포트는 Step 2 (10-2) |  
| 데브-백 | Q5 funding 로컬 정책 설정 | 확정 | LocalStack SSM + 기존 `ConfigStorePolicyConfig`, 새 클래스 없음 (EXT-06 대체 수단) |  
| 데브-백 | Q6 로컬 인가 · CORS | 확정 | 로컬 개발 프록시(EXT-09 대체 수단), CORS는 Gateway (HL 8.1.1) |  
| 데브-백 | Q7 PostgreSQL 버전 | 확정 | 18(불가 시 17). "15 이상"은 최소 조건 (10-2) |  
| 데브-백 | Q8 행위 계약 폴더 | 확정 | Step 1-2가 `test/design-contract/{service}/` 생성 (8장) |  
| 데브-백 | Q9 내부 토큰 오류 코드 | 확정 | 명세 3개 모두 `INTERNAL_TOKEN_INVALID` 반영됨 (V-12) |  
| 데브-백 | Q10 % 제거 반영 순서 | 결정 | D-04 가) 확정, 설계 반영 완료(8.2) |  
| 데브-백 | Q11 선물 올리기 이탈 기록 | 결정 | D-06 (마법사 질문과 같은 건) |  
| 데브-백 | Q12 ES256 · 인가자 담당 | 확정 | ES256(위임 사항 확정), 인가자 검증 함수는 개발 범위 · 배포 연결은 배포 단계 (1장) |  
| 데브-백 | Q13 `/health` | 확정 | HL 10.1.2 · 12.2.2에 있음. 서비스별 내부 경로, API 수 제외 (6장) |  
| 데브-프론트 | 1 화면 수 · 06/12 복원 | 확정 | 19개. 06은 s05 안 유지, 12는 D-01에서 처리 |  
| 데브-프론트 | 2 정정 화면 | 결정 | D-01 |  
| 데브-프론트 | 3 초대 문구 고르기 | 결정 | D-01 |  
| 데브-프론트 | 4 마무리 카드 친구 노출 | 결정 | D-01 |  
| 데브-프론트 | 5 열 수 없음 창(09-1) | 확정 | UIUX 5.1 · 7.9 기준 구현, 한도 값은 설정값 |  
| 데브-프론트 | 6 s20 상태 범위 | 확정 | UIUX 7.20의 20-A ~ E 전부 구현 |  
| 데브-프론트 | 7 s04 추천 금액 미리 보기 | 확정 | 숫자 없는 문구만 (5.5 A1) |  
| 데브-프론트 | 8 친구 금액 규칙 | 확정 | D2 · D3 · D4 권장안 (5.5 A4) |  
| 데브-프론트 | 9 `progressPercent` 타입 | 결정 | D-04 |  
| 데브-프론트 | 10 은행 목록 · 문의 · 처리방침 주소 | 결정 | 은행 목록은 정적 상수로 확정, 주소 값은 D-07 |  
| 데브-프론트 | 11 스프린트 정렬 | 확정 | HL 14.1 기준 + 프론트 Mock 선행 (1.2) |  
| 데브-프론트 | 12 임시 저장 우선순위 | 확정 | 서버 초안 우선, localStorage는 미저장 선물 단계만 (5.6) |  
| 데브-프론트 | 13 사진 규격 2048 / 1280 | 확정 | 2단계 축소 정상 (5.6) |  
| 데브-프론트 | 14 Tailwind | 확정 | 빌드 시점만 허용, CDN 금지 (5.6) |  
| 데브-프론트 | 15 카카오 콜백 · state | 확정 | `/auth/kakao/callback`(명세 예시), `state`는 웹 앱 발급 · sessionStorage |  
| 데브-프론트 | 16 화면 흐름 F1 ~ F10 | 확정 | HL 5.1.2 표의 F1 ~ F10 (outer 01 ~ 10) |  
| 데브-프론트 | 17 탈퇴 · 로그아웃 화면 | 결정 | D-02 |  
| 데브-프론트 | 18 라이브러리 버전 | 확정 | 착수 시점 최신 GA 확인 (HL 6.1.1 원칙) |  
| 데브-프론트 | 19 카카오 공유 대체 | 확정 | 링크 복사 · 기본 공유 창 (EXT-02 대체 수단) |

- 마법사 확인 요청(선물 올리기 이탈 기록)은 Q11과 같은 건으로 D-06에서 처리. AI SKIP 판정은 그대로 채택

---

## 담당자 결정 결과

- 2026-12-11 담당자가 D-01 ~ D-07을 모두 아키 권장안 가)로 확정함. 이 문서 본문은 확정안 기준임  
- 2026-12-12 담당자가 D-09 ~ D-12(제품 검증 1회차 결정 ① ~ ④)를 모두 권장안 가)로 확정함

| 번호 | 항목 | 선택지 | 결정 | 영향 |  
|------|------|--------|------|------|  
| D-01 | 프로토타입에 없는 Must 화면 4종 | 가) UIUX 기준 구현 / 나) API만 / 다) 보완 | 확정: 가) (2026-12-11 담당자) | 페이지 11 · 12 · 20 |  
| D-02 | 탈퇴 화면(`withdrawMember`) | 가) 최소 진입점 / 나) API만 / 다) 운영자 | 확정: 가) (2026-12-11 담당자) | 페이지 12, TC-34 |  
| D-03 | 있으면 좋음 API 4개 | 가) 4개 포함 / 나) 제외 / 다) 일부 | 확정: 가) (2026-12-11 담당자) | 1.1 표, TC-37 · 38 |  
| D-04 | 친구용 % 제거 반영 순서 | 가) 명세 먼저 / 나) 구현만 / 다) 선택 필드 | 확정: 가) (2026-12-11 담당자) | 8.1 · 8.2 |  
| D-05 | 친구용 `cheerCount` | 가) API 유지 · 화면 미표시 / 나) 제거 | 확정: 가) (2026-12-11 담당자) | 페이지 15 · 19 |  
| D-06 | 선물 올리기 이탈 기록(NFR-21) | 가) 초안 생성 기록 / 나) 새 API / 다) 보류 | 확정: 가) (2026-12-11 담당자) | TC-29 |  
| D-07 | 문의 · 신고 · 처리방침 주소 값 | 가) 스프린트 4 전 확정 / 나) 임시 주소 | 확정: 가) (2026-12-11 담당자) | 페이지 15 · 20 |  
| D-08 | 신고 "확인 안 됨" 되돌리기 RESTORE(정정 type 추가) | 가) RESTORE 추가 / 나) 보류 | 확정: 가) (2026-12-12 담당자) | UFR-JOIN-110, UIUX 12 |  
| D-09 | 받음 확인 뒤 입구(verify M-04 · U1) | 가) 늘 보이는 메뉴에 '내 펀딩 기록' · '탈퇴' / 나) 로그인 이동값 변경 | 확정: 가) (2026-12-12 담당자) | 주인공 화면 머리, 새 조회 API 필요(명세 2장) |  
| D-10 | 주인공 사후 설문 입구(verify M-01, FR-23 · L32) | 가) 마무리 화면 "짧은 설문 하기", 주소는 설정값 · 빈 값이면 숨김 / 나) 보류 | 확정: 가) (2026-12-12 담당자) | ClosedPage, `VITE_OWNER_SURVEY_URL` |  
| D-11 | 문의 · 처리방침 · 임시 주소(verify M-02) | 가) 빈 값 · 임시 주소 숨김 + 로그인 동의 한 줄 / 나) 임시 주소 유지 | 확정: 가) (2026-12-12 담당자) | SiteLinks · LoginPage, 실제 주소는 D-07대로 담당자 제공 |  
| D-12 | 받을 곳 송금 링크 허용 호스트(verify M-03) | 가) `qr.kakaopay.com`만 허용 · 그 밖 422 / 나) 형식만 검사(현행) | 확정: 가) (2026-12-12 담당자) | funding-api 422 `UNSUPPORTED_LINK_HOST`, ReceiverStepPage |
| D-13 | 제품 검증 2회차 화면 결정 4건(verify-sp-4 4장) | 가) 탈퇴 창 "아니요" 44px 테두리 단추 · 키 없을 때 공유 단추 "링크 복사해서 카톡(단톡방)에 보내기" · 기록 상태 글자 짧게 통일 · 마무리 문구 "받을 곳 정보(계좌번호, 송금 링크)" / 나) 그대로 | 확정: 가) (2026-12-12 담당자) | WithdrawSheet, share.ts, HistoryPage, ClosedPage · MyFundingPage |
| D-14 | 개인정보 보관 공백(G1 ~ G3, 약관처리방침_근거 5장) | 가) 권장안: 작성 중 펀딩은 마지막 수정 + 30일(설정) 뒤 통째 삭제 · 멈춘 펀딩도 마감 · 멈춘 시각 중 늦은 때 + 보관 기간(365일, 확정 전) 뒤 정리 · 정리 때 생일 · 선물 이름 · 친구 별명 삭제, 금액 · 상태 남기고 시각은 그 달 1일(KST)로 낮춤 / 나) 현행 유지(작성 중 · 멈춤 정리 없음) | 확정: 가) (2026-12-12 담당자) | funding 정리 작업(`purge-expired` 응답 `deletedDraftCount` 추가), settings `draft_retention_days`, `funding.updated_at` · `report.nickname` NULL 허용 (Alembic 0003), 설계 funding.md 6.3 |

### 결정 항목 상세 (확정 근거)

- **D-01** 대상: 정정(UIUX 12 · 12-1, UFR-JOIN-110 · 120), 초대 문구 고르기(UIUX 10, UFR-SHAR-010),  
  친구 화면 마무리 카드(UIUX 20-A · B, UFR-SHAR-050). 프로토타입 정합성 D-06 · D-07에서 "이번 범위"로 뺀 것  
  - 근거: 모두 시범 운영 Must이고 API · 시퀀스가 있음. 프로토타입 스타일 + UIUX 뼈대로 구현하고  
    Phase 3 Step 4 커버리지 검증에서 "UIUX 기준 화면"으로 표시  
- **D-02** NFR-SYS-070(Must)에 "탈퇴 즉시 삭제"가 있으나 화면 설계 없음(UIUX 14-8 확인 필요 8번)  
  - 확정 내용: 백엔드 삭제 연쇄는 S4에 구현. 화면은 내 펀딩 화면 아래 "탈퇴" + 확인 창만 두고 문구는 도그냥 확인  
- **D-03** 대상: `updateMyReport`(UFR-JOIN-080), `recordInvitationEvent`(UFR-JOIN-100),  
  `pauseFunding` · `resumeFunding`(AFR-FUND-010). US 8장은 모두 있으면 좋음(S5)  
  - 근거: 수정은 프로토타입 s15 · s18에 있고 D5(수정 3회)가 전제함. 이벤트 기록은 안내줄 열람 측정,  
    멈춤은 UIUX 13.2 "시범 운영은 운영자가 화면 없이 직접 처리"에 필요  
- **D-04** 가) Step 1-2 전에 `funding-api.yaml` · 관련 시퀀스 · 클래스를 아키가 설계 변경으로 고침 → 2026-12-11 반영 완료(8.2)  
  - 근거: 행위 계약 · Prism Mock · 계약 시험(schemathesis)이 명세를 따르므로 나)는 필수 필드 누락으로  
    계약 시험이 실패하고, 프론트 Mock도 % 를 계속 내려줌  
- **D-05** FR-27의 친구 화면 요소는 % 와 축하 인원 수 두 가지. 담당자 지시는 %만 다룸  
  - 근거: 인원 수는 목표 역산과 무관. 프로토타입(정합성 D-01)대로 화면에 쓰지 않고, FR-27 승인 시 바로 사용  
- **D-06** UFR-FUND-010 체크리스트 "중간 이탈 기록", AI 후보 A 도입 신호(AI 설계서 17장 순서 0)  
  - 확정 내용: `createFunding` 안에서 `activity_log` 이벤트를 남기고(이름은 Step 1-2에서 정함) 기존 선물 저장 기록과 비교.  
    새 API 없음. 초안이 회원당 1건이라 재진입은 덜 셈  
  - "마지막 머문 칸"은 서버가 알 수 없어 나)가 필요하므로 시범 운영 결과를 보고 판단  
- **D-07** 프로토타입 표기 "주소 미정". 웹 앱 빌드 설정값으로 분리해 두고 값만 받음(피오 · 인사이트, NFR-SYS-040)
- **D-09 ~ D-12** 제품 검증 1회차(verify-po-2 · verify-sp-2 · M-03 사실확인) 결정. 2026-12-12 담당자 "모두 권장안대로".  
  화면 명세 `docs/develop/verify-fix-spec_20261212.md`  
  - D-09: 탈퇴는 기존 `withdrawMember`로 바로 가능. '내 펀딩 기록'은 받음 확인을 마친 펀딩 ID를 얻을 API가 없어  
    funding 새 조회(`GET /api/v1/fundings`, `listMyFundings`)를 추가함. 2026-12-12 데브-백 구현 · 아키 명세 반영 완료  
  - D-10: 주소 출처는 웹 앱 설정값(`links.ts`). 서버 변경 0, D-07과 같은 방식이고 마무리 화면은 `getOwnerFunding`만 읽어  
    "다 받았어요" 응답의 `surveyLinkCode`(v0.1 항상 null)를 다시 받을 수 없기 때문  
  - D-11: 빈 값 · https 아님 · 예약 도메인(example.com 등)은 "없음"으로 보고 문구째 숨김. 동의 한 줄은 주소가 없으면 글자만  
  - D-12: `receiver_rules.ALLOWED_TRANSFER_LINK_HOSTS = ("qr.kakaopay.com",)`, 검사 순서 형식 → 호스트 → 직접 확인.  
    근거: toss.me 2024-08-01 종료(인사이트 사실확인 F1 · F3)
- **D-14** 인사이트가 약관 · 처리방침 초안 작성 중 찾은 보관 공백(`docs/legal/약관처리방침_근거_20261212.md` 5장 G1 ~ G3).  
  2026-12-12 담당자 확정  
  - G1: 작성 중 펀딩은 마감 · 종료가 없어 받을 곳 암호문이 탈퇴 전까지 남았음 → `updated_at` + 30일 뒤 행째 삭제(CASCADE)  
  - G2: 멈춘 펀딩은 마감 작업(OPEN만) · 정리 작업(CLOSED만) 모두 대상 밖이었음 → 기준 시각 `GREATEST(deadline_at, paused_at)`  
  - G3: 정리 뒤 생일 · 선물 이름이 남아 다른 정보와 합치면 사람을 알아볼 수 있었음 → 칸별 처리는 `funding.md` 6.3.  
    정정 이력은 행 삭제, 신고는 별명만 NULL(금액 유지). 앱 계정에 `report_correction` DELETE 권한 추가  
  - 남은 질문: G4 이용 기록 기한, G5 보관 기간 365일 확정, G6 멈춤 + 7일 받을 곳 삭제(되돌리기와 충돌)

- 참고(이 계획의 결정 대상 아님): review D1(EKS/ECS 예산)은 배포 단계. PRD 승인 대기(만 14세 · 시범 운영 한도 등)는  
  정책 설정값으로 구현해 값만 바꾸면 되도록 함. FR-27이 나중에 승인되면 C1 ~ C5 · 8.2를 되돌리는 설계 변경과 D-05를 다시 봄

---

## 행위 계약 위치 (Step 1-2, 2026-12-11)

- 성격: 시퀀스 분기(alt · else · opt · loop)와 API 응답 스키마를 TypeScript(supertest) 시험 코드로 옮긴 **참고 자료**.  
  실행하지 않으며 타입 검사(`npx tsc --noEmit`)만 함. 실제 검증은 Phase 4 API 시험에서 수행  
- 규칙: 시퀀스 파일 1개 = spec 1개, `title` = 최상위 describe, `==` 구간 = describe, 분기 1개 = `it` 1개,  
  분기가 없는 구간의 기본 흐름은 `test`로 구분. 비즈니스 규칙 note는 JSDoc 주석  
- 환경 변수: `MEMBER_SERVICE_URL`(8081) · `FUNDING_SERVICE_URL`(8082) · `SHARE_SERVICE_URL`(8083) · `GATEWAY_URL`,  
  `INTERNAL_TOKEN`(시험값). funding 시험 데이터는 `CONTRACT_*` 이름으로 받음(시드 데이터로 준비)

| 구분 | 경로 | 파일 수 | 원본 | 작성 |  
|------|------|--------|------|------|  
| funding 내부 | `test/design-contract/funding/*.spec.ts` | 17 | `sequence/inner/funding-*.puml` 17개 | 아키 |  
| member 내부 | `test/design-contract/member/*.spec.ts` | 3 | `sequence/inner/member-*.puml` 3개 | 데브-백 |  
| share 내부 | `test/design-contract/share/*.spec.ts` | 6 | `sequence/inner/share-*.puml` 6개 | 데브-백 |  
| 외부 연동 | `test/design-contract/integration/*.spec.ts` | 10 | `sequence/outer/01 ~ 10` | 데브-백 |  
| 프로젝트 설정 | `test/design-contract/package.json` · `tsconfig.json` · `jest.config.ts` | 3 | 안내서 | 데브-백 |

- funding 구조 검증: 분기 98개 = `it` 98개(파일별 전부 일치), `test` 2개(분기 없는 구간). 표: `.temp/contract/funding-count.md`  
- 개발 에이전트는 서비스 구현 때 해당 spec의 `it` 목록을 분기 체크리스트로 씀
