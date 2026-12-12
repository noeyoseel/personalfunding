# wishmoa

> 생일 주인공이 갖고 싶은 선물을 올리면, 친구들이 주인공에게 직접 돈을 보태고 "보냈어요"만 알리는 생일 선물 펀딩 서비스.  
> 서비스는 돈을 맡지 않음(결제 · 충전 · 정산 없음). 선물 펀딩은 검증 전 초기 솔루션 가설임

## 주요 기능

- 주인공: 카카오로 시작하기, 원하는 선물 · 목표 금액 · 마감 정하기, 받을 곳(카카오페이 송금 링크 또는 계좌번호) 연결  
- 주인공: 카카오톡으로 초대 보내기, 모인 금액 · 이름별 기록 보기, 금액 바로잡기, "다 받았어요" 확인(받을 곳 즉시 삭제)  
- 친구: 가입 없이 초대 링크로 보기, 보탤 금액 확인, 송금 앱으로 직접 보내기, "보냈어요" 알리기 · 고치기  
- 목표 도달 · 마감 자동 종료, 마무리 고마움 카드(사진 숨은 정보 제거)  
- 보관 기간 정리: 받을 곳 7일, 작성 중 펀딩 30일, 끝난 · 멈춘 펀딩 1년 뒤 통계만 남김(D-14)  
- 친구 화면에는 목표 금액 · 선물 가격 · 모인 % 를 보여 주지 않음

## 기술 스택

| 영역 | 기술 |
|------|------|
| 백엔드 | Python 3.13(로컬) · 3.14(운영 설계), FastAPI, Pydantic v2, psycopg 3(ORM 없음), Alembic |
| 프론트엔드 | React 19, TypeScript, Vite 8, 카카오 JavaScript SDK 2.8.5 |
| 데이터베이스 | PostgreSQL 18(DB 1개, 스키마 member · funding · share) |
| 로컬 대체 | LocalStack 4.9(KMS · S3 · SSM), Prism 5.14(API Mock), 로컬 프록시 8080, 카카오 대역 8090 |
| 운영 설계(미구축) | AWS: API Gateway + Lambda 인가자 + WAF, EKS, RDS, S3 + CloudFront, KMS, SSM · Secrets Manager |
| AI 서비스 | 없음(v0.1 범위 밖) |

## 프로젝트 구조

```
member/  funding/  share/    백엔드 서비스 3개 (각 .run/{서비스}.run.xml 실행 프로파일)
frontend/                    웹 앱 (화면 19개 + 로그인 처리)
test-data/                   시드 SQL · 적재 스크립트(load.py)
e2e/                         브라우저 자동 시험(Playwright)
tools/                       run-local.py · run-backend.py · run-frontend.py · 로컬 프록시 · 카카오 대역
docker-compose.yml           PostgreSQL · LocalStack · Prism Mock
docs/                        기획 · 설계 · 개발 산출물
```

## 시작하기

### 사전 요구사항

- Python 3.13 이상, Node.js 24, Docker Desktop(Docker Compose)  
- 백엔드 서비스별 의존성: 각 `member/` · `funding/` · `share/`에서 `python -m venv .venv` 뒤 `.venv`에 `pip install -e .`  
  (실행 도구가 `.venv`의 Python을 씀)  
- 프론트엔드 의존성: `frontend/`에서 `npm install`  
- 환경변수: `.env.example`을 `.env`로 복사해 값 입력. 실제 키 · 비밀번호는 `.env`에만 두고 Git에 올리지 않음

### 방법 A. 실제 서버와 함께 실행 (권장)

```bash
# 1. 백킹서비스 기동 (PostgreSQL · LocalStack)
docker compose up -d postgres localstack

# 2. 백엔드 3개 + 로컬 프록시 8080 + 카카오 대역 8090 기동 (.env 값을 넘겨 줌)
python tools/run-local.py start              # 카카오 키가 .env에 있으면 진짜 카카오, 없으면 대역
python tools/run-local.py status

# 3. 시험 데이터 초기화 · 적재 (로컬 전용, 다시 실행하면 처음 상태로 돌아감)
python test-data/load.py

# 4. 화면 기동 (실제 서버 연결)
cd frontend && npm run dev:live              # http://localhost:3000
```

- `tools/run-backend.py`는 `.env`를 읽지 않음. 서비스 3개만 따로 띄울 때는 환경변수를 셸에 직접 준 뒤  
  `python tools/run-backend.py --config-dir . --delay 5`로 실행(로컬 프록시 · 카카오 대역은 뜨지 않음)  
- `npm run dev:live` 중 `npm run build`를 하면 화면 설정이 Mock(4010)으로 바뀜.  
  그때는 `cd frontend && bash ../tools/generate-runtime-env.sh ./.env.live`로 다시 만듦

### 방법 B. 화면만 Mock 서버로 실행

```bash
docker compose up -d                          # Prism Mock 진입점 4010 포함
python tools/run-frontend.py start --background --force
python tools/run-frontend.py status
```

### 중지

```bash
python tools/run-frontend.py stop             # 화면 (방법 A는 npm run dev:live 창에서 Ctrl+C)
python tools/run-local.py stop                # 백엔드 3개 + 프록시 + 카카오 대역
docker compose down                           # 백킹서비스 (DB 자료는 postgres-data 저장 공간에 남음)
```

### 시험 계정 (로컬 전용)

카카오 로그인 방식이라 비밀번호 없음. 카카오 키가 없을 때는 카카오 대역이 아래 시드 회원으로 로그인시킴.  
전체 목록과 초대 토큰은 [test-data.md](docs/develop/test-data.md) 1 · 2장.

| 번호 | 닉네임 | 역할 | 용도 |
|------|--------|------|------|
| 101 | 민지 | 주인공 | 시연 계정. 작성 중 펀딩(다섯 항목 모두 채움). 흐름 F1 ~ F7 |
| 102 | 서준 | 주인공 | 진행 중 펀딩, 친구 알림 8건 |
| 103 | 하은 | 주인공 | 목표 도달로 끝남, 정정 기간 안, 마무리 카드 |
| 106 | 지안 | 주인공 | 운영자가 멈춘 펀딩 |
| 107 | 빈계정 | 주인공 | 펀딩 없음 |

- 시연 계정 101 로그인은 `frontend/.env.development`의 카카오 대역 설정을 씀.  
  `frontend/.env.development.local`(Git 제외)에 진짜 카카오 키를 넣으면 진짜 카카오 로그인으로 바뀜

## 환경변수

`.env.example`에 이름만 있음(값 없음). 주요 묶음:

| 묶음 | 이름 |
|------|------|
| 포트 | `MEMBER_PORT` · `FUNDING_PORT` · `SHARE_PORT`(8081 ~ 8083), `GATEWAY_PORT`(8080), `MOCK_PORT`(4010) |
| DB | `DB_USER` · `DB_PASSWORD` · `DB_NAME` · `APP_DB_PASSWORD`, 서비스별 `{서비스}_DB_DSN` 3개 |
| 카카오 | `KAKAO_REST_API_KEY` · `KAKAO_CLIENT_SECRET` · `KAKAO_ADMIN_KEY`, 화면용 `VITE_KAKAO_JS_KEY` |
| 비밀값 | `JWT_SIGNING_KEY`, `EDIT_TOKEN_SECRET`, `INTERNAL_TOKEN` |
| AWS(로컬 대체) | `AWS_ENDPOINT_URL`, `KMS_KEY_ID`, `PHOTO_BUCKET`, `POLICY_PARAMETER_PREFIX` |

## API 요약

상세: [docs/design/api/](docs/design/api/) (서비스별 `{서비스}-api.yaml`, 공개 31개 · 내부 12개 작업)

| 서비스 | Method | Path | 설명 |
|--------|--------|------|------|
| member | POST | `/api/v1/members/auth/kakao` | 카카오 로그인 · 자체 토큰 발급 |
| member | DELETE | `/api/v1/members/me` | 회원 탈퇴 |
| funding | POST | `/api/v1/fundings` | 펀딩 초안 만들기 |
| funding | POST | `/api/v1/fundings/{fundingId}/open` | 펀딩 열기 |
| funding | GET | `/api/v1/fundings/{fundingId}` | 주인공 펀딩 화면 조회 |
| funding | GET | `/api/v1/invitations/{inviteToken}` | 친구용 초대 요약 조회 |
| funding | POST | `/api/v1/invitations/{inviteToken}/reports` | 보냈어요 알림 |
| share | POST | `/api/v1/share/photos` | 사진 올리기(숨은 정보 제거) |
| share | GET | `/api/v1/share/previews/{inviteToken}` | 초대 링크 미리보기 |
| share | PUT | `/api/v1/share/fundings/{fundingId}/closing-card` | 마무리 카드 저장 |

## 아키텍처

설명: [logical-architecture.md](docs/design/logical-architecture.md),
[high-level-architecture.md](docs/design/high-level-architecture.md)

```mermaid
graph TB
    %% wishmoa 논리 아키텍처 - Context Map (v0.1 시범 운영판)
    %% 실선: 동기 HTTP 호출 / 점선: 서비스 서버를 거치지 않는 흐름 또는 주기 트리거
    %% 결제 / 정산 / 돈 보관 구성요소 없음. AI 서비스 없음 (v0.1 범위 밖)

    subgraph ClientLayer["Client Layer"]
        Web["웹 앱 - 모바일 웹<br/>• 주인공: 카카오로 시작하기<br/>• 친구: 초대 링크, 가입 없음<br/>• 카카오톡 안 브라우저 대상"]
    end

    subgraph EdgeLayer["Edge Layer"]
        CDN["정적 자원 제공<br/>Static Content Hosting<br/>• 웹 앱 파일<br/>• 처리된 사진"]
        Gateway["API Gateway<br/>• Routing<br/>• 주인공 토큰 검증<br/>• Rate Limiting"]
    end

    subgraph ServiceLayer["Service Layer - Compute Resource Consolidation"]
        MemberSvc["member<br/>• 카카오 로그인 위임<br/>• 자체 토큰 발급<br/>• 탈퇴"]
        FundingSvc["funding<br/>• 펀딩 모듈: 열기 / 종료 / 멈춤<br/>• 참여 모듈: 보냈어요 / 합계 / 정정<br/>• 수취정보 모듈: 암호화 / 삭제"]
        ShareSvc["share<br/>• 사진 숨은 정보 제거 / 크기 줄임<br/>• 공유 카드 미리보기 메타<br/>• 마무리 카드"]
    end

    subgraph SupportLayer["Support"]
        Scheduler["주기 작업 트리거<br/>Scheduler Agent Supervisor<br/>• 5분 간격, 단일 트리거"]
        Config["설정 / 비밀값 저장소<br/>External Configuration Store"]
    end

    subgraph DataLayer["Data Layer"]
        DB[("관계형 DB 1개<br/>member / funding / share 스키마")]
        ObjStore[("객체 저장소<br/>처리된 사진")]
        KMS["키 관리<br/>받을 곳 암호화"]
    end

    subgraph ExternalLayer["External Systems"]
        KakaoLogin["카카오 로그인<br/>OAuth"]
        KakaoShare["카카오톡 공유 SDK"]
        PayApp["친구의 송금 앱<br/>서비스 밖"]
        Preview["링크 미리보기 수집기<br/>카카오톡 등"]
    end

    %% Client to Gateway (단일 연결)
    Web -->|HTTPS| Gateway
    Web -.->|"정적 파일 / 사진 읽기"| CDN

    %% Gateway to Services (동기)
    Gateway -->|"로그인 / 탈퇴"| MemberSvc
    Gateway -->|"펀딩 / 참여 / 받을 곳"| FundingSvc
    Gateway -->|"사진 / 카드"| ShareSvc

    %% 서비스 간 동기 호출 2가지 (내부망, 게이트웨이 미경유)
    MemberSvc -->|"[S1] 진행 중 펀딩 조회 / 탈퇴 삭제 요청<br/>동기, 멱등, Retry"| FundingSvc
    ShareSvc -->|"[S2] 펀딩 공개 요약 / 상태 조회<br/>동기, 2초 제한, Retry 1회"| FundingSvc

    %% 주기 작업
    Scheduler -.->|"마감 종료 / 받을 곳 삭제 / 보관 기간 삭제"| FundingSvc
    Scheduler -.->|"탈퇴 삭제 재요청"| MemberSvc
    Scheduler -.->|"보관 기간 지난 사진 삭제"| ShareSvc

    %% 데이터 접근 (서비스별 스키마만)
    MemberSvc --> DB
    FundingSvc --> DB
    ShareSvc --> DB
    ShareSvc -->|"처리 뒤 저장"| ObjStore
    ObjStore -.-> CDN
    FundingSvc -->|"받을 곳 암복호화"| KMS
    MemberSvc -.-> Config
    FundingSvc -.-> Config
    ShareSvc -.-> Config

    %% 외부 시스템
    MemberSvc -->|"토큰 교환 + Retry"| KakaoLogin
    Web -.->|"초대 / 마무리 카드 공유"| KakaoShare
    Web -.->|"보태기: 직접 송금, 서비스 미경유"| PayApp
    Preview -->|"공유 카드 메타 조회"| Gateway

    %% Styling
    classDef client fill:#BFDBFE,stroke:#3B82F6,stroke-width:2px
    classDef edge fill:#2E86AB,stroke:#1E3A8A,stroke-width:2px,color:#fff
    classDef member fill:#4ECDC4,stroke:#14B8A6,stroke-width:2px
    classDef funding fill:#F18F01,stroke:#F97316,stroke-width:2px
    classDef share fill:#8B5CF6,stroke:#7C3AED,stroke-width:2px,color:#fff
    classDef support fill:#FDE68A,stroke:#D97706,stroke-width:2px
    classDef data fill:#F59E0B,stroke:#F97316,stroke-width:2px
    classDef external fill:#E5E7EB,stroke:#9CA3AF,stroke-width:2px

    class Web client
    class CDN,Gateway edge
    class MemberSvc member
    class FundingSvc funding
    class ShareSvc share
    class Scheduler,Config support
    class DB,ObjStore,KMS data
    class KakaoLogin,KakaoShare,PayApp,Preview external
```

## 테스트 결과

최종 판정: **조건부 통과** (시험에서 찾은 결함 중 열린 Critical · Major 0건)

| 항목 | 결과 |
|------|------|
| API 시험 | 41개 API 360건 PASS (실패 8건 수정 뒤 재시험) |
| 단위 · 통합 (2026-12-12) | funding 308 · member 102 · share 127 통과(실패 0), funding 실제 DB 통합 6 통과, 화면 13 통과 |
| 브라우저 E2E | 35 PASS · FAIL 0 · BLOCKED 3(장애 주입 · 부하 · 역산 200건, 별도 환경 필요) |
| 접근성(axe) | 26화면 위반 0 |
| 프로토타입 커버리지 | 화면 19/19(100%), 기능 112/114(외부 키 2건 제외 100%) |
| PO 제품 검증 | 조건부 통과, Critical · Major 0건 |
| SP 제품 검증 | 심미 · 사용성 통과, Critical · Major 0건 |
| 외부 연동 13개 | PASS 2(카카오 로그인 · 카카오톡 공유, 로컬 주소) · FAIL 0 · 미검증 11(AWS · 배포 단계) |

**상세 보고서**: [Final Report](docs/develop/test/final-report.md)

### Known Issues

| # | 심각도 | 설명 |
|---|--------|------|
| R-01 | Major | 주소 5개 미입력(문의 · 신고, 이용약관, 개인정보 처리방침, 설문 2개). 약관 · 처리방침은 초안만 있음(`docs/legal/`) |
| R-02 | Major | 실제 휴대폰 · 카카오톡 안 브라우저에서 끝까지 써 보기 미확인 |
| R-03 | Major | 진짜 카카오페이 송금 링크가 송금 화면으로 열리는지 미확인 |
| R-05 | Major | BLOCKED 3건(장애 주입 · 부하 · 목표 금액 역산 200건) |
| R-32 ~ R-34 | Minor | 멈춤 7일 뒤 받을 곳 삭제, 1년 보관 값 확정 전, 화면 안 신고 기능 없음 |

배포 전 필수 6건(운영 방식 예산 판단, 서비스 포트 비공개 등)은 Final Report 7장.

> 상세 시험 보고서: [docs/develop/test/](docs/develop/test/)

## 라이선스

This project is proprietary and confidential.
