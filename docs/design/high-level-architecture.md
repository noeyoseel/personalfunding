# High Level 아키텍처 정의서 - 생일 선물 펀딩 서비스 (가칭, wishmoa)

- 단계: `/npd:design` Phase 3 / Step 1-2 (HighLevel 아키텍처 정의). 작성: 아키 (소프트웨어 아키텍트), 2026-12-11, v0.2 리뷰 반영본  
- 진행 모드: 자동 진행. 판단이 필요한 곳은 권장안을 적용하고 "아키 판단"으로 표시함  
- 설정: BACKEND_STACK Python/FastAPI (Layered Architecture + DIP 고정), CLOUD AWS, 이미지 `pf/wishmoa-{service-name}`  
- 근거 수준 표시: [팀 논의] / [검증 전 가설] / [아키 판단]. 규모 · 비용 수치는 시범 운영 뒤 다시 봄  
- 이 문서가 새로 정한 것: 앞 산출물이 "물리 설계에서 확정"으로 넘긴 항목(제품 · 이중화 · 진입 구성 · 스케줄러 제품)뿐임.  
  서비스 수 · 통신 · 데이터 · 캐시 결정은 바꾸지 않음. 바꿀 필요가 보이는 점은 13장 ADR에 "확인 필요"로 둠

## 0. 결론 요약

- 서비스 3개(`member` · `funding` · `share`) + 정적 웹 앱 1개. 서비스 간 호출 2가지(S1 · S2), 메시지 브로커 없음  
- AWS 서울 리전(ap-northeast-2) 단일 구성  
  - 웹 앱 · 사진: S3 + CloudFront (Static Content Hosting)  
  - API 진입: Amazon API Gateway REST API + AWS WAF 요청 비율 규칙 + Lambda 인가자(JWT 검증)  
  - 컴퓨트: Amazon EKS 클러스터 1개(서비스 3개 × Pod 2개, 노드 c6g.large 3대), 주기 작업은 Kubernetes CronJob 1개(5분)  
  - 데이터: Amazon RDS for PostgreSQL 1개(단일 AZ, 서비스별 스키마, 자동 백업 7일), Redis 없음  
  - 보안: AWS KMS 받을 곳 전용 키(봉투 암호화), Secrets Manager(비밀값), SSM Parameter Store(한도 · 문구 설정)  
  - 인프라 코드: Terraform 1개 저장소 경로, `plan`은 PR · `apply`는 승인 뒤 GitHub Actions (10.3)  
- 월 비용 추정 약 411달러(약 58만 원, 노드 3대 · 관측 비용 포함) [검증 전 가설]. 같은 구성의 ECS Fargate안은 약 230달러.  
  예산 상한이 정해지지 않아 ADR-003(EKS vs ECS)은 담당자 판단 필요로 둠 (7.2.5, 13.2.1)  
- 친구용 응답에서 목표 금액을 거꾸로 계산하지 못하게 금액 확인 · 모인 % · 수정 횟수를 바꿈 (ADR-017, 13.2.5)  
- 결제 · 정산 · 돈 보관 구성요소 0개. AI 서비스 0개(v0.1 범위 밖, 확장 후보만 9장)  
- v0.2(2026-12-11): 멀티 리뷰 5명 의견 반영. 반영 결과표는 `docs/design/high-level-architecture-review.md`

---

## 1. 개요 (Executive Summary)

### 1.1 프로젝트 개요

- **비즈니스 목적**: 생일 주인공이 친구들에게서 자신이 원하는 선물을 받도록 도움. 여러 친구가 금액을 보태는  
  선물 펀딩은 검증 전 초기 솔루션 가설임 [검증 전 가설]  
- **핵심 기능**: 원하는 선물 · 목표 금액 정하기, 받을 곳(송금 앱 링크 · 계좌번호) 연결, 초대 공유,  
  친구의 "보냈어요" 신고와 합계, 목표 도달 · 마감 자동 종료, 종료 뒤 정정, 받을 곳 삭제, 마무리 카드  
- **대상 사용자**: 주인공(카카오 로그인), 친구(가입 없이 초대 링크, 카카오톡 안 브라우저)  
- **예상 사용자 규모** [검증 전 가설]: 시범 운영 친구 모임 20 ~ 30개(2027년 2 ~ 3월), 첫해 약 1,270건  
  (하루 평균 3.5건, 동시 진행 약 50건, 펀딩당 친구 평균 5명). 3년 차 동시 300건 · 1건당 50명(NFR-17), 연 7,700건(NFR-18)

### 1.2 아키텍처 범위 및 경계

- **시스템 범위**: 유저스토리 v0.2의 UFR 34개 · AFR 1개(`docs/plan/design/userstory_20261209.md`),  
  외부 시퀀스 10개(`docs/design/sequence/outer/01 ~ 10`), API 42개 작업(`docs/design/api/*.yaml`)  
- **포함되는 시스템**: 웹 앱(화면 20개), API 진입 계층, `member` · `funding` · `share`, 주기 작업 트리거,  
  관계형 DB · 객체 저장소 · CDN · 키 관리 · 설정 / 비밀값 저장소, CI/CD · 관측 도구  
- **제외되는 시스템**  
  - 결제창 · 충전 · 포인트 · 정산 · 서비스 명의 계좌 (NFR-13, PRD 3.3). 돈은 친구 송금 앱 → 주인공 계좌로 바로 감  
  - AI 서비스 · 외부 AI API (PRD WN-07). 9장에 확장 후보만 기록  
  - 친구에게 직접 보내는 알림(문자 · 푸시), 운영자 관리 화면(스프린트 5), 서버 측 캐시(Redis)  
- **외부 시스템 연동**: 카카오 로그인(OAuth, `member`), 카카오톡 공유 SDK(웹 앱), 친구의 송금 앱(서비스 미경유),  
  링크 미리보기 수집기(카카오톡 등 → `share`)

### 1.3 문서 구성

이 문서는 4+1 뷰 모델을 기반으로 논리(4장) · 프로세스(5장) · 개발(6장) · 물리(7장) 관점과 시나리오(5.1, 외부 시퀀스)로  
구성함. 8 ~ 12장은 기술 스택 · AI · DevOps · 보안 · 품질 속성, 13장은 ADR, 14 ~ 16장은 로드맵 · 위험 · 부록임

---

## 2. 아키텍처 요구사항

### 2.1 기능 요구사항 요약

| 영역 | 주요 기능 | 우선순위 | 담당 서비스 |
|------|-----------|----------|------------|
| 회원(MEM) | 카카오 로그인 · 자체 토큰, 진행 중 펀딩 바로 가기, 탈퇴 | P0 (MEM-020은 스프린트 4) | `member` |
| 펀딩(FUND) | 선물 · 목표 금액 · 처리 기준 · 마감, 열기, 목표 도달 · 마감 종료, 운영자 멈춤, 다 받았어요 | P0 (일부 P1 · P2) | `funding` |
| 수취정보(RECV) | 송금 앱 링크 · 계좌번호 암호화 저장, 보태기 화면만 노출, 기한 삭제 | P0 | `funding` 수취정보 모듈 |
| 참여(JOIN) | 초대 보기, 추천 금액(계산 규칙), 보냈어요 신고 · 수정, 합계, 종료 뒤 정정 | P0 (일부 P1) | `funding` 참여 모듈 |
| 공유(SHAR) | 초대 문구 · 공유, 미리보기 메타, 사진 처리, 마무리 카드 | P0 (일부 P1) | `share` + 웹 앱 |

- 추천 금액(FR-14) · 1인 부담 안내(FR-28)는 정해진 계산 규칙이며 AI가 아님 [팀 논의]

### 2.2 비기능 요구사항 (NFRs)

#### 2.2.1 성능 요구사항

- **응답시간**: 초대 화면 3초 이내 90%(NFR-01, 휴대폰 데이터 통신 · 카카오톡 안 브라우저), 본인 화면 반영 2초(NFR-02)  
- **처리량**: 초당 요청 한 자릿수 ~ 수십 건(최대치 가정) [검증 전 가설]  
- **동시사용자**: 동시 진행 펀딩 첫해 약 50건, 3년 차 300건 · 1건당 친구 50명(NFR-17)  
- **데이터 처리량**: 신고 첫해 약 6만 행 이하(`database/funding.md`), 사진 1장 처리 1초 안팎 · 상한 10초

#### 2.2.2 확장성 요구사항

- **수평 확장**: 무상태 서비스 3개, Pod 수 조정(HPA, Horizontal Pod Autoscaler)으로 확장  
- **수직 확장**: RDS 인스턴스 등급 변경(db.t4g.micro → small → medium), 점검 시간 중 수 분 중단 감수  
- **글로벌 확장**: 대상 아님(국내 단일 리전). 계기 확장(집들이 등, NFR-19)은 설정값 분리로 대응

#### 2.2.3 가용성 요구사항

- **목표 가용성**: 시범 운영판 99.0%(월 약 7시간 20분 중단 허용), 공개 출시판 99.5% (NFR-05)  
- **다운타임 허용**: 계획 점검은 시범 운영 이용이 적은 새벽 시간, 사전 공지  
- **재해복구 목표**: RTO(Recovery Time Objective, 복구 목표 시간) 4시간,  
  RPO(Recovery Point Objective, 복구 시점 목표) "저장됨으로 보인 기록 유실 0건"(NFR-06) → RDS 시점 복구 최대 5분 + 7.2.4 참고

#### 2.2.4 보안 요구사항

- **인증/인가**: 주인공은 카카오 로그인 뒤 자체 JWT(만료 7일, 갱신 토큰 없음). 친구는 초대 토큰 + 신고별 수정 토큰  
- **데이터 암호화**: 받을 곳은 KMS 전용 키 봉투 암호화(앱 계층), RDS · S3 저장 암호화, 전 구간 TLS  
- **네트워크 보안**: 서비스 · DB는 비공개 서브넷, `/internal/**` 경로는 진입 계층에 노출하지 않음  
- **컴플라이언스**: 개인정보 최소 수집(NFR-11), 받을 곳 기한 삭제 · 백업까지 7일 이내 완전 삭제(NFR-08),  
  사진 숨은 정보 제거(NFR-23), 서비스 경유 송금 0건(NFR-13), 법률 자문 1회(NFR-16)  
- **보관 정리(D-14, 2026-12-12 담당자 확정)**: 작성 중 펀딩은 마지막 수정 + 30일(설정 `draft_retention_days`) 뒤 통째 삭제,  
  종료 펀딩은 종료 시각, 멈춘 펀딩은 마감 · 멈춘 시각 중 늦은 때 + 보관 기간(설정 `report_retention_days`, 현재 365일 · 확정 전)  
  뒤 PURGED. 정리 때 생일 날짜 · 선물 이름 · 친구 별명 등은 지우고, 금액 · 상태는 남기며 시각은 그 달 1일(KST)로 낮춤.  
  칸별 처리는 `docs/design/database/funding.md` 6.3

### 2.3 아키텍처 제약사항

- **기술적 제약**: 백엔드 Python/FastAPI · Layered + DIP 고정, 컨테이너 이미지 `pf/wishmoa-{service-name}`,  
  카카오톡 안 브라우저 지원(NFR-20), 배포 표준은 Kubernetes + GitOps(`/npd:deploy` · `/npd:cicd`)  
- **비용 제약**: 시범 운영 예산 최소화. 상시 비용이 드는 구성요소는 측정된 필요가 있을 때만 추가(YAGNI)  
- **시간 제약**: 개발 2027년 1월(스프린트 1 ~ 4), 시범 운영 2027년 2 ~ 3월  
- **조직적 제약**: 백엔드 1명 · 프론트엔드 1명 · DevOps 1명 규모. 운영 구성요소 수를 줄이는 쪽을 우선

---

## 3. 아키텍처 설계 원칙

### 3.1 핵심 설계 원칙

템플릿의 일반 원칙을 이 서비스 규모에 맞게 바꿔 적용함 (논리 아키텍처 1.1 P1 ~ P9 요약)

1. **트랜잭션 경계 = 서비스 경계**: 신고 · 합계 · 목표 도달 종료 · 받을 곳 숨김을 `funding` 한 트랜잭션으로 처리(P1)  
2. **단순한 구조 우선**: 서비스 3개, 서비스 간 호출 2가지, 브로커 · 캐시 없음. 확장은 측정값으로 결정(P2 · P3 · P8)  
3. **돈을 다루지 않음**: 받을 곳 문자열과 "신고된 금액"만 다룸(P5)  
4. **보여 줄 사람별 응답 분리 · 개인정보 최소**: 친구용 응답에 목표 금액 · 가격 · 개별 금액 필드 자체 없음(P6 · P7)  
5. **관측 가능성**: 상태 점검 · 로그 마스킹 · 가용성 측정을 처음부터 둠  
6. **보안 바이 디자인**: 진입 계층에서 인증 · 요청 제한, 받을 곳은 앱 계층 암호화

### 3.2 아키텍처 품질 속성 우선순위

| 순위 | 품질 속성 | 중요도 | 전략 |
|------|-----------|--------|------|
| 1 | 보안 · 개인정보 (받을 곳 보호, 개별 금액 비노출) | High | KMS 봉투 암호화, WAF 요청 비율 규칙, 응답 모델 분리, 로그 마스킹, 기한 삭제 |
| 2 | 데이터 정합성 (합계 · 자동 종료, 기록 유실 0건) | High | 펀딩 행 잠금 단일 트랜잭션, 신고 ID 유일 제약, RDS 자동 백업 · 시점 복구 |
| 3 | 비용 효율 · 운영 단순성 | High | Compute Resource Consolidation(DB 1개 · 클러스터 1개), 관리형 서비스 우선 |
| 4 | 성능 (초대 화면 3초) | Medium | CloudFront 정적 제공, 사진 화면용 크기 보관, 서비스 간 호출 최소화 |
| 5 | 가용성 (99.0%) | Medium | Pod 2개 · 2개 AZ 분산, 상태 점검 · 자동 재시작, 단일 AZ DB + 백업 |
| 6 | 확장성 (3년 차 300건) | Low | 무상태 서비스 수평 확장, 모듈 경계 유지로 나중 분리 비용 낮춤 |

---

## 4. 논리 아키텍처 (Logical View)

### 4.1 시스템 컨텍스트 다이어그램

```
docs/design/logical-architecture.mmd   (설명: docs/design/logical-architecture.md)
```

### 4.2 도메인 아키텍처

#### 4.2.1 도메인 모델

| 도메인 | 책임 | 주요 엔티티 (테이블) |
|--------|------|-------------|
| 회원 | 카카오 계정으로 주인공 식별, 자체 토큰 발급, 탈퇴 · 삭제 재요청 | `Member`(member.member), `PendingDeletion`(member.pending_deletion) |
| 펀딩 | 선물 · 목표 · 처리 기준 · 마감, 상태 전이(DRAFT · OPEN · CLOSED_GOAL · CLOSED_DEADLINE · PAUSED · PURGED) | `Funding`(funding.funding) |
| 참여 | 보냈어요 신고 · 수정, 합계, 종료 뒤 정정 이력(추가 전용) | `Report`(funding.report), `ReportCorrection`(funding.report_correction) |
| 수취정보 | 받을 곳 암호문 · 노출 정책 · 삭제 기한 | `Receiver`(funding.receiver) |
| 공유 | 사진 메타 · 마무리 카드 · 미리보기 메타(저장 안 함) | `Photo`(share.photo), `ClosingCard`(share.closing_card) |
| 측정 기록 | 펀딩 단위 이벤트(개인정보 제외, NFR-21) | `activity_log`(funding · share 스키마 각각) |

#### 4.2.2 바운디드 컨텍스트

```mermaid
graph LR
    subgraph MemberBC["회원 컨텍스트 - member"]
        M1["Member<br/>카카오 회원 번호 / 닉네임"]
        M2["PendingDeletion<br/>탈퇴 삭제 대기"]
    end
    subgraph FundingBC["펀딩 컨텍스트 - funding 한 일관성 경계"]
        F1["펀딩 모듈<br/>Funding / 상태 전이 / 초대 토큰"]
        F2["참여 모듈<br/>Report / 합계 / 정정 이력"]
        F3["수취정보 모듈<br/>Receiver 암호문 / 삭제 기한"]
        F1 --- F2
        F1 --- F3
    end
    subgraph ShareBC["공유 컨텍스트 - share"]
        S1["Photo<br/>처리된 사진 메타"]
        S2["ClosingCard<br/>마무리 카드"]
    end
    subgraph ExtBC["외부 컨텍스트"]
        K1["카카오 로그인"]
        K2["친구의 송금 앱"]
    end
    MemberBC -->|"S1 고객-공급자: 진행 중 펀딩 / 탈퇴 삭제"| FundingBC
    ShareBC -->|"S2 고객-공급자: 공개 요약 / 사진 키 상태"| FundingBC
    MemberBC -->|"부패 방지: KakaoAuthPort 어댑터"| K1
    FundingBC -.->|"받을 곳 문자열만 전달, 송금은 서비스 밖"| K2
```

- 관계: `funding`은 항상 공급자(호출을 받는 쪽)이고 다른 서비스를 호출하지 않음 → 순환 의존 없음  
- 서비스 간 참조는 ID 값만(`owner_member_id`, `gift_photo_key`), 외래 키 없음 (`database/*.md`)

### 4.3 서비스 아키텍처

#### 4.3.1 마이크로서비스 구성

| 서비스명 | 책임 | 이미지 | 포함 API |
|----------|------|-------|---------|
| `member` | 카카오 로그인 위임, 자체 토큰 발급, 탈퇴, 탈퇴 삭제 재요청 | `pf/wishmoa-member` | `/api/v1/members/**` 2개 + 내부 1개 |
| `funding` | 펀딩 · 참여 · 수취정보 모듈, 마감 종료 · 받을 곳 삭제 · 보관 기한 정리 | `pf/wishmoa-funding` | `/api/v1/fundings/**` 14개, `/api/v1/invitations/**` 7개 + 내부 10개 |
| `share` | 사진 숨은 정보 제거 · 크기 줄임 · 저장, 미리보기 메타, 마무리 카드, 사진 정리 | `pf/wishmoa-share` | `/api/v1/share/**` 7개 + 내부 1개 |
| 웹 앱 | 주인공 · 친구 화면 20개, 카카오 로그인 · 공유 SDK 호출, 브라우저 저장소 | 정적 파일(S3) | - |

#### 4.3.2 서비스 간 통신 패턴

- **동기 통신**: 웹 앱 → API Gateway → 서비스(HTTPS, JSON). 서비스 간 S1(`member` → `funding`) · S2(`share` → `funding`)는  
  클러스터 내부 HTTP, 시간 제한 2초 + Retry 1회, 내부 호출 토큰(`X-Internal-Token`)  
- **비동기 통신**: 메시지 브로커 없음. 시각 기반 처리만 주기 작업 트리거(5분) → 각 서비스 `/internal/v1/**/jobs/*` 멱등 호출  
- **데이터 일관성**: Saga · Event Sourcing 미사용. `funding` 안 단일 트랜잭션(강한 일관성), 서비스 간 삭제는 주기 작업으로  
  결과적 일관성(최대 지연 = 5분 주기 + 재시도)

---

## 5. 프로세스 아키텍처 (Process View)

### 5.1 주요 비즈니스 프로세스

#### 5.1.1 핵심 사용자 여정

UI/UX 설계서 6장 흐름과 화면 번호([00] ~ [20]) 기준

```mermaid
flowchart TD
    subgraph Owner["주인공 여정"]
        O1["00 로그인 / 01 시작하기<br/>카카오로 시작하기"] --> O2["02 선물 올리기<br/>사진은 share 경유"]
        O2 --> O3["03 목표 금액 / 04 한 사람 몫"]
        O3 --> O4["05 송금 앱 링크 / 06 계좌번호"]
        O4 --> O5["07 모자랄 때 남을 때 / 08 마감 시각"]
        O5 --> O6["09 마지막 확인과 펀딩 열기"]
        O6 --> O7["10 초대 알리기<br/>카카오톡 공유 SDK"]
        O7 --> O8["11 내 펀딩<br/>모인 정도 / 종료 확인"]
        O8 --> O9["12 통장과 맞춰 보기<br/>종료 뒤 정정"]
        O9 --> O10["13 마무리<br/>다 받았어요, 받을 곳 삭제"]
        O10 --> O11["14 마무리 카드 만들기"]
    end
    subgraph Friend["친구 여정 - 가입 없음"]
        P1["15 초대 보기<br/>목표 금액 / 가격 비노출"] --> P2["16 보탤 금액 정하기<br/>추천 금액은 계산 규칙"]
        P2 --> P3["17 보내기 전 확인<br/>받을 곳 표시"]
        P3 --> P4["친구의 송금 앱<br/>서비스 밖에서 직접 송금"]
        P4 --> P5["18 보냈어요 알리기"]
        P5 --> P6["19 고마워요"]
        P1 --> P7["20 상태 안내<br/>종료 / 멈춤"]
    end
    O7 -.->|"초대 링크"| P1
    P5 -.->|"합계 갱신, 목표 도달 시 즉시 종료"| O8
```

#### 5.1.2 시스템 간 통합 프로세스

```
docs/design/sequence/outer/01-카카오톡로그인.puml ~ 10-탈퇴보관기간삭제.puml (외부 시퀀스 10개)
docs/design/sequence/inner/{service}-{시나리오}.puml (내부 시퀀스 26개)
docs/design/sequence/api-sequence-traceability.md (API 42개 ↔ 시퀀스 추적, 불일치 0)
```

| 플로우 | 외부 시퀀스 | 서비스 간 호출 | 물리 경로 요약 |
|-------|-----------|-------------|-------------|
| F1 로그인 | 01 | S1-a | 웹 앱 → API GW(인가자 없음) → `member` → 카카오(NAT 경유) |
| F5 보태기 · 보냈어요 | 05 | 없음 | 웹 앱 → WAF(RL-01 · RL-02) → API GW → `funding` → RDS 행 잠금(SQL만) / KMS 복호화는 잠금 밖 |
| F6 끝내기 | 06 | 없음 | 신고 트랜잭션 안 즉시 종료 / CronJob → `funding` 조건부 일괄 종료 |
| F4 · F9 공유 · 감사 | 04 · 09 | S2 | 수집기 → CloudFront Function 판별 → API GW → `share` → S2 |
| F10 탈퇴 · 삭제 | 10 | S1-b · S2 | `member` → S1-b, 실패 시 CronJob 재요청, `share` 사진 정리 + CloudFront 무효화 |

### 5.2 동시성 및 동기화

- **동시성 처리 전략**: 같은 펀딩 동시 신고는 `SELECT ... FOR UPDATE`로 펀딩 행을 잠근 뒤 저장 · 합계 · 종료 판단  
- **락 관리**: DB 행 잠금만 사용(분산 잠금 없음). 주기 작업은 조건부 `UPDATE` · `FOR UPDATE SKIP LOCKED`로 중복 실행에도 안전  
- **이벤트 순서 보장**: 이벤트 스트림 없음. 정정 이력은 추가 전용 테이블 + 시각 순. 신고 ID(UUID, 클라이언트 생성) 유일  
  제약으로 재전송 · Retry 중복 제거. 모든 시각은 UTC 저장, 마감 비교는 DB 시각 기준  
- **잠금 시간 제한**: 잠금 구간 안에서는 SQL만 실행. KMS 암 · 복호화와 외부 호출은 트랜잭션 앞 · 뒤에서 함.  
  DB 세션 기본값 `lock_timeout` 2초 · `statement_timeout` 5초 · `idle_in_transaction_session_timeout` 10초  
- **동시성 시험 기대값**: 경우별 합격 기준은 12.4.2 표

---

## 6. 개발 아키텍처 (Development View)

### 6.1 개발 언어 및 프레임워크 선정

#### 6.1.1 백엔드 기술스택

| 서비스 | 언어 | 프레임워크 | 선정이유 |
|----------|------|---------------|----------|
| `member` | Python 3.14 | FastAPI (최신 GA), Pydantic v2 | BACKEND_STACK 고정. 카카오 OAuth · JWT 발급(PyJWT[crypto]) · httpx 동기 클라이언트 |
| `funding` | Python 3.14 | FastAPI (최신 GA), Pydantic v2 | 행 잠금 트랜잭션은 psycopg 3 + psycopg_pool로 명시적 SQL 사용. boto3로 KMS 호출 |
| `share` | Python 3.14 | FastAPI (최신 GA), Pydantic v2 | Pillow로 숨은 정보(EXIF) 제거 · 크기 줄임, boto3로 S3 · CloudFront 무효화 |
| JWT 인가자 | Python 3.14 | AWS Lambda 런타임 (FastAPI 아님) | API Gateway 진입 계층 구성요소. JWT 서명 · 만료 검증만 하는 50줄 내외 함수 |
| (확장) `ai` | Python | FastAPI | v0.1 없음. 도입 시 AI 서비스 Python/FastAPI 원칙 적용(9장) |

- 버전 원칙: 착수(2027년 1월) 시점에 `제품버전참조.md`의 공식 페이지로 최신 GA를 다시 확인함.  
  Python 3.14에서 Pillow · psycopg 등 의존성 휠이 없으면 3.13으로 내림 [아키 판단]  
- 공통 라이브러리: httpx(내부 · 외부 HTTP, 시간 제한 · Retry), pytest(테스트). 서비스 간 코드 import 금지(`package-structure.md`)  
- 휠 확인 대상(Python 3.14): psycopg[binary] · psycopg_pool · Pillow · cryptography(PyJWT ES256 서명) · boto3. 하나라도 없으면 3.13

##### 6.1.1.1 실행 방식 (서비스 3개 공통 결정) [아키 판단, 데브-백 리뷰 반영]

| 항목 | 결정 | 이유 |
|------|------|------|
| 경로 함수 | 동기 `def` (FastAPI가 스레드 풀에서 실행). `async def`는 쓰지 않음 | psycopg · boto3 · Pillow가 모두 동기라 이벤트 루프 막힘이 구조적으로 없음 |
| DB 드라이버 · 연결 풀 | psycopg 3 + `psycopg_pool.ConnectionPool`(Pod당 최소 1 · 최대 5, 얻기 대기 2초) | 하루 수십 건 규모에 충분, 시험 · 디버깅 단순 |
| ORM | 쓰지 않음. 명시적 SQL + 행 → dataclass 변환(`_to_report` 등) | 행 잠금 · `ON CONFLICT` · `SKIP LOCKED`를 SQL 그대로 다룸 |
| HTTP 클라이언트 | `httpx.Client`(동기), 시간 제한 2초 + Retry 1회 | 경로 함수와 같은 실행 방식 |
| 스레드 풀 | FastAPI(anyio) 기본 40 유지. 연결 풀(5)보다 커서 DB 대기는 풀에서 2초 뒤 503(신고는 `SAVE_FAILED`) | 느린 쿼리가 Pod 전체를 막지 않게 함 |
| 마이그레이션 도구 | Alembic(SQL은 `op.execute` 원문). 마이그레이션 Job 이미지에만 설치, 앱 코드는 SQLAlchemy를 import하지 않음 | 현재 DDL(`*-schema.md` 2장)을 버전 0001로 편입. ArgoCD PreSync 훅 Job이 실행(10.2.2) |

- 대안 기각: `AsyncConnectionPool` + `run_in_threadpool` — 처리량 이득이 이 규모에서 없고 동기 · 비동기 혼용 실수 위험이 큼  
- 연결 수 계산: HPA 상한 Pod 14개(4 + 6 + 4) × 5 = 70 + 마이그레이션 2 + 운영자 2 = 74.  
  db.t4g.micro `max_connections` 기본값 약 110(메모리 1GiB 기준 식) 안. 연결 수 80% 경보로 등급 올림 판단(12.1.2)

#### 6.1.2 프론트엔드 기술스택

- **언어**: TypeScript (최신 GA)  
- **프레임워크**: React 19 + Vite(빌드) 단일 페이지 앱(SPA, Single Page Application), React Router, Node.js 최신 LTS(빌드 전용)  
- **주요 연동**: 카카오 JavaScript SDK(로그인 인가 이동 · 카카오톡 공유, 로그인 · 공유 화면에서만 지연 로드 + 무결성 해시 고정)  
- **상태 관리**: 서버 상태는 TanStack Query, 화면 상태는 React 기본 기능만(전역 상태 라이브러리 없음).  
  송금 앱에서 돌아올 때 `visibilitychange` · `pageshow`(뒤로 가기 캐시 복원 포함)로 다시 조회해 본인 화면 2초 반영(NFR-02)  
- **브라우저 저장소 범위**

| 저장소 | 넣는 것 | 수명 · 정리 |
|-------|--------|-----------|
| localStorage | 신고 ID · 수정 토큰 · 진행 단계(초대 토큰별 키) | 펀딩 종료 확인 시 또는 30일 뒤 정리 |
| localStorage | 주인공 JWT | 만료 7일. HttpOnly 쿠키 전환은 도메인 · CORS 자격 증명 영향이 커서 보류(13.2.4) |
| localStorage | 선물 올리기 임시 내용(글자 항목 + 업로드 끝난 `photoKey`만) | 24시간 만료, 완료 시 삭제. 사진 파일 자체는 저장하지 않음 |
| 저장 금지 | 받을 곳(계좌번호 · 송금 링크), 금액 합계, 친구 목록 | NFR-09. 화면을 떠날 때(`pagehide`) 메모리 값도 지움 |

- 저장 실패(사생활 보호 모드 등) 시 메모리로 대체. 아이폰 Safari는 7일 미사용 시 저장소를 지울 수 있어 친구 수정(FR-18)이  
  안 될 수 있음 → 안내 문구 후보로 도그냥에게 넘김(기획 문서는 이 단계에서 고치지 않음)  
- **사진 올리기**: 브라우저에서 긴 변 2048px JPEG로 줄인 뒤 보냄(HEIC 포함, 숨은 정보 제거는 서버가 계속 담당).  
  서버 한도와 같은 값(10MB · 2048px)  
- **카카오톡 안 브라우저 대응**: `100dvh` · 안전 영역, `window.open` 금지, 송금 앱 이동은 `location.href`,  
  외부 브라우저 전환(`kakaotalk://web/openExternal`)은 보조 버튼으로만  
- **스타일**: 팀 확정 브랜딩(wishmoa, `docs/plan/design/uiux/branding/moodboard-final_20261211.html`)의 색 · 글꼴 · 로고를  
  CSS 변수로 옮김(로지 코랄 #F4978E, 페이퍼 #FFF7F5, 차콜 #34312E, 딥로즈 #9E4A43). 무거운 UI 라이브러리 미사용.  
  예전 노랑 스타일 가이드(`style-guide_20261209.md`)는 화면 구성 참고용으로만 씀  
- **선정 이유**  
  1. Static Content Hosting 패턴: 빌드 결과가 정적 파일이라 S3 + CloudFront로 서버 없이 제공(비용 · 3초 목표)  
  2. 링크 미리보기는 서버가 만들어야 하지만 `share` 미리보기 경로가 맡으므로 SSR(Server Side Rendering) 프레임워크가 필요 없음  
  3. 화면 20개 · 모바일 웹 한 종류 규모에 맞는 가벼운 구성. 프로토타입(HTML 20개)의 화면 구조를 그대로 옮기기 쉬움  
  4. 카카오톡 안 브라우저 · 안드로이드 · 아이폰 최근 2개 버전(NFR-20)에서 동작하는 표준 웹 기술만 사용  
- 대안: Next.js(SSR) — 미리보기 메타를 프론트가 직접 만들 수 있으나 서버 실행 환경이 추가로 필요해 제외(ADR-009)

### 6.2 서비스별 개발 아키텍처 패턴

| 서비스 | 아키텍처 패턴 | 선정 이유 |
|--------|---------------|-----------|
| `member` | Layered Architecture (DIP) | BACKEND_STACK 고정. 카카오 연동을 `KakaoAuthPort` 어댑터로 격리해 외부 변경이 업무 코드에 번지지 않음 |
| `funding` | Layered Architecture (DIP) | 펀딩 · 참여 · 수취정보 모듈을 패키지로 나누고 KMS · 설정 저장소를 포트(`KeyCipherPort` · `PolicyConfigPort`)로 격리 |
| `share` | Layered Architecture (DIP) | 사진 처리 · 저장 · CDN 무효화를 `ImageProcessorPort` · `PhotoStoragePort` · `CdnInvalidationPort`로 격리 |

- 계층: presentation(Router) → application(service · ports) → domain, infrastructure는 포트 구현(어댑터)  
- 근거: `docs/design/class/package-structure.md`, `docs/design/class/*-simple.puml`. 다이어그램은 포트 이름 기준으로 기술

### 6.3 개발 가이드라인

- **코딩 표준**: [파이썬 주석 작성 가이드](https://github.com/unicorn-plugins/npd/blob/main/resources/references/python-comment-guide.md)  
- **아키텍처 · 테스트 전략**: [파이썬 Layered Architecture 개발 가이드](https://github.com/unicorn-plugins/npd/blob/main/resources/references/python-layered-architecture-guide.md)  
  (§3 · §4 패키지 구조, §5.8 테스트 전략, §7 설계 점검)  
- 자동 점검: `app/application` · `app/domain`에서 외부 기술(psycopg · httpx · boto3 · Pillow · PyJWT) import 0건  
- CI 정적 도구(버전 고정): ruff(린트 · 형식), mypy(엄격 모드는 domain · application만), import-linter(계층 규칙),  
  pytest · pytest-cov · testcontainers-python. 서비스별 복제한 공통 코드는 `test_common_contract.py`를 3개 서비스에 같은 파일로 두고  
  CI에서 파일 차이 0건 검사

#### 6.3.1 시험 계층 [데브-백 리뷰 반영]

| 계층 | 도구 | 대상 | 실행 |
|------|-----|-----|-----|
| 단위 | pytest + 가짜 포트(메모리 구현) | domain 규칙, application 흐름(가이드 §5.8) | 모든 PR |
| 통합(DB) | pytest + testcontainers-python(PostgreSQL, RDS와 같은 주 버전 이미지) | `Postgres*Repository` · `SqlUnitOfWork` · 마이그레이션 0001 실제 실행, 동시성 · 마감 경계 · `SKIP LOCKED` | 모든 PR (GitHub 호스트 실행기 Docker 사용, @파이프 확인) |
| 계약 | schemathesis 또는 openapi 응답 검증 | API 명세(`api/*.yaml`)와 실제 응답 모양 · `no-store` 헤더 · 친구용 금지 필드 | 모든 PR |
| 프론트 | Vitest + Testing Library, Playwright(모바일 화면 크기), axe | 화면 흐름 F1 ~ F10, 접근성, 수집기 판별 함수 | 모든 PR |
| 규모 · 장애 | k6 + 장애 주입 스크립트 | 12.4.1 · 12.4.3 | 스프린트 3 · 4, 시험 환경(10.2.1) |

- 필수 시험(합격 기준은 12.4): 동시 신고 경합(12.4.2 표 7가지), 마감 경계 · 재기동 따라잡기, 로그 마스킹, 친구용 응답에 금액 필드 없음,  
  목표 금액 역산 방지(ADR-017), 수집기 판별(사람 UA 오판 0건, 7.2.2), 내부 호출 2회 같은 결과(S1-a · S1-b · S2 멱등)  
- 동시성 시험 방법: 스레드 50개가 같은 펀딩에 동시에 커밋한 뒤 펀딩 합계 = 저장된 신고 금액 합, 신고 행 수 = 성공 응답 수 확인  
- 사진 처리 안전장치: 업로드 10MB 상한, `Image.MAX_IMAGE_PIXELS` 4천만 화소, 처리 10초 제한, `share` Pod 메모리 한도 1.5Gi.  
  Pod당 동시 사진 처리 2건(세마포어). 압축 폭탄 · 거대 화소 파일 거부 시험 포함

#### 6.3.2 프론트엔드 기준 [데브-프론트 리뷰 반영]

- 성능 예산: 초대 화면 경로 첫 JS 150KB(gzip) 이하, 화면별 코드 분할(`React.lazy`), 초대 API 조회는 JS 로딩과 병렬,  
  `api.{도메인}` `preconnect`, CORS 사전 요청 `Access-Control-Max-Age` 7200초. CI에서 번들 크기 초과 시 실패  
- 접근성: KWCAG 2.2(WCAG 2.1 AA). SPA 화면 전환 시 문서 제목 변경 · 제목으로 포커스 이동, `eslint-plugin-jsx-a11y` · axe 자동 점검,  
  화면 읽기 낭독은 아이폰 VoiceOver · 안드로이드 TalkBack 수동 확인(스프린트 4)

---

## 7. 물리 아키텍처 (Physical View)

### 7.1 클라우드 아키텍처 패턴

#### 7.1.1 선정된 클라우드 패턴

패턴 정의서의 MVP 패턴 9개를 AWS 제품에 대응시킴

| 패턴 | AWS 구현 | 적용 이유 · 예상 효과 |
|-----|---------|------------------|
| Federated Identity | `member` + 카카오 로그인(OAuth), 자체 JWT | 비밀번호 보관 없음, 가입 마찰 최소 |
| Static Content Hosting | S3(비공개) + CloudFront(OAC, Origin Access Control) | 초대 화면 3초(NFR-01), 서버 비용 0 |
| Rate Limiting | AWS WAF 요청 비율 규칙 RL-01 ~ RL-04 (REST API 단계에 연결) | 받을 곳 반복 열람 · 신고 · 업로드 남용 차단. Redis 불필요 |
| Compute Resource Consolidation | EKS 클러스터 1개 · 노드 3대에 서비스 3개(운영 · 개발), RDS 1개에 스키마 3개 | 구성요소 · 비용 최소 |
| Gateway Routing + Offloading | API Gateway REST API(경로 라우팅, TLS 종료) + Lambda 인가자(JWT 검증) | 서비스는 `X-Member-Id`만 신뢰 |
| Scheduler Agent Supervisor (경량형) | Kubernetes CronJob 1개(`*/5 * * * *`, `concurrencyPolicy: Forbid`) | 단일 트리거 원칙(패턴 정의서 4.2) |
| Health Endpoint Monitoring | Kubernetes 활성 · 준비 점검 + Route 53 상태 확인 + CloudWatch 경보 | 자동 재시작, 99.0% 측정 |
| Retry (시간 제한 포함) | httpx 클라이언트 설정(2초 · 1회), 카카오 토큰 교환 | 일시 오류 흡수 |
| External Configuration Store | Secrets Manager(비밀값) + SSM Parameter Store(한도 · 문구, 변경 이력) | 재배포 없이 설정 변경, 비밀값 코드 분리 |

#### 7.1.2 클라우드 제공자

- **주 클라우드**: AWS, 서울 리전(ap-northeast-2). CloudFront용 인증서만 us-east-1(ACM 규칙)  
- **멀티 클라우드 전략**: 없음. 카카오 연동 외 외부 클라우드 의존 없음  
- **하이브리드 구성**: 없음  
- **프로토타입과의 관계**: 현재 Netlify(정적 배포) + Supabase(함수 · 저장)는 시연용이며 정식 구조가 아님.  
  시범 운영판은 AWS로 새로 구축하고 프로토타입 데이터는 옮기지 않음(ADR-012)

### 7.2 인프라스트럭처 구성

#### 7.2.1 컴퓨팅 리소스

| 구성요소 | 사양 (운영, 시범 운영 기준) | 스케일링 전략 |
|----------|------|---------------|
| 웹서버 | 없음. 웹 앱은 S3 + CloudFront 정적 제공 | CloudFront 관리형 |
| API 진입 | API Gateway REST API(Regional) 1개, 단계 `prod` / `dev` | 관리형. 단계 기본 제한(초당 50 · 순간 100) [검증 전 가설] |
| JWT 인가자 | Lambda 1개(Python, 128MB, 3초 제한), 인가 결과 캐시 300초 | 관리형 |
| 앱서버 | EKS 1개(표준 지원 최신 Kubernetes, Auto Mode), 노드 3대 c6g.large(ARM 2vCPU · 4GiB) 2개 AZ 이상, 사용자 정의 NodePool로 계열 고정(`c6g` · `c7g`, 크기 `large`), 루트 볼륨 20GiB | Pod 수 HPA(CPU 70%), 노드는 Auto Mode 자동(요청 합 초과 시 4번째 노드) |
| `member` Pod | 2개, 요청 0.1 vCPU · 256Mi / 한도 0.5 vCPU · 512Mi | HPA 2 ~ 4 |
| `funding` Pod | 2개, 요청 0.25 vCPU · 512Mi / 한도 1 vCPU · 1Gi | HPA 2 ~ 6 |
| `share` Pod | 2개, 요청 0.25 vCPU · 768Mi / 한도 1 vCPU · 1.5Gi (사진 처리) | HPA 2 ~ 4 |
| 주기 작업 | CronJob 1개, 실행마다 짧은 Pod(`pf/wishmoa-job-trigger`, curl 수준 이미지) 1개 | 해당 없음 |
| 데이터베이스 | RDS for PostgreSQL 18(RDS 지원 최신, 불가 시 17), db.t4g.micro, gp3 20GB, 단일 AZ | 등급 올림(수직), 공개 출시 때 Multi-AZ 전환 |

- 개발 · 검증 환경: 같은 클러스터의 `wishmoa-dev` 네임스페이스 + 클러스터 안 PostgreSQL 컨테이너(영속 데이터 불필요,  
  노드 교체 때 지워져도 시드 스크립트로 다시 채움), API Gateway `dev` 단계. 운영 환경과 RDS · 비밀값 · KMS 키를 공유하지 않음 [아키 판단]  
- 개발 Pod는 복제 1개, 평일 업무 시간(09 ~ 20시) 밖에는 0개(축소 CronJob). 부하 · 장애 주입 시험은 운영 RDS를 쓰지 않고  
  시험 기간에만 만드는 임시 RDS(운영 스냅샷 아님, 시드 데이터)로 함(12.4)  

##### 7.2.1.1 노드 용량 계산 (요청 기준) [파이프 리뷰 반영]

| 네임스페이스 · 구성요소 | CPU 요청 | 메모리 요청 | 비고 |
|------------------|-------:|---------:|-----|
| `wishmoa-prod` 서비스 3개 × 2 | 1.20 | 3.00Gi | 위 표 |
| `wishmoa-dev` 서비스 3개 × 1 + PostgreSQL | 0.85 | 2.00Gi | 업무 시간에만 |
| `argocd` (단일 구성, 고가용 아님) | 0.50 | 1.00Gi | |
| 관측 애드온(CloudWatch 에이전트 · Fluent Bit, 노드당) | 0.30 | 0.75Gi | 3대 합 |
| AWS Load Balancer Controller | 0.10 | 0.25Gi | Auto Mode 내장 기능이 TargetGroupBinding을 지원하면 빠짐 |
| 롤링 배포 여유(`maxSurge` 1, 가장 큰 Pod) | 0.25 | 0.75Gi | |
| **합계** | **3.20** | **7.75Gi** | |

- c6g.large 1대 할당 가능량 약 1.9 vCPU · 3.3GiB(시스템 예약 제외 가정) → 3대 약 5.7 vCPU · 9.9GiB, 메모리 사용률 약 78%.  
  2대(6.6GiB)로는 메모리 요청을 넣을 수 없어 3대가 기준임. 한 AZ 장애 시에는 운영 Pod만 남기고 개발을 0개로 줄임  
- 인스턴스 계열: Auto Mode 기본 NodePool은 c · m · r 계열만 씀 → t4g 가정 폐기. 메모리가 먼저 차므로 다음 등급은 m6g.large
- 서비스 포트: 컨테이너 8080 고정, Kubernetes Service로 구분(`member` · `funding` · `share`).  
  API 명세의 로컬 포트(8081 등)는 로컬 개발용

#### 7.2.2 네트워크 구성

```mermaid
flowchart TB
    User["주인공 / 친구 브라우저"]
    Crawler["링크 미리보기 수집기"]
    subgraph Global["AWS 글로벌"]
        CF["CloudFront<br/>웹 앱 / 사진 / 초대 링크"]
        CFF["CloudFront Function<br/>수집기 판별"]
        R53["Route 53<br/>도메인 / 상태 확인"]
    end
    subgraph Region["ap-northeast-2 서울"]
        WAF["AWS WAF<br/>RL-01 ~ RL-04 + 관리형 규칙"]
        APIGW["API Gateway REST API<br/>경로 라우팅 / TLS"]
        AUTH["Lambda 인가자<br/>JWT 검증"]
        S3W[("S3 웹 앱 버킷<br/>비공개, OAC")]
        S3P[("S3 사진 버킷<br/>비공개, OAC")]
        KMS["KMS<br/>받을 곳 전용 키"]
        SM["Secrets Manager<br/>SSM Parameter Store"]
        ECR["ECR<br/>pf/wishmoa-*"]
        subgraph VPC["VPC 10.0.0.0/16, 2개 AZ"]
            subgraph Pub["공개 서브넷"]
                NAT["NAT Gateway 1개<br/>RDS와 같은 AZ"]
            end
            subgraph Priv["비공개 서브넷 - 앱"]
                VPCL["VPC Link"]
                NLB["내부 NLB<br/>리스너 3개"]
                subgraph EKS["EKS 클러스터"]
                    MEM["member x2"]
                    FUND["funding x2"]
                    SHR["share x2"]
                    CRON["CronJob 5분"]
                end
            end
            subgraph Data["비공개 서브넷 - 데이터"]
                RDS[("RDS PostgreSQL<br/>단일 AZ")]
            end
            S3EP["S3 게이트웨이 엔드포인트"]
        end
    end
    KAKAO["카카오 로그인 API"]
    User --> CF
    Crawler --> CF
    CF --> CFF
    CF --> S3W
    CF --> S3P
    CF -->|"수집기 요청만"| APIGW
    User -->|"api 도메인"| WAF
    WAF --> APIGW
    APIGW --> AUTH
    APIGW --> VPCL
    VPCL --> NLB
    NLB --> MEM
    NLB --> FUND
    NLB --> SHR
    CRON --> MEM
    CRON --> FUND
    CRON --> SHR
    MEM --> FUND
    SHR --> FUND
    MEM --> RDS
    FUND --> RDS
    SHR --> RDS
    SHR --> S3EP
    S3EP --> S3P
    FUND --> NAT
    MEM --> NAT
    NAT --> KAKAO
    NAT --> KMS
    NAT --> SM
```

- 도메인(가정): 웹 앱 `{도메인}`, API `api.{도메인}`. 실제 도메인은 개발 단계에서 정함  
- 초대 링크 `/i/{inviteToken}`: CloudFront Function이 User-Agent로 수집기(카카오톡 · 메신저 미리보기)를 판별해  
  API 오리진의 `/api/v1/share/previews/{inviteToken}`으로 보내고, 사람은 S3의 `index.html`(웹 앱)로 보냄 [아키 판단, ADR-009]  

##### 7.2.2.1 초대 링크 `/i/*` 처리 규칙 [데브-프론트 리뷰 반영]

| 항목 | 결정 |
|-----|-----|
| 판별 방식 | 수집기 토큰 목록과 **토큰 단위 일치**(대소문자 무시). `kakaotalk` 같은 넓은 포함 검사 금지 — 카카오톡 안 브라우저(사람)의 User-Agent에도 `KAKAOTALK`이 들어감 |
| 수집기 토큰 목록(초안) | `kakaotalk-scrap`, `facebookexternalhit`, `Facebot`, `Twitterbot`, `Slackbot-LinkExpanding`, `TelegramBot`, `Discordbot`. 라인 미리보기는 라인 안 브라우저 UA에도 `Line`이 들어가므로 실측 전에는 넣지 않음 |
| 목록 확정 | 스프린트 3에 단톡방 실측(카카오톡 · 라인 · 텔레그램)으로 수집기 실제 UA를 기록하고 목록 확정. 목록은 함수 코드 상수(Terraform 배포) |
| 오판 시험 | 판별 함수 단위 시험: 사람 UA 10종(카카오톡 안 브라우저 안드로이드 · 아이폰, 라인 · 인스타그램 · 페이스북 안 브라우저, 삼성 인터넷, 크롬, 사파리, 네이버 앱, 웨일) 오판 0건 + 수집기 UA 7종 판별 7건 |
| 캐시 | `/i/*` 동작에 관리형 정책 `CachingDisabled` 지정. 같은 주소가 UA에 따라 다른 응답이라 캐시 키 섞임을 원천 차단. 오리진 요청 정책은 `User-Agent` 전달 |
| 오리진 전환 | CloudFront Function(viewer request)의 오리진 변경 기능(`cf.updateRequestOrigin`)으로 수집기만 API 오리진(`api.{도메인}`)으로 보내고 URI를 `/api/v1/share/previews/{inviteToken}`으로 바꿈. 사람은 기본 오리진(S3 웹 앱)에 URI `/index.html` |
| 대안 | Lambda@Edge(origin request) — 기능은 같으나 실행 비용 · 지연 · 배포 리전 제약이 커서 기각. CloudFront Function 오리진 변경이 계정에서 막히면 대체 |

- SPA 깊은 경로: 배포 전체 "사용자 지정 오류 응답(403 · 404 → `index.html`)"은 쓰지 않음(API 오리진 404까지 200 HTML로 바뀜).  
  웹 앱 기본 동작에 CloudFront Function을 붙여 확장자 없는 경로만 `/index.html`로 재작성  
- 응답 헤더 정책(웹 앱 · `/i/*`): `Referrer-Policy: no-referrer`(초대 토큰이 Referer로 새지 않게), CSP(자기 도메인 · `api.{도메인}` ·  
  카카오 SDK 도메인 · 사진 CDN만 허용), `X-Robots-Tag: noindex`(NFR-12), `X-Content-Type-Options: nosniff`.  
  웹 앱은 진입 직후 `history.replaceState`로 주소창의 초대 토큰을 화면 경로 상태로 옮겨 숨김  
- API 경로 라우팅: `/api/v1/members/**` → `member`, `/api/v1/fundings/**` · `/api/v1/invitations/**` → `funding`,  
  `/api/v1/share/**` → `share`. `/internal/**`은 API Gateway에 경로를 만들지 않아 외부에서 닿지 않음  
- 내부 NLB 리스너 3개(포트별 서비스 1개)를 TargetGroupBinding으로 Pod에 연결. NLB · 대상 그룹은 Terraform이 만들고,  
  바인딩은 Auto Mode 내장 부하 분산 기능이 지원하면 그것을, 아니면 AWS Load Balancer Controller(Helm)를 씀(스프린트 1 확인).  
  팀 배포 가이드 예제(NGINX Ingress)와 다른 점은 `/npd:deploy` 단계에서 명시  
- 서비스 간 호출(S1 · S2)과 CronJob 호출은 Kubernetes Service DNS로 클러스터 안에서만 오감  
- 외부로 나가는 통신(카카오 · KMS · Secrets Manager · ECR)은 NAT 1개 경유, S3는 게이트웨이 엔드포인트(무료)

#### 7.2.3 보안 구성

- **방화벽**: 보안 그룹 — NLB는 VPC Link에서만, Pod는 NLB · 클러스터 내부에서만, RDS 5432는 노드 보안 그룹에서만.  
  Kubernetes NetworkPolicy로 `/internal` 호출 주체 제한(`member` · `share` · CronJob → `funding`).  
  Auto Mode는 NetworkPolicy가 기본 꺼져 있으므로 NodeClass `networkPolicy` 설정 + 정책 컨트롤러 활성화를 Terraform에 포함.  
  두 번째 겹: 모든 `/internal/**`은 `X-Internal-Token`(호출 주체별 다른 값, Secrets Manager) 검증 필수 — 운영자 멈춤 경로 포함  
- **WAF**: 리전 Web ACL을 REST API `prod` 단계에 연결. 요청 비율 규칙 RL-01 ~ RL-04(`cache-db-design.md` 3.1, 집계 키  
  "접속 IP + URI 경로", 5분 창), AWS 관리형 규칙(Core rule set, Known bad inputs). 초과 시 429.  
  금액 확인(`amount-check`)은 WAF 규칙 대상이 아님 — IP 재할당으로 우회되므로 서버 쪽 펀딩별 상한(ADR-017)으로 막음.  
  신고 수정 경로는 RL-02("하위 수정 경로")에 포함. 통신사 공유 IP 뒤 동시 진입은 12.4.1 시험으로 한도 확인  
- **DDoS 방어**: AWS Shield Standard(CloudFront · API Gateway 기본 포함, 추가 비용 없음)  
- **VPN/Private Link**: 운영자 접근은 VPN 대신 IAM 인증 + `kubectl`(EKS 접근 항목). RDS 직접 접속은 `kubectl port-forward` 경유  
  임시 접속만 허용. 운영자 멈춤(AFR-FUND-010)도 같은 경로로 `/internal/v1/fundings/{fundingId}/pause` 호출

#### 7.2.4 백업 · 복구

| 대상 | 방법 | 보관 | 근거 |
|-----|-----|-----|-----|
| RDS | 자동 백업(매일) + 시점 복구(PITR) | 7일 | NFR-06 매일 백업 7일, NFR-08 "보관본까지 7일 이내 완전 삭제" |
| S3 사진 | 버전 관리 끔(삭제가 즉시 완전 삭제여야 함) | 사진 보관 기간 정책 | NFR-08 · 23. 사진은 다시 올릴 수 있는 데이터 |
| 설정 · 비밀값 | Parameter Store 변경 이력, Secrets Manager 버전 | 서비스 기본 | 한도 변경 이력 |
| 인프라 | Terraform 코드(Git) + 상태 파일(S3 버킷, 버전 관리 · 암호화, S3 잠금 파일) | 영구 | `terraform apply`로 재구축(10.3) |
| 매니페스트 | Git(매니페스트 저장소) | 영구 | ArgoCD로 재구축 |

- 복구 연습: 시범 운영 전 1회. 시간 기록에 더해 12.4.3의 장애 주입 · 복구 뒤 재적용 시험을 함께 통과해야 합격  
- 백업과 삭제 기한(NFR-08): 자동 백업 7일은 "삭제 뒤 7일 이내 보관본 소멸"과 경계가 같음. 그래서 수동 스냅샷은 만들지 않음  
  (복구 연습 · 시험용 포함). 복구 연습으로 만든 임시 인스턴스는 연습 당일 삭제(최종 스냅샷 없이). 삭제 검증은 12.4.1 NFR-08 행

#### 7.2.5 월 비용 추정 (운영 환경, 서울 리전 정가 기준) [검증 전 가설]

v0.2 재계산 (파이프 리뷰 반영: 노드 3대 상시, 노드 EBS · Container Insights · AZ 간 전송 추가)

| 구성요소 | 산정 기준 | 월 비용(USD) |
|---------|---------|-----------:|
| EKS 클러스터 관리 | 0.10달러/시간 (표준 지원 버전 유지 조건, 10.2.1) | 73 |
| EKS 노드 | c6g.large 3대 상시 × 약 0.077달러/시간 | 169 |
| Auto Mode 관리 비용 | 노드 가격의 약 12% | 20 |
| 노드 루트 볼륨 | gp3 20GiB × 3 | 6 |
| RDS PostgreSQL | db.t4g.micro 단일 AZ + gp3 20GB, 백업은 DB 크기 이내 무료 | 22 |
| 내부 NLB | 1개 + 최소 처리량 | 17 |
| NAT Gateway | 1개 + 공인 IPv4 1개 + 소량 데이터 | 49 |
| API Gateway REST API + Lambda 인가자 | 월 100만 요청 이하 가정, Lambda는 무료 사용량 안 | 4 |
| AWS WAF | Web ACL 1개 + 규칙 6개 + 요청 | 12 |
| CloudFront + S3 | 무료 사용량(월 1TB · 1천만 요청) 안, S3 수 GB(웹 앱 빌드 sha별 보관 포함) | 1 |
| KMS | 고객 관리형 키 1개 + 요청 | 2 |
| Secrets Manager · Parameter Store | 비밀값 8개 내외(내부 호출 토큰 호출 주체별), 파라미터 표준 등급 무료 | 3 |
| ECR | 이미지 수 GB, 수명 주기 정책(최근 30개) | 1 |
| CloudWatch Container Insights | 기본 지표만(향상된 관측 끔) | 20 |
| CloudWatch Logs · 경보 · Route 53 | 로그 수 GB(30일 보관), 경보 15개, 상태 확인 3개, 호스팅 영역 1개 | 10 |
| AZ 간 데이터 전송 | Pod ↔ RDS · 서비스 간 소량 | 2 |
| **합계** | | **약 411 (약 58만 원, 1달러 = 1,400원 가정)** |

- v0.1 대비 +153달러: 노드 2 → 3대 · 계열 변경(t4g → c6g, Auto Mode 포함 68 → 189, +121), 빠졌던 항목(EBS · Container Insights ·  
  전송 · 경보, +32). v0.1 표의 합계 257은 항목 합 258의 오기였음  
- 비교(같은 기준 재계산): ECS Fargate(ARM) — 운영 작업 6개 상시 약 89 + 개발 작업 3개 업무 시간 약 8, EKS 관리 · 노드 · Auto Mode ·  
  노드 EBS · ArgoCD가 빠지고 Container Insights가 줄어 **월 약 230달러(약 32만 원)**. 차이 약 181달러/월(6개월 약 150만 원).  
  대신 주기 작업은 EventBridge Scheduler + ECS 작업, 배포는 ArgoCD 대신 GitHub Actions로 다시 설계(ADR-003)  
- EKS 쪽 줄일 수 있는 항목: 업무 시간 밖 개발 0개로 Auto Mode가 2대로 통합하면 노드 평균 약 2.3대(월 약 -45달러, 위 합계엔 미반영),  
  개발 NodePool을 스폿 용량으로. 1년 약정(Savings Plans)은 시범 기간보다 길어 권하지 않음  
- 공백 기간: 시범 운영이 끝나고 공개 출시 전에는 노드 0개 · RDS 일시 중지(최대 7일 단위)로 낮춤  
- 단가는 서울 리전 정가 근사치 [검증 전 가설]. 스프린트 1 전에 AWS Pricing Calculator로 다시 계산하고 AWS Budgets 경보(예산의 80%)를 둠  
- 서비스 5개 분리안 대비: 배포 단위 · Pod · DB 스키마 연결 수가 줄고, 서비스 간 Saga 구성요소가 없음(패턴 정의서 8장 지표)  
- 수치는 정가 · 사용량 가정이며 개발 단계에서 AWS Pricing Calculator로 다시 계산함

---

## 8. 기술 스택 아키텍처

### 8.1 API Gateway & Service Mesh

#### 8.1.1 API Gateway

- **제품**: Amazon API Gateway REST API(Regional) + AWS WAF + Lambda 인가자  
- **주요 기능**: 인증(주인공 JWT 검증), 경로 라우팅(서비스 3개), 요청 횟수 제한(WAF), TLS 종료, 접근 로그  
- **설정 전략**  
  - 인가자 적용 경로: 주인공 경로(`/api/v1/members/me`, `/api/v1/fundings/**`, 마무리 카드 저장 등 API 명세에서  
    `security`가 있는 작업). 로그인 · 친구 경로(`/api/v1/invitations/**`) · 미리보기 · 공개 문구는 인가자 없음  
  - 인가자는 서명 · 만료 확인 뒤 `sub`(회원 ID)를 반환, 통합 요청 헤더 매핑으로 `X-Member-Id`를 덮어씀  
    (클라이언트가 보낸 같은 이름 헤더는 버림)  
  - 응답 `Cache-Control: no-store`는 서비스가 붙이고 API Gateway 캐시는 켜지 않음(`cache-db-design.md` 3.2)  
  - CORS(Cross-Origin Resource Sharing): 웹 앱 도메인만 허용, 사전 요청 캐시 `Access-Control-Max-Age` 7200초  
  - 접근 로그 형식: 실제 경로(`$context.path`) 대신 경로 틀(`$context.resourcePath`, 예: `/api/v1/invitations/{inviteToken}`)과  
    요청 ID · 상태 · 지연만 남김 → 초대 토큰 · 신고 ID가 접근 로그에 남지 않음. 요청 본문 로그는 끔

#### 8.1.2 Service Mesh

- **제품**: 사용하지 않음  
- **적용 범위**: 해당 없음. 서비스 간 호출이 2가지뿐이라 사이드카 운영이 과함(패턴 정의서 2.2 Sidecar 제외)  
- **트래픽 관리**: 시간 제한 · Retry는 앱의 httpx 설정, 접근 제한은 NetworkPolicy + 내부 호출 토큰

### 8.2 데이터 아키텍처

#### 8.2.1 데이터베이스 전략

| 용도 | 데이터베이스 | 타입 | 특징 |
|------|-------------|------|------|
| 트랜잭션 | Amazon RDS for PostgreSQL 1개 | RDBMS | 스키마 `member`(2) · `funding`(5) · `share`(3) 테이블, 서비스별 DB 계정은 자기 스키마만 접근 |
| 캐시 | 없음 (v0.1) | In-Memory | Redis 할당표는 예약만(`cache-db-design.md` 2장). 요청 제한 카운터는 WAF가 보관 |
| 검색 | 없음 | Search Engine | 검색 기능 없음. 검색 엔진 노출도 차단(NFR-12) |
| 분석 | 없음 (같은 DB의 `activity_log` SQL 추출) | Data Warehouse | 시범 운영 집계는 운영자 SQL(NFR-SYS-090). 읽기 부담이 생기면 Phase 3 재검토 |
| 객체 | Amazon S3 사진 버킷 | Object Storage | 처리된 사진만 `photos/{photo_key}.jpg`, 원본 미저장 |

#### 8.2.2 데이터 파이프라인

```mermaid
flowchart LR
    W["웹 앱"] -->|"사진 원본 업로드"| SH["share<br/>메모리에서 숨은 정보 제거 / 크기 줄임"]
    SH -->|"처리된 사진만"| S3[("S3 사진 버킷")]
    S3 --> CF["CloudFront<br/>읽기 전용 제공"]
    W -->|"보냈어요 신고"| FD["funding<br/>행 잠금 트랜잭션"]
    FD -->|"신고 / 합계 / 상태"| DB[("RDS funding 스키마")]
    FD -->|"받을 곳 암호문"| DB
    FD -->|"측정 기록 추가 전용"| LOG[("activity_log<br/>funding / share")]
    SH -->|"공유 / 카드 측정 기록"| LOG
    LOG -->|"운영자 SQL 추출"| RPT["시범 운영 지표"]
    CRON["CronJob 5분"] -->|"기한 삭제"| FD
    CRON -->|"사진 정리 + CDN 무효화"| SH
```

### 8.3 백킹 서비스 (Backing Services)

#### 8.3.1 메시징 & 이벤트 스트리밍

- **메시지 큐**: 없음 (하루 3.5 ~ 21건 규모, 패턴 정의서 2.2)  
- **이벤트 스트리밍**: 없음. 구독자가 둘 이상 생기면 Phase 3에서 Publisher-Subscriber(Amazon SNS · SQS 또는 EventBridge) 검토  
- **이벤트 스토어**: 없음. 정정 이력은 추가 전용 테이블

#### 8.3.2 스토리지 서비스

- **객체 스토리지**: S3 2개 — 웹 앱 버킷, 사진 버킷. 둘 다 공개 접근 차단 · 목록 조회 차단, CloudFront OAC로만 읽음.  
  사진 키는 무작위 128비트 이상, 응답 헤더 `X-Robots-Tag: noindex`  
- **블록 스토리지**: RDS gp3, EKS 노드 루트 볼륨(Auto Mode 관리). 앱 Pod는 영구 볼륨을 쓰지 않음(무상태)  
- **파일 스토리지**: 없음

### 8.4 관측 가능성 (Observability)

#### 8.4.1 로깅 전략

- **로그 수집**: 앱은 표준 출력에 JSON 로그, EKS CloudWatch Observability 애드온(Fluent Bit)으로 수집. API Gateway 접근 로그  
- **로그 저장**: CloudWatch Logs, 보관 30일(받을 곳 · 토큰은 처음부터 남기지 않으므로 보관 기간과 NFR-08이 충돌하지 않음)  
- **로그 분석**: CloudWatch Logs Insights. 공통 로깅 필터가 계좌번호 패턴 · 송금 링크 · 인가 코드 · JWT · 초대 토큰을 가림.  
  계좌번호 패턴은 하이픈 · 공백 · 전각 숫자를 정규화한 뒤 검사. 422 응답 본문은 입력값을 되울리지 않음(코드 · 문구만)  
- **작업 결과 로그**: 주기 작업 경로는 끝날 때 `{"event":"job_completed","job":"close-expired","processed":n,"overdue_open":m}` 한 줄을  
  남김. 지표 필터로 "마지막 성공" · "마감 지났는데 OPEN" 지표를 만듦(8.4.2). 펀딩 ID 외 식별 정보 없음  
- **복구 재적용용 로그**: 받을 곳 삭제 · 펀딩 종료 · 다 받았어요는 `{"event":"receiver_deleted","fundingId":...}`처럼 펀딩 ID만 남김.  
  DB 시점 복구 뒤 잃어버린 5분 구간의 삭제 · 종료를 다시 적용하는 근거(12.4.3)

#### 8.4.2 모니터링 & 알람

- **메트릭 수집**: CloudWatch 기본 지표(API Gateway 4xx/5xx · 지연, NLB 대상 상태, RDS CPU · 연결 · 저장 공간, WAF 차단 수)  
- **시각화**: CloudWatch 대시보드 1개  
- **알람 정책** → SNS 이메일로 운영자 알림 (NFR-SYS-010 "멈추면 운영자가 알 수 있는 장치")

| 경보 | 조건 | 근거 |
|-----|-----|-----|
| 5xx | 5분 동안 5xx 3건 이상 **그리고** 비율 2% 초과 (요청이 적을 때 1건 경보 · 0건 무의미 방지) | 가디언 |
| 대상 상태 | NLB 비정상 대상 2분 | |
| RDS | CPU 80% 15분, 연결 수 80% (`max_connections` 대비) | 12.1.2 |
| 주기 작업 마지막 성공 | `job_completed` 지표가 작업별로 15분(3주기) 동안 0 → 경보. 데이터 없음도 경보로 처리 | 파이프 |
| 마감 지난 OPEN | `overdue_open`(마감 + 10분 지났는데 OPEN인 펀딩 수) > 0 → 경보 | NFR-03, 가디언 |
| 외부 점검 | Route 53 상태 확인 실패 | |
| 비용 | AWS Budgets 예산의 80% | 7.2.5 |

- 가용성 측정: Route 53 상태 확인 3개 — 웹 앱, `share` 공개 문구 경로(`/api/v1/share/invite-messages`), `funding` 친구 경로  
  (`GET /api/v1/invitations/{시험용 초대 토큰}`, 응답 본문 문자열 일치). 시험용 펀딩은 운영 DB의 종료 상태(CLOSED_DEADLINE) 1건이며  
  측정 기록 집계에서 그 펀딩 ID를 뺌. 보관 기간 정리 전에 운영 절차로 다시 만듦  
- 가동률 계산식: (월 전체 분 − 3개 중 하나라도 실패한 분 − 사전 공지한 계획 점검 분) ÷ (월 전체 분 − 계획 점검 분)  
- 프론트 측정(NFR-01): 서버 지표로는 측정 불가 → 시범 전 실기기 측정(12.4.1). `web-vitals` LCP 수집은 `share` 측정 기록 API에  
  이벤트 추가가 필요해 개발 단계 스프린트 3에서 결정(보류)

#### 8.4.3 분산 추적

- **추적 도구**: v0.1 미도입(서비스 간 호출 2가지). API Gateway 요청 ID를 로그에 함께 남겨 요청 단위로 묶음  
- **샘플링 전략**: 해당 없음  
- **성능 분석**: API Gateway 지연 지표 p95, 규모 흉내 시험(NFR-SYS-020) 결과. Phase 2에 AWS X-Ray · OpenTelemetry 검토

---

## 9. AI/ML 아키텍처

- 기준: AI 서비스 설계서 `docs/design/ai-service-design.md`(마법사, 2026-12-11) 0장 · 1.4 · 16장, 논리 아키텍처 4장.  
  모델 · 프롬프트 · 걸러내기 상세는 AI 서비스 설계서 참조  
- **v0.1 시범 운영판: AI 기능 0개, AI 서비스 0개, 외부 AI API 호출 0개** (PRD 110행, WN-07) [팀 논의, AI-01].  
  지금 만들 코드 · 인프라 · API 키 없음

### 9.1 AI API 통합 전략

#### 9.1.1 AI 서비스/모델 매핑

| 목적 | 서비스 | 모델 | Input 데이터 | Output 데이터 | SLA |
|------|--------|-------|-------------|-------------|-----|
| (v0.1) 없음 | - | - | - | - | - |
| (확장 후보 A, P3-1순위) 사진 · 캡처에서 물건 이름 · 가격 읽기 | `ai` (Python/FastAPI) ← `funding` | Claude Haiku 5.5 1순위(도입 시 다른 제공자 · 자체 OCR과 같은 평가셋 50장으로 재비교) | 처리된 사진(화면용 크기) | 이름 · 가격 · 확신도(구조화 JSON) | p95 3초, 초과 · 실패 시 "직접 쓰기" 폴백 |
| (확장 후보 B, P3-2순위) 나쁜 글 거르기 | `ai` ← `share`(축하 글 저장 시) | Claude Haiku 5.5 1순위 | 걸러내기를 마친 글 | 허용 / 막음 + 사유 | p95 1초, 실패 시 금칙어 규칙 |

- 도입 신호 [검증 전 가설]: A는 선물 올리기 화면 진입 후 이탈 비율 30% 이상(시범 운영 측정, 기준값은 피오 확정),  
  B는 WN-04 축하 글 · 자유 입력 문구를 열기로 결정할 때. 신호가 없으면 도입하지 않음  
- ROI: 비용은 판단 변수가 아님(A · B 모두 첫해 연 1달러 안팎). 판단 변수는 "이탈이 입력 부담 때문인가"이며 이탈 원인  
  인터뷰 2 ~ 3건으로 먼저 확인. 자체 OCR + 규칙이 합격선(이름 80% · 가격 90%)을 넘으면 AI 대신 그 방식 우선  
- 중단 기준: A는 4주 측정에서 이탈 변화 없음 또는 AI 값 수정 비율 50% 초과, B는 오탐 되돌리기 10% 초과  
- 추천 금액(FR-14)은 계산 규칙이라 AI 대상 아님  
- 도입 조건(PRD 14.3) 5개 — 사람이 고칠 수 있음 · 3초 폴백 · 걸러내기 · 사용료 한도 · "AI가 채웠어요" 표시 — 를 모두 지켜야 함.  
  A-1은 "저장하지 않는 제안 조회"라 조건 1(사람이 고침)이 구조로 보장됨 (AI 서비스 설계서 3.1 · 16장)

#### 9.1.2 AI 파이프라인

```mermaid
flowchart LR
    F["funding<br/>선물 정보 채우기 자리<br/>GiftInfoExtractor 포트"] -.->|"A 3초"| A["ai 서비스<br/>확장 후보, v0.1 없음"]
    S["share<br/>축하 글 저장 검증 자리<br/>TextModerator 포트"] -.->|"B 1초"| A
    A -.-> M["걸러내기<br/>B: 전송 전 제거 / A: 출력만"]
    M -.-> B["Circuit Breaker<br/>사용료 한도"]
    B -.->|"HTTPS"| L["외부 LLM API<br/>Claude Haiku 5.5 후보"]
    B -.->|"실패 / 초과"| FB["폴백<br/>직접 쓰기 / 금칙어"]
    A -.-> U[("ai 스키마<br/>사용량 표")]
```

- 점선 전체가 v0.1 범위 밖임. v0.1은 포트 이름만 문서로 예약하고 코드 · 인터페이스를 만들지 않음(논리 아키텍처 4.3)  
- 걸러내기: B(글)는 보내기 전에 계좌번호 · 링크 · 친구 이름을 지움. A(사진)는 보내기 전에 지울 수 없어 출력 걸러내기 + 화면 안내만  
  가능(설계서 5.4). 사진 속 개인정보 위험을 받아들일지는 도입 전 피오 · 인사이트가 결정, 못 받아들이면 자체 OCR  
- 확장 시 보강 대상: 웹 앱 → `funding` "채우기 요청"(`POST .../gift/suggestion`, photoKey 전달) 단계를 외부 시퀀스 02 · 논리 4.2에  
  추가해야 함(설계서 5.2 수정점 1)  
- 물리 배치(확장 단계): 같은 EKS 클러스터에 `pf/wishmoa-ai` 배포, 같은 RDS에 `ai` 스키마 추가(사용량 표),  
  외부 AI API 키는 Secrets Manager에 두고 `ai` 역할만 읽음. 외부 호출은 기존 NAT 경유.  
  제공자는 Anthropic API 직접 또는 Amazon Bedrock 경유를 도입 시 단가 · 지역 · 보관 정책으로 비교

### 9.2 데이터 과학 플랫폼

- **모델 개발 환경**: 없음(자체 모델 학습 계획 없음). 도입 시 평가셋 50장으로 정답률 · p95 지연 · 건당 비용 비교  
- **모델 배포 전략**: 외부 LLM API 호출만. 프롬프트는 설정 저장소(S3 설정 버킷)에 `{promptId}.yaml`로 두고 `ai`가  
  5분 메모리 보관 후 재조회, 코드에는 프롬프트 ID만 둠. 버전 규칙: 문구 수정 = 부 버전, 출력 형식 변경 = 주 버전  
- **모델 모니터링**: 호출 수 · 실패율 · 폴백 비율 · p95 · 사용료(펀딩 1건당 3회, 월 상한 20달러)를 CloudWatch 지표로,  
  `promptId` · `modelUsed`는 측정 기록에 남겨 버전별 비교. 품질 지표(A 수정 비율 목표 30% · 알림 50%, B 되돌리기 비율,  
  형식 검증 실패율)는 설계서 15.1. 지표는 `ai` 서비스가 8.4의 공통 경로(JSON 로그 + 지표 필터)로 내보냄

### 9.3 AI 비용/성능 최적화

- 최소 적합 모델(Haiku 5.5), 생각 끄기 또는 effort `low`, `max_tokens` A 300 · B 50(설계서 4.2), 사진은 처리본만 전송  
- 예상 비용 [검증 전 가설]: A 연 약 1달러 이하, B 연 약 0.4달러(첫해 규모). 공개 출시로 100배 늘어도 연 100달러 수준  
- **AI 응답 캐시: 기본 미사용.** AI 응답 캐시만을 위해 Redis를 두지 않음(절감액이 Redis 1노드 상시 비용보다 훨씬 작음).  
  Redis DB 4는 예약만 유지. 사용료 한도 카운터는 Redis가 아닌 `ai` 스키마 PostgreSQL 표 + 제공자 콘솔 한도로 이중 관리  
- AI 서비스 설계서 18장 캐시 의견 C1 ~ C7은 `cache-db-design.md` 6.2에 반영 완료(ADR-016). A만 캐시 후보이고 키는  
  `ai:response:gift-extract:{promptVersion}:{model}:{hmac(처리된 사진)}`, B는 캐시하지 않음

---

## 10. 개발 운영 (DevOps)

### 10.1 CI/CD 파이프라인

#### 10.1.1 지속적 통합 (CI)

- **도구**: GitHub Actions (소스가 GitHub에 있고 별도 CI 서버 운영이 필요 없음). AWS 인증은 OIDC(장기 키 저장 없음)  
- **빌드 전략**: 서비스별 경로 변경 시에만 해당 이미지 빌드(`on.push.paths`). 다단계 Dockerfile, ARM64 이미지(노드 Graviton)를  
  GitHub ARM 실행기(`ubuntu-24.04-arm`)에서 직접 빌드(QEMU 흉내 실행은 쓸 수 없을 때만) → ECR `pf/wishmoa-{service}:{git-sha}`.  
  ECR 태그 변경 불가(immutable) · 수명 주기 정책(서비스별 최근 30개)  
- **웹 앱 배포 순서**: Vite 빌드 → S3 `builds/{git-sha}/`에 해시 파일 먼저 올림 → `index.html`을 마지막에 교체 → `index.html`만 무효화.  
  이전 해시 파일은 최근 2회 배포분 유지(열려 있는 화면 보호)  
- **테스트 자동화**: 6.3.1 시험 계층(단위 · 통합 testcontainers · 계약 · 프론트), ruff · mypy · import-linter, 번들 크기 예산,  
  이미지 취약점 검사(ECR 기본 검사). 통합 시험은 GitHub 호스트 실행기의 Docker로 PostgreSQL 임시 컨테이너 사용

#### 10.1.2 지속적 배포 (CD)

- **배포 도구**: ArgoCD (클러스터 안 설치, GitOps). CI가 매니페스트 저장소(Kustomize)의 이미지 태그를 갱신하면 ArgoCD가 반영  
- **배포 전략**: Rolling Update(`maxUnavailable: 0`, `maxSurge: 1`). 준비 점검 통과 후 교체. Pod 2개라 중단 없이 교체 가능  
- **개발 → 운영 승격**: 개발에서 확인한 같은 이미지(git-sha)를 `overlays/prod`로 올리는 PR을 워크플로가 만들고,  
  GitHub Environments `prod` 승인 1단계 뒤 병합 → ArgoCD 반영. 이미지는 다시 빌드하지 않음  
- **배포 뒤 점검 · 자동 되돌림**: 반영 뒤 5분 안에 상태 점검(Route 53 3개 + 서비스 `/health`) 실패 또는 5xx 경보가 나면 워크플로가  
  매니페스트 되돌림 커밋을 자동으로 만듦  
- **롤백 정책**: 매니페스트 저장소 이전 커밋으로 되돌림(ArgoCD 동기화). DB 변경은 앞뒤 호환 방식(열 추가 먼저 · 삭제 나중)으로  
  스키마 롤백 없이 앱만 되돌릴 수 있게 함. 웹 앱은 워크플로 입력값으로 이전 sha를 주면 그 빌드의 `index.html`로 교체 + 무효화(자동)

### 10.2 컨테이너 오케스트레이션

#### 10.2.1 Kubernetes 구성

- **클러스터 전략**: Amazon EKS 1개(Auto Mode), 운영 · 개발을 네임스페이스로 분리. 노드 3대(7.2.1.1) · 2개 AZ 이상.  
  Kubernetes 버전은 표준 지원 안에서 유지(연 1 ~ 2회 올림, 운영 계획 15.2). 연장 지원으로 넘어가면 클러스터 비용이 크게 오름  
- **네임스페이스 설계**: `wishmoa-prod`, `wishmoa-dev`, `argocd`, `amazon-cloudwatch`(관측 애드온)  
- **리소스 관리**: 7.2.1 표의 요청 · 한도, 네임스페이스 ResourceQuota, PodDisruptionBudget(서비스별 최소 1개),  
  Pod 2개를 다른 AZ에 배치(topologySpreadConstraints). Pod IAM은 EKS Pod Identity로 서비스별 최소 권한  
- **비밀값**: 추가 구성요소 없이 앱이 Pod Identity + boto3로 Secrets Manager를 기동 때 직접 읽음(Secrets Store CSI Driver ·  
  External Secrets 미사용, 파이프 리뷰 반영). 교체 절차: 새 버전 저장 → 워크플로가 해당 Deployment `rollout restart` →  
  이전 버전은 다음 날 폐기(JWT 서명 키는 검증 쪽 인가자가 이전 · 새 공개 키를 함께 받는 기간 7일)  
- **주기 작업**: `wishmoa-job-trigger` CronJob 1개가 차례로 호출 — `funding` close-expired · purge-receivers · purge-expired,  
  `member` deletion-retry, `share` photo-cleanup. 실패한 호출은 재시도하지 않고 다음 주기에 남은 건 처리(시퀀스 설계와 일치)

##### 10.2.1.1 주기 작업 실행 규칙 [파이프 리뷰 반영]

| 항목 | 값 |
|-----|-----|
| 일정 · 동시 실행 | `*/5 * * * *`, `concurrencyPolicy: Forbid`, `startingDeadlineSeconds: 120` |
| 실행 시간 제한 | Job `activeDeadlineSeconds: 240`(다음 주기 전 끝냄), 호출마다 `curl --max-time 50`, `backoffLimit: 0` |
| 부분 실패 | 스크립트는 `set -e`를 쓰지 않음. 5개 호출을 모두 시도하고 실패 수만 세어 끝에 종료 코드 1 → 하나가 실패해도 나머지는 계속 |
| 처리 상한 | 호출 1회당 `job_batch_size`(설정, 기본 500건). 남은 건 다음 주기 |
| 이력 | `successfulJobsHistoryLimit: 3`, `failedJobsHistoryLimit: 5` |
| 이미지 | `pf/wishmoa-job-trigger:{git-sha}` (ECR, 외부 공개 이미지 직접 사용 금지) |
| 실패 감지 | 각 작업 경로의 `job_completed` 로그 → 지표 필터 → 15분 무성공 경보, `overdue_open` > 0 경보(8.4.2) |

#### 10.2.2 헬름 차트 관리

- **차트 구조**: 앱 매니페스트는 Kustomize(`base` + `overlays/dev` · `overlays/prod`, `/npd:cicd` 표준). Helm은 외부 구성요소  
  (ArgoCD, 필요 시 AWS Load Balancer Controller) 설치에만 사용하고, 그 설치는 Terraform `helm_release`로 함(10.3)  
- **환경별 설정**: overlay별 이미지 태그 · 복제 수 · ConfigMap(비밀값 아닌 설정 참조 이름). 한도 · 문구 값 자체는  
  Parameter Store에서 앱이 읽음(재배포 없이 변경)  
- **의존성 관리**: 서비스 간 기동 순서 의존 없음(S1 · S2 실패 시 대체 동작이 정의됨). DB 스키마 변경은 Alembic Job을  
  ArgoCD PreSync 훅으로 실행(실패 시 앱 반영 중단)

### 10.3 인프라 코드화 (IaC) [파이프 리뷰 반영]

- **도구**: Terraform 1개로 고정(HCL, AWS 공급자). 이유: 팀 배포 표준과 독립적이고 GitHub Actions에서 `plan` · `apply`가 단순함.  
  대안 AWS CDK는 TypeScript 코드로 표현력이 크지만 인프라 담당 1명 · 서비스 수가 적어 이득이 작음  
- **범위**(수동 생성 0개 원칙): VPC · 서브넷 · NAT · 엔드포인트, EKS(Auto Mode · NodePool · NodeClass · NetworkPolicy 설정 · Pod Identity),  
  RDS · 파라미터 그룹(세션 시간 제한 값), S3 2개 · CloudFront · CloudFront Function 2개(수집기 판별 · SPA 경로) · 응답 헤더 정책,  
  API Gateway · VPC Link · NLB · WAF, Lambda 인가자(코드 묶음 포함), KMS · Secrets Manager 틀(값은 넣지 않음) · Parameter Store,  
  ECR, Route 53 · ACM, CloudWatch 경보 · 지표 필터 · 대시보드, AWS Budgets, ArgoCD 초기 설치  
- **상태 파일**: S3 버킷(버전 관리 · 암호화) + S3 잠금 파일(`use_lockfile`). 환경별 디렉터리 `infra/terraform/envs/{dev, prod}`  
- **흐름**: PR → `terraform fmt` · `validate` · `plan`(결과를 PR 댓글로) → 병합 → GitHub Environments `infra-prod` 승인 →  
  `apply`(OIDC 역할, 장기 키 없음). 수동 콘솔 변경은 주 1회 `plan` 차이 검사로 찾아냄  
- **재구축 근거**: RTO 4시간 재구축 = `terraform apply`(새 계정 · 리전 아님, 같은 계정 재생성 기준) + RDS 시점 복구 + ArgoCD 동기화.  
  복구 연습(12.4.3)에서 개발 환경을 지웠다가 다시 만드는 시간도 함께 잼

---

## 11. 보안 아키텍처

### 11.1 보안 전략

#### 11.1.1 보안 원칙

- **Zero Trust**: 서비스는 API Gateway가 넣은 `X-Member-Id`와 내부 호출 토큰만 신뢰. 서비스 포트는 외부 비공개,  
  내부 경로도 토큰 + NetworkPolicy 이중 확인  
- **Defense in Depth**: WAF(요청 제한) → 인가자(JWT) → 서비스(소유자 · 상태 · 수정 토큰 검사) → KMS(복호화 권한) 순  
- **Least Privilege**: 서비스별 IAM 역할(Pod Identity) — `funding`만 받을 곳 키 사용, `share`만 사진 버킷 쓰기 · CloudFront  
  무효화. 서비스별 DB 계정은 자기 스키마만

#### 11.1.2 위협 모델링

| 위협 | 영향도 | 대응 방안 |
|------|--------|-----------|
| 받을 곳(계좌번호 · 송금 링크) 노출 · 대량 수집 | High | KMS 봉투 암호화, 진행 중일 때 보태기 응답에만 복호화, WAF RL-01(10회 / 5분), 로그 마스킹, 기한 삭제 |
| 목표 도달 뒤 헛송금 (종료 반영 지연) | High | 단일 트랜잭션 즉시 종료, 상태 · 받을 곳 캐시 금지(`no-store`) |
| 초대 링크 · 사진 주소 추측, 검색 노출 | Medium | 무작위 128비트 이상 토큰 · 키, `noindex`, S3 목록 차단 |
| 남의 신고 수정 | Medium | 신고별 수정 토큰(HMAC 서명) 일치 확인 |
| 친구가 응답 조합으로 목표 금액을 거꾸로 계산 (NFR-10 · "목표 금액 비노출" 결정) | High | ADR-017: 금액 확인 한 비트 + 공통 확인 금액 + 펀딩별 하루 상한, 금액 범위는 공개 상수만, 친구용 %는 처음 신고 금액 · 본인 제외 · 20 단위(신고 전 % 제거), 수정 3회. 남는 위험은 13.2.5 |
| 초대 토큰이 Referer · 접근 로그로 샘 | Medium | `Referrer-Policy: no-referrer`, `history.replaceState`, 접근 로그는 경로 틀만(8.1.1) |
| 주인공 사칭 · 헤더 위조 | High | 인가자 검증 뒤 `X-Member-Id` 덮어쓰기, 서비스 직접 접근 차단 |
| 신고 · 업로드 남용 | Medium | WAF RL-02 · RL-03, 파일 형식 · 크기(10MB) 검사, 처리 시간 제한 10초 |
| 사진 숨은 정보(위치 · 기기) 유출 | Medium | 저장 전 메모리에서 제거, 원본 미저장(NFR-23) |
| API Gateway 기본 주소 직접 호출로 WAF 우회 | Low | WAF를 CloudFront가 아닌 API Gateway 단계에 직접 연결해 우회 경로 없음(ADR-004) |
| 비밀값 유출 | High | Secrets Manager · Pod Identity, 저장소 · 이미지 · 로그에 비밀값 없음, CI는 OIDC |

### 11.2 보안 구현

#### 11.2.1 인증 & 인가

- **ID 제공자**: 카카오 로그인(OAuth 2.0 인가 코드 방식). 닉네임만 받음, 카카오 토큰은 저장하지 않음  
- **토큰 전략**: 자체 JWT(`sub` = 회원 ID, 만료 7일, 갱신 토큰 없음). `member`가 발급, Lambda 인가자가 검증.  
  서명 키는 Secrets Manager에 두고 개인 키는 `member`(발급)만, 공개 키는 인가자(검증)만 읽음. 서명 방식 ES256(ADR-015 제안)  
- **권한 모델**: 역할 구분이 단순해 RBAC(Role-Based Access Control) 대신 소유자 검사 — 주인공은 자기 펀딩만(`owner_member_id`),  
  친구는 초대 토큰 + 수정 토큰, 운영자는 IAM + `kubectl` 내부 경로

#### 11.2.2 데이터 보안

- **암호화 전략**: 전송 TLS 1.2 이상(CloudFront · API Gateway · RDS 연결). 저장 — RDS · S3 · EBS는 AWS 관리형 키 암호화,  
  받을 곳은 추가로 앱 계층 봉투 암호화(데이터 키로 암호화 → 데이터 키는 KMS 전용 키로 암호화)  
- **키 관리**: KMS 고객 관리형 키 `alias/wishmoa-receiver`(받을 곳 전용, 다른 용도 공유 금지), 자동 교체 1년.  
  키 정책은 `funding` 역할만 암복호화 허용, CloudTrail로 사용 기록  
- **데이터 마스킹**: 주인공 화면은 저장 시점에 계산한 `masked_value`(링크 "연결됨", 계좌 끝 4자리)만 보여 줌.  
  로그 필터 마스킹, 측정 기록에 이름 · 연락처 · 계좌번호 · 링크 · 토큰 컬럼 없음(NFR-21)

---

## 12. 품질 속성 구현 전략

### 12.1 성능 최적화

#### 12.1.1 캐싱 전략

| 계층 | 캐시 유형 | TTL | 무효화 전략 |
|------|-----------|-----|-------------|
| 웹 앱 정적 파일 | CloudFront | 파일 이름 해시 파일 1년, `index.html` 짧게(60초) | 배포 시 `index.html` 무효화 |
| 처리된 사진 | CloudFront | 1일 | 삭제 시 `CdnInvalidationPort`로 무효화, 실패해도 최대 1일 뒤 소멸 |
| 설정값(한도 · 문구) | 서비스 메모리 | 60초 | 만료 후 재조회. Pod별로 최대 60초 다른 값일 수 있어 한도 변경 직후 경계값 시험은 60초 뒤에 함 |
| 초대 링크 `/i/*` | 캐시 끔 (`CachingDisabled`) | - | UA에 따라 응답이 달라 캐시 키 섞임 방지 (7.2.2.1) |
| 초대 화면 · 합계 · 상태 · 받을 곳 | 캐시 금지 | - | 응답 `no-store` (DE-10, NFR-09). 뒤로 가기 캐시 복원(`pageshow` persisted) 시 웹 앱이 다시 조회 · 받을 곳 값은 `pagehide`에서 지움 |
| 미리보기 메타 · 마무리 카드 | 서버 캐시 없음 | - | 수집기 자체 캐시에 맡김 |
| Redis | 없음 (v0.1) | - | Phase 2 재검토 신호는 `cache-db-design.md` 5장 |

#### 12.1.2 데이터베이스 최적화

- **인덱싱 전략**: 초대 토큰 유일 인덱스, 회원별 진행 중 1건 부분 유일 인덱스, 마감 처리용 (상태, 마감 시각) 인덱스,  
  신고 ID 기본 키 (`database/funding-schema.md`)  
- **쿼리 최적화**: 합계는 펀딩 행의 열로 같은 트랜잭션에서 갱신(매번 SUM 하지 않음). 주기 작업은 조건부 일괄 갱신  
- **커넥션 풀링**: psycopg_pool Pod당 최대 5 × Pod 6개 = 30개 + 마이그레이션 · 운영자 4. HPA 상한 Pod 14개면 74개.  
  db.t4g.micro `max_connections` 기본값 약 110 안이며, 실제 값은 스프린트 1에 `SHOW max_connections`로 확인해 이 줄을 고침.  
  연결 수 80% 경보로 등급 올림 판단(6.1.1.1)

### 12.2 확장성 구현

#### 12.2.1 오토스케일링

- **수평 확장**: HPA(CPU 70%) — `member` 2 ~ 4, `funding` 2 ~ 6, `share` 2 ~ 4. 노드는 EKS Auto Mode가 자동 추가  
- **수직 확장**: RDS 등급 변경(micro → small → medium), Pod 한도 조정. VPA(Vertical Pod Autoscaler)는 미사용  
- **예측적 스케일링**: 미사용. 생일 시즌 · 연말 등 패턴은 공개 출시 뒤 측정

#### 12.2.2 부하 분산

- **로드 밸런서**: API Gateway → VPC Link → 내부 NLB → Pod(IP 대상). 서비스 간은 Kubernetes Service  
- **트래픽 분산 정책**: NLB 라운드 로빈, Pod는 2개 AZ에 분산  
- **헬스체크**: Pod 활성 · 준비 점검(`/health` 내부 경로, 상세 정보 없음), NLB 대상 상태 확인, Route 53 외부 상태 확인

### 12.3 가용성 및 복원력

#### 12.3.1 장애 복구 전략

- **Circuit Breaker**: v0.1 미적용(Phase 2). 외부 동기 의존이 카카오 로그인 하나이고 친구 흐름은 영향받지 않음  
- **Retry Pattern**: S1 · S2 · 카카오 토큰 교환에 시간 제한 2초 + 1회. 재시도 대상은 멱등 호출만, 신고는 신고 ID로 중복 방지.  
  멱등 근거: S1-a · S2는 조회(GET), S1-b 탈퇴 삭제는 "없으면 0건 삭제"로 같은 결과. 시험 "같은 내부 요청 2회 → 결과 동일"(6.3.1)  
- **Bulkhead Pattern**: 별도 자원 풀 없음. 사진 처리를 `share`로 떼고 Pod 자원 한도로 기본 격리(패턴 정의서 2.2)  
- **대체 동작**: S1-a 실패 → 홈 이동, S2 실패 → 기본 미리보기 카드, S1-b 실패 → 삭제 대기 후 주기 재요청

#### 12.3.2 재해 복구

- **백업 전략**: RDS 자동 백업 매일 + 시점 복구 7일(7.2.4). 인프라는 Terraform, 매니페스트는 ArgoCD로 재구축(10.3)  
- **복구 뒤 재적용**: 시점 복구는 최대 5분 전 상태로 돌아가므로, 그 사이 지운 받을 곳이 되살아나거나 종료된 펀딩이 OPEN으로  
  돌아갈 수 있음 → 트래픽을 열기 전에 ① API Gateway 단계 요청 제한 0(점검 응답) ② 주기 작업 5개 즉시 실행 ③ CloudWatch 앱 로그의  
  `receiver_deleted` · `funding_closed` · `receipt_confirmed` 이벤트(복구 시점 이후 범위, 펀딩 ID만)를 재적용 스크립트로 다시 적용  
  ④ 12.4.3 확인 쿼리 통과 뒤 트래픽 재개. 책임: 파이프(절차 · 스크립트 저장소 관리), 실행은 복구 연습 때 자동 스크립트로  
- **RTO/RPO**: RTO 4시간, RPO 최대 5분(시점 복구 간격). "저장됨" 기록 유실 0건 목표에 대해 단일 AZ의 남은 위험은 15.1 참고  
- **DR 사이트**: 없음(99.0% 목표, 비용 우선). AZ 장애 시 다른 AZ에 시점 복구로 새 인스턴스를 만들고 연결 정보 교체.  
  공개 출시(99.5%) 때 RDS Multi-AZ 전환(월 약 20달러 추가)

### 12.4 비기능 요구사항 시험 기준 [가디언 리뷰 반영]

- 시험 환경: 부하 · 장애 주입은 운영과 분리된 시험 기간 전용 환경(개발 네임스페이스 + 임시 RDS db.t4g.micro, 같은 Terraform 모듈)에서 함.  
  운영 RDS에서는 하지 않음. 시점 복구 시험만 운영 백업으로 새 인스턴스를 만들어 함(운영 인스턴스는 건드리지 않음)  
- 표의 "시점": S3 = 스프린트 3 완료 기준, S4 = 스프린트 4(시범 운영 시작 판단) 완료 기준, 상시 = 모든 PR 또는 운영 경보

#### 12.4.1 NFR별 합격 기준 · 측정 · 시험

| NFR | 합격 기준 | 측정 위치 | 시험 종류 | 시점 |
|-----|---------|---------|---------|-----|
| NFR-01 초대 화면 3초 | 실기기 5대(안드로이드 3 · 아이폰 2) × 카카오톡 안 브라우저 × 휴대폰 데이터(LTE, 와이파이 끔) × 각 10회, 링크 탭 → 선물 정보 표시가 3초 이내인 비율 90% 이상 | 화면 녹화 프레임 계산(수동) + Playwright 느린 4G 흉내 보조 | 실기기 수동 측정 | S4 |
| NFR-02 본인 화면 2초 | 신고 · 수정 · 정정 응답 p95 1초 이하 + 화면 반영까지 2초 이내 100건 중 95건 이상 | API GW 지연 p95, Playwright 타이머 | 자동 E2E | S3 |
| NFR-03 종료 시점 | 목표 도달: 신고 응답 `closed: true`와 같은 트랜잭션(받을 곳 조회 즉시 409). 마감 종료: 마감 + 10분 이내 100%. 30분 중단 뒤 재기동 시 첫 주기에 모두 처리 | `overdue_open` 지표, 통합 시험 | 통합(testcontainers) + 재기동 시험 | S3 |
| NFR-04 화면 이동 · 복귀 | 링크 → "보냈어요" 화면 이동 4번 이하, 송금 앱 왕복 · 429 응답 뒤에도 고른 금액 · 버튼 유지 | Playwright | 자동 E2E | S3 |
| NFR-05 가용성 | 월 99.0% 이상(8.4.2 계산식) | Route 53 상태 확인 3개 | 운영 측정 | 상시 |
| NFR-06 유실 0건 · RTO | "저장됨" 표시 뒤 유실 0건, 복구 4시간 이내 | 12.4.3 | 장애 주입 · 복구 연습 | S4 |
| NFR-08 삭제 | 다 받았어요 즉시, 종료 + 7일 기한에 삭제 뒤 DB · 앱 로그 · API GW 접근 로그 · `activity_log` 검색 0건, 보관본은 삭제 + 7일 뒤 시점 복구 불가 | SQL · Logs Insights 검색 | 통합 + 운영 점검 쿼리 | S4 |
| D-14 보관 정리 | 작성 중 30일 지난 펀딩 행 · 받을 곳 · 신고 0건, 보관 기간 지난 CLOSED_* · PAUSED가 PURGED이고 생일 · 선물 이름 · 별명 NULL, 시각이 모두 그 달 1일 00:00(KST), 금액 합계 유지 | SQL 점검 쿼리 | 통합(testcontainers) | S4 |
| NFR-09 받을 곳 노출 | 종료 · 멈춤 · 인원 상한 뒤 받을 곳 응답 0건, 응답 `no-store`, 뒤로 가기 복원 시 받을 곳 미표시 | 계약 시험, 실기기 | 계약 + 수동 | S3 |
| NFR-10 개별 금액 · 목표 비노출 | 친구용 응답에 금지 필드 0건, 12.4.4 역산 시험 합격 | 계약 시험, 역산 시험 스크립트 | 자동 | 상시 |
| NFR-12 검색 노출 | 웹 앱 · 초대 · 사진 응답 `X-Robots-Tag: noindex` 100%, 목록 · 검색 경로 0개 | 응답 헤더 검사 | 자동 | S3 |
| NFR-13 돈 경유 | 결제 · 충전 API 0개 | API 명세 검사 | 자동 | 상시 |
| NFR-17 규모 | 동시 OPEN 300건 × 펀딩당 친구 50명, 마감 몰림(같은 분 마감 100건)에서 5xx 0.1% 이하 · p95 1초 이하 · `overdue_open` 0 | k6, CloudWatch | 규모 흉내 (NFR-SYS-020) | S4 |
| NFR-23 사진 숨은 정보 | 위치 · 기기 정보가 든 시험 사진 20장 처리 뒤 EXIF 0건 | 처리 결과 검사 | 통합 | S3 |
| 로그 마스킹 | 계좌번호(하이픈 · 공백 · 전각 숫자 변형 포함) · 송금 링크 · 토큰이 앱 로그 · 접근 로그에 0건, 422 본문 입력값 되울림 0건 | Logs Insights | 통합 | S3 |
| WAF 공유 IP | 같은 IP에서 50명 동시 진입(초대 조회 · 받을 곳 · 신고) 시 정상 흐름 429 0건, 429 나면 웹 앱 상태 유지 | k6 | 규모 흉내 | S4 |

- NFR-17 부하 모양: 동시 OPEN 300건을 미리 만들고, 친구 50명이 초대 조회 → 금액 확인 → 받을 곳 → 신고 순서를 5분 안에 고르게,  
  그중 10건은 마감 1분 전에 몰아서 신고. 시험 환경 RDS는 운영과 같은 등급

#### 12.4.2 동시성 시험 기대값

| 경우 | 기대값 |
|-----|-------|
| 같은 신고 ID 동시 재전송 2건 | 신고 1행, 두 응답 모두 같은 수정 토큰, 합계 1회만 더함 |
| 목표 도달 신고 2건 동시 | 종료 기록 1회(CLOSED_GOAL), 앞 건 201 `closed: true`, 뒤 건 409 `FUNDING_CLOSED`(저장 안 함), 합계 = 저장된 신고 합 |
| 같은 펀딩 동시 신고 50건 | 성공 응답 수 = 신고 행 수, 합계 = Σ저장 신고, 데드락 · 5xx 0건 |
| 마감 시각 ±1초 신고 vs 주기 작업 종료 | 마감 전(DB 시각 기준) 커밋 건만 저장, 마감 뒤 건 409. 종료 1회, 합계 = Σ저장 신고 |
| 신고 수정(감액)과 새 신고 동시 | 둘 다 행 잠금 순서대로 반영, 합계 = 최종 신고 금액 합. 감액 뒤 목표 미달이면 OPEN 유지 |
| 50번째 · 51번째 참여자 동시 | 1건 201, 1건 409 `PARTICIPANT_LIMIT`, 친구 신고 수 50 |
| 종료 커밋 직후 받을 곳 조회 | 409 `FUNDING_CLOSED`, 받을 곳 값 0건 |
| 운영자 멈춤과 목표 도달 신고 동시 | 먼저 잠근 쪽만 반영. 최종 상태가 PAUSED면 신고 404, CLOSED_GOAL이면 멈춤 409 `FUNDING_NOT_OPEN`. 어느 쪽이든 받을 곳 숨김 |
| 같은 신고 수정 4회 연속 | 3회 200, 4회째 409 `EDIT_LIMIT_REACHED`, `edit_count` 3 |

#### 12.4.3 장애 주입 · 복구 시험

| 시험 | 방법 | 합격 기준 |
|-----|-----|---------|
| 신고 중 Pod 강제 종료 | 신고 부하 중 `funding` Pod 삭제 50회 | 웹 앱에 "저장됨"이 보였는데 DB에 없는 신고 0건. 실패한 건은 같은 신고 ID 재전송으로 저장 |
| 신고 중 DB 연결 끊김 | 시험 RDS 재부팅 · 보안 그룹 차단 | 커밋 실패는 503 `SAVE_FAILED`로만 응답, "저장됨" 표시 0건, 복구 뒤 재전송 성공 |
| 시점 복구 + 재적용 | 받을 곳 삭제 · 종료 · 다 받았어요를 만든 직후 그 이전 시점으로 복구 → 12.3.2 재적용 절차 실행 | 재적용 뒤 삭제된 받을 곳 0건 되살아남, 종료 펀딩 OPEN 0건, `overdue_open` 0 |
| 브라우저 재전송 회복 | 복구로 사라진 신고를 친구 브라우저 저장소의 신고 ID로 재전송 | 유실 0건(재전송 뒤 합계 = 복구 전 합계) |
| 주기 작업 멈춤 | CronJob 30분 중지 | 15분 무성공 경보 발생, 재개 첫 주기에 마감 지난 펀딩 모두 종료 |
| 인프라 재구축 | 개발 환경을 Terraform으로 지우고 다시 만듦 | 4시간 안에 F1 ~ F10 흐름 통과, 걸린 시간 기록 |

#### 12.4.4 목표 금액 역산 시험 (ADR-017)

- 공격 모형: 친구 1명(초대 토큰 + 브라우저 저장소 초기화 반복), 금액 확인 · 요약 조회 무제한 시도(서버 상한까지),  
  신고 1건 + 수정 3회, 예상 인원은 모름(추천 금액은 보되 인원을 알고 곱하는 추정은 남는 위험으로 따로 기록)  
- 방법: 시험 스크립트가 위 응답을 조합해 목표 금액을 추정. 목표 금액 5만 ~ 100만 원 펀딩 40건, 모인 정도 0 ~ 90% 고르게  
- 판정 용어: "확신 성공" = 응답만으로 남은 목표 후보 범위 전체가 ±10% 폭 안에 듦(공격자가 맞혔다고 알 수 있음).  
  "점 추정 적중" = 후보 범위의 가운데 값이 실제와 ±10% 안(운으로 맞힌 경우 포함).  
  친구용 %를 아예 없애도 20만 ~ 100만 원 범위에서 가운데 값을 찍으면 적중이 생김(설계 시뮬레이션 40건 중 5건) →  
  점 추정 적중 0건은 어떤 설계로도 불가능하여 기준선 비교로 판정함
- 합격 기준 (목표 금액 20만 원 이상, 공통 확인 금액의 2배 이상 펀딩)  

| # | 시험 케이스 | 합격 기준 |
|---|-----------|---------|
| 1 | 전체 조합(금액 확인 · 요약 · 신고 · 수정), **200건 표본** | 확신 성공 0건. 점 추정 적중은 친구용 %를 뺀 기준선(같은 200건) + 25건 이하 (가디언 2차 재리뷰) |
| 5 | 가짜 신고 여러 건(저장소를 지운 같은 친구, 신고 2 · 3건) | 합격 판정 대상 아님. 필요한 신고 수와 성공률을 측정해 13.2.5에 기록 (가디언 측정: 2건 적중 15 / 40 · 확신 1, 3건 이상 확신 2) |
| 2 | **본인 수정 경로**(가디언 재리뷰): 요약 → 신고 1건 → 수정 3회, 매 단계 수정 토큰 있는 요약과 저장소를 지운 토큰 없는 요약을 모두 조회 | 수정 전후 친구용 `progressPercent` 변화 0건(신고 · 수정 응답, 토큰 있는 요약, 토큰 없는 요약 모두) |
| 3 | 본인 신고 직후 | 신고 응답 · 토큰 있는 요약의 %가 신고 전 요약과 같음 100% |
| 4 | 틀린 `X-Report-Id` · `X-Edit-Token`으로 요약 조회 | 403 없이 토큰 없는 요청과 같은 응답 100%(토큰 판별기 없음) |

- 20만 원 미만은 FR-15 50% 확인 자체가 주는 정보라 0건을 보장할 수 없음 → 성공률을 측정해 남는 위험(13.2.5)에 기록.  
  가짜 신고를 여러 건 만드는 모형은 합격 기준 밖(주인공 목록에 드러남)이며 필요한 신고 수를 측정해 기록
- 설계 단계 시뮬레이션 (2026-12-11, `docs/design/review/inv_after.py`, 가디언 `inv.py`의 탐색 방식 그대로, 목표 20만 ~ 100만 원 40건)  

| 규칙 | 친구가 얻는 % 관측 | 점 추정 적중 | 확신 성공 |
|-----|-----------------|-----------|---------|
| 보완 전(ADR-017 v0.2) | 4회(신고 1 + 수정 3) | 29 / 40 | 21 / 40 |
| 권장안 ①만(본인 제외) | 4회(토큰 없는 요약으로 우회) | 29 / 40 | 21 / 40 |
| 채택(① + 처음 신고 금액 + 20 단위) | 1회(신고 직후 토큰 없는 요약) | 6 / 40 | 0 / 40 |
| 기준선(친구용 % 없음) | 0회 | 5 / 40 | 0 / 40 |

  같은 방식 200건(다른 씨앗): 채택 47 / 200 · 확신 0, 기준선 28 / 200 · 확신 0. 실제 서버 대상 시험은 스프린트 3(12.4.1 S3 행)  
- 기준선 산출 방법 (가디언 재현용, `python -I docs/design/review/inv_after.py`, 200건은 `--robust`)  
  - 펀딩 표본: `random.seed(1)` 뒤 40회 반복으로 목표 T = 20만 ~ 100만 원(1만 원 간격 균등), 모인 비율 s = 0 ~ 0.9 균등.  
    200건 표본은 `random.seed(7)`. 가디언 `inv.py`와 같은 씨앗 · 같은 순서라 보완 전 29 / 40이 그대로 재현됨  
  - 공격자 가정: 후보 T는 20만 ~ 100만 원 5천 원 간격, 남의 합계 비율은 0.005 간격 격자. 관측마다 펀딩을 종료시키지 않는  
    안전한 금액 중 후보 범위를 가장 많이 줄이는 금액(1천 원부터 4천 원 간격)을 고름. 추정값 = 남은 후보 최솟값 · 최댓값의 기하 평균  
  - 기준선 = 같은 표본 · 같은 판정에서 관측 0회(친구용 % 미공개). 채택안 = 20 단위 구간 · 관측 1회  
  - 허용 오차: 40건 표본은 1건 차이가 2.5%p라 씨앗에 따라 흔들려 쓰지 않음. 가디언 2차 재리뷰(2026-12-11)에 따라  
    **200건 표본, 확신 성공 0건, 적중 ≤ 기준선 + 25건**으로 확정 (재현: 채택 47 / 200, 기준선 28 / 200, 차이 19).  
    20 단위를 10 단위로 바꾸면 적중 16 / 40으로 올라가므로 20 단위는 필수 조건

---

## 13. 아키텍처 의사결정 기록 (ADR)

### 13.1 주요 아키텍처 결정

상태: 승인 = 앞 설계 산출물에서 이미 정한 것을 옮겨 적음 / 제안 = 이 문서가 처음 정함(리뷰 대상) /  
확인 필요 = 앞 산출물 또는 팀 표준과 함께 다시 봐야 함

| ID | 결정 사항 | 결정 일자 | 상태 | 결정 이유 |
|----|-----------|-----------|------|-----------|
| ADR-001 | 서비스 3개(`funding`에 펀딩 · 참여 · 수취정보 통합) | 2026-12-11 | 승인 (패턴 정의서 1.4) | 합계 · 종료 단일 트랜잭션, 분산 트랜잭션 회피 |
| ADR-002 | Python/FastAPI, Layered Architecture + DIP | 2026-12-11 | 승인 (Phase 0) | BACKEND_STACK 고정, 외부 연동을 포트로 격리 |
| ADR-003 | 컴퓨트 Amazon EKS 클러스터 1개(Auto Mode, 노드 c6g.large 3대) | 2026-12-11 | 제안 · 담당자 판단 필요(예산) | 팀 배포 표준(Kubernetes · ArgoCD)과 일치. v0.2 재계산으로 ECS Fargate보다 월 약 181달러 비쌈(411 vs 230) |
| ADR-004 | API 진입 REST API + WAF 직접 연결 + Lambda 인가자 | 2026-12-11 | 제안 | WAF 요청 비율 규칙을 우회 경로 없이 적용, Redis 불필요 |
| ADR-005 | RDS for PostgreSQL 1개 · 단일 AZ · 서비스별 스키마 | 2026-12-11 | 승인 (패턴 정의서 7장) + 제품 제안 | 99.0% 목표에 비용 우선, 자동 백업 7일 = NFR-06 · 08 |
| ADR-006 | v0.1 Redis 없음, 요청 제한은 WAF | 2026-12-11 | 승인 (`cache-db-design.md` 7장) | 공유 상태가 카운터뿐. 진입 구성이 WAF 연결 가능(ADR-004)이라 4장 조건부 Redis 미적용 |
| ADR-007 | 메시지 브로커 없음, 주기 작업은 Kubernetes CronJob 1개 | 2026-12-11 | 승인 (패턴 정의서 4.2) + 제품 제안 | 단일 트리거 · 멱등. 클러스터 안 내부 경로 호출이라 외부 노출 없음 |
| ADR-008 | 받을 곳 KMS 전용 키 봉투 암호화 | 2026-12-11 | 승인 (`database/funding.md`) | NFR-09, 키 사용 권한을 `funding`에 한정 |
| ADR-009 | 웹 앱 React + TypeScript + Vite SPA, 미리보기는 CloudFront Function 판별(토큰 단위 일치 · `/i/*` 캐시 끔 · 오리진 변경) | 2026-12-11 | 제안 (데브-프론트 리뷰 반영) | 정적 제공으로 3초 · 비용 목표, SSR 서버 불필요 |
| ADR-010 | 결제 · 정산 · 돈 보관 구성요소 없음 | 2026-12-11 | 승인 (PRD 3.3, NFR-13) | 전자금융 · 선불 충전금 규제 대상이 되지 않음 |
| ADR-011 | v0.1 AI 서비스 없음 | 2026-12-11 | 승인 (PRD WN-07) | 확장 후보만 9장에 기록 |
| ADR-012 | 프로토타입(Netlify + Supabase)은 시연용, AWS로 새로 구축 | 2026-12-11 | 제안 | 정식 구조 요구(KMS · WAF · 백업)를 만족하지 않음. 옮길 운영 데이터 없음 |
| ADR-013 | CI GitHub Actions + CD ArgoCD(Kustomize), 같은 이미지 승격 + 승인 1단계 | 2026-12-11 | 제안 | `/npd:cicd` 표준, CI 서버 운영 불필요 |
| ADR-014 | NAT Gateway 1개를 RDS와 같은 AZ에 둠 | 2026-12-11 | 제안 | 그 AZ 장애는 이미 DB 장애라 NAT 이중화 효과가 작음. 월 약 45달러 절감 |
| ADR-015 | JWT 서명 방식 ES256 | 2026-12-11 | 제안 (개발 착수 전 데브-백 확정) | 아래 13.2.4 |
| ADR-016 | AI 응답 캐시 미사용, 사용료 한도는 `ai` 스키마 표 + 제공자 한도 | 2026-12-11 | 승인 · 반영 완료 (아키 작성, 마법사 멀티 리뷰 승인 2026-12-11. 근거: AI 서비스 설계서 14.2 · 18장 → `cache-db-design.md` 6.2) | 절감액이 연 1달러 미만. B는 캐시 안 함, A 키에 프롬프트 버전 · 모델 · 처리된 사진 HMAC, 폴백 결과 저장 금지 |
| ADR-017 | 친구용 응답의 목표 금액 역산 방지 | 2026-12-11 | 제안 · 담당자 판단 필요(기획 규칙 2건 + 친구용 % 표시 1건) | 아래 13.2.5. 가디언 리뷰 [높음] |
| ADR-018 | 인프라 코드화 Terraform, `plan` PR · `apply` 승인 뒤 GitHub Actions | 2026-12-11 | 제안 | 수동 배포 금지 원칙, RTO 4시간 재구축 근거(10.3). 파이프 리뷰 [높음] |
| ADR-019 | 백엔드 실행 방식: 동기 `def` + psycopg_pool, ORM 없음, 마이그레이션 Alembic(SQL 원문) | 2026-12-11 | 제안 | 동기 라이브러리만 쓰므로 이벤트 루프 막힘 없음, 시험 단순(6.1.1.1). 데브-백 리뷰 [높음] |

### 13.2 주요 ADR 상세

#### 13.2.1 ADR-003: 컴퓨트 플랫폼

| 후보 | 장점 | 단점 |
|------|------|------|
| **Amazon EKS (Auto Mode)** | 패턴 정의서의 "작은 클러스터 · Pod 2개 · CronJob"과 그대로 맞음, `/npd:deploy` · `/npd:cicd`(ArgoCD · Kustomize) 표준, 노드 관리 부담 낮음 | 월 약 411달러(관리 73 + 노드 3대 189 + ...), Kubernetes 학습 · 운영 부담 |
| Amazon ECS Fargate | 월 약 230달러(약 181달러 절감), 서버 관리 없음 | 팀 배포 표준과 다름(ArgoCD 미사용), 주기 작업은 EventBridge Scheduler + ECS 작업, 배포는 GitHub Actions로 다시 설계 |
| AWS App Runner | 가장 단순 | 서비스 간 내부 호출 · 주기 작업 · 세밀한 네트워크 통제가 약함 |
| AWS Lambda (서비스 전체) | 사용량 비례 비용 최저 | 사진 처리 · 행 잠금 트랜잭션 · DB 연결 관리(RDS Proxy 추가)에 맞추기 위한 재설계 필요 |

- 결정: EKS (제안). 근거는 앞 산출물 · 팀 표준과의 일치(파이프 리뷰도 EKS 유지 권고), 확장 단계 `ai` 서비스도 같은 클러스터에 추가 가능  
- 트레이드오프(v0.2 재계산): 차이가 월 약 80달러 → 약 181달러(6개월 약 150만 원)로 커짐. 전환 비용은 배포 매니페스트 ·  
  주기 작업 트리거 · CD 재설계(개발 약 1 ~ 2주 추정)이며 서비스 코드 · 이미지 · Terraform 대부분은 그대로  
- **담당자 판단 필요(피오)**: 시범 운영 월 예산 상한. 기준 — 상한이 약 58만 원(EKS 재계산값) 이상이면 EKS 유지,  
  그 아래면 ECS Fargate로 바꿈. 정해지기 전까지 문서는 EKS 기준으로 둠

#### 13.2.2 ADR-004: API 진입 구성

| 후보 | 장점 | 단점 |
|------|------|------|
| **REST API + WAF + Lambda 인가자** | WAF를 API에 직접 연결(우회 경로 없음), "IP + URI 경로" 비율 규칙 그대로 사용, 대칭 · 비대칭 서명 모두 검증 가능 | Lambda 함수 1개 추가, VPC Link가 NLB 필요 |
| HTTP API + JWT 인가자 (앞단 CloudFront + WAF) | 인가자 코드 없음, 요청 단가 낮음 | WAF를 HTTP API에 직접 못 붙여 API 기본 주소 직접 호출 시 요청 제한 우회, JWKS 공개용 비대칭 서명 필수 |
| 클러스터 안 게이트웨이(예: Kong · NGINX) | 비용 낮음, 세밀한 설정 | 요청 제한 카운터 저장소(Redis, `cache-db-design.md` 4장) 필요, 게이트웨이 운영 부담 |

- 결정: REST API + WAF + Lambda 인가자 (제안). 받을 곳 반복 열람 제한(NFR-09)을 확실히 지키는 것을 우선함

#### 13.2.3 ADR-009: 웹 앱과 링크 미리보기 경로

| 후보 | 장점 | 단점 |
|------|------|------|
| **SPA 정적 제공 + CloudFront Function 수집기 판별** | 서버 없이 3초 목표, `share` 미리보기 API(`/api/v1/share/previews/{inviteToken}`) 그대로 사용 | User-Agent 목록 관리 필요(새 메신저 수집기 추가 시 갱신) |
| Next.js SSR | 미리보기 메타를 화면 서버가 직접 만듦 | Node 실행 환경 추가(비용 · 운영), `share` 미리보기 API와 역할 중복 |
| 모든 초대 링크를 `share`가 HTML로 응답 | 판별 로직 불필요 | API 명세("사람 요청은 이 경로를 타지 않음")와 다름, 웹 앱 진입이 API를 거쳐 느려짐 |

- 결정: SPA + CloudFront Function (제안). 판별은 수집기 토큰 단위 일치, `/i/*` 캐시 끔, 오리진 전환은 CloudFront Function  
  오리진 변경 기능(Lambda@Edge 기각: 비용 · 지연). 상세 7.2.2.1, 토큰 목록은 스프린트 3 실측으로 확정

#### 13.2.4 ADR-015: JWT 서명 방식 (제안: ES256)

- 배경: 클래스 설계(`member.puml`)는 `jwt_signing_key: str` 하나만 정하고 방식은 적지 않음  
- 후보: HS256(대칭 키를 `member` · 인가자가 공유) / RS256 · ES256(개인 키는 `member`만, 인가자는 공개 키)  
- 제안: ES256 — 검증 쪽(인가자)이 서명 권한을 갖지 않아 키 유출 영향이 작고, RS256보다 서명이 짧음. 의존성은 PyJWT[crypto]  
  (cryptography). 클래스 설계의 문자열 하나에 개인 키 PEM을 넣으면 되어 구조 변경은 없음. 개발 착수 전 데브-백과 확정  
- 주인공 JWT 보관: localStorage 유지. HttpOnly 쿠키는 웹 앱 · API 도메인 공유 쿠키, CORS 자격 증명, CSRF 방어가 함께 필요해  
  시범 운영판에서는 보류(데브-프론트 질문 답). CSP로 스크립트 출처를 제한해 탈취 위험을 줄임(7.2.2.1)

#### 13.2.5 ADR-017: 친구용 응답의 목표 금액 역산 방지 [가디언 리뷰 반영]

- 배경: 친구 화면에 목표 금액 · 선물 가격 · 1인당 예상 부담액을 보이지 않음(PRD 결정, NFR-10). 그런데 v0.1 API는  
  ① 금액 확인의 가능 · 50% 확인 · 남은 금액 초과 세 가지 참 · 거짓 ② 신고 422(목표 초과) ③ 신고 전 · 후 모인 %를 돌려줘  
  약 20번 묻기(이분 탐색)로 목표 금액을 알아낼 수 있었음. WAF "IP + 경로" 제한은 휴대폰 IP 재할당으로 우회되고 20회는 정상 범위  
- 결정(최소 변경)

| # | 변경 | API |
|---|-----|-----|
| 1 | 금액 확인은 "확인 필요" 한 비트만. true = 금액 > 목표 50%(FR-15 유지) 또는 금액 >= 공통 확인 금액(설정, 기본 10만 원) | `AmountCheckResponse {needsConfirm}`, `acceptable` · `reasonCode` · `exceedsRemaining` 제거 |
| 2 | 친구 금액 범위는 공개 상수만: 1원 이상 · 공통 상한(목표 금액 위쪽 한도와 같은 값, 시범 100만 원) 이하 | 금액 확인 · 신고 · 수정의 422 `INVALID_AMOUNT` 기준 변경 |
| 3 | 펀딩별 최근 24시간 금액 확인이 상한(기본 150회 = 인원 상한 50 × 3)을 넘으면 판단 없이 true | 응답 모양 변화 없음(`activity_log` 집계) |
| 4 | 친구용 모인 %(재리뷰 보완): ① 친구 신고는 처음 신고 금액으로만 셈(수정 미반영) ② 신고 · 수정 응답과 내 신고 헤더가 맞는 요약은 본인 신고를 뺀 합계 ③ 20 단위 내림 구간값(0 ~ 80), 100은 목표 도달 종료 때만. 신고 전 % 필드 제거. 주인공 화면 · 목표 도달 판정은 실제 금액 | `progressPercent` `multipleOf: 20`, 요약 선택 헤더 `X-Report-Id` · `X-Edit-Token`, `previousProgressPercent` 제거, `report.first_amount` |
| 5 | 친구 신고 수정은 1건당 3회까지(설정) | 409 `EDIT_LIMIT_REACHED`, `report.edit_count` |

- 4번 대안 비교 (가디언 재리뷰: 보완 전 규칙은 요약 + 신고 1 + 수정 3 = 5회 호출로 40건 중 29건 ±10% 역산)  

| 대안 | 본인 수정으로 % 움직임 | 토큰 없는 요약 우회 | 시뮬레이션 적중 · 확신 | 화면 영향 | 판단 |
|-----|-------------------|-----------------|-------------------|---------|-----|
| ① 본인 신고 뺀 합계(가디언 권장) | 응답에서는 안 움직임 | **뚫림**: 저장소를 지우면 서버가 본인을 모름 → 수정마다 요약으로 관측 | 29 · 21 | 작음 | 단독 불충분 |
| ② 요약 하루 1회 갱신 + 응답에서 % 제거 | 하루 뒤 움직임 | 다른 친구가 없으면 4일에 걸쳐 같은 정보 | 29 · 21 | "실시간 아님" | 불충분 |
| ③ 친구용 % 제거 | 없음 | 해당 없음 | 5 · 0 (기준선) | FR-27 기능 빠짐 | FR-27 미승인 때 |
| **채택: ① + 처음 신고 금액 기준 + 20 단위** | 어디서도 안 움직임 | 신고 직후 1회만 관측 | 6 · 0 | 친구 % 계단이 굵어지고 자기 보탬 뒤 그대로 | 채택 |

- 효과: 목표 금액이 공통 확인 금액의 2배(기본 20만 원) 이상이면 금액 확인 응답이 목표와 무관한 상수가 됨.  
  친구 신고 수정은 친구용 %를 어떤 응답에서도 움직이지 않음(수정 3회가 주는 정보 0). 친구 한 명이 얻는 % 관측은  
  "신고 직후 토큰 없는 요약" 1회뿐이며, 시뮬레이션에서 점 추정 적중 6 / 40(기준선 5 / 40), 확신 성공 0 / 40.  
  보완 전 문장 "2배 범위 수준"은 사실과 달랐음(실제 29 / 40 적중, 가디언 재리뷰). 시험은 12.4.4  
- 4번 트레이드오프: 친구가 금액을 고쳐도 친구 화면 %는 처음 금액 기준이라 실제와 최대 그 차이만큼 어긋남(주인공 화면은 정확).  
  내 신고가 있는 브라우저에서는 자기 보탬 뒤에도 %가 그대로라 "반영 안 됐나?" 오해 가능 → 화면 문구로 보완(D7)  
- 트레이드오프 · **담당자 판단 필요(피오 · 도그냥 · 인사이트)**  
  1. FR-15 "한 사람 위쪽 한도는 목표 금액과 같음" → 공통 상한으로 바뀜. 목표보다 큰 금액 실수는 50% 확인 창(목표 초과면 항상 뜸) +  
     종료 뒤 정정(FR-22)으로 막음. 유지하려면 422가 다시 목표를 알려 주는 판별기가 됨  
  2. UFR-JOIN-040 시나리오 4 "목표까지 남은 금액보다 많아요" 미리 안내 제거(남은 금액 노출). 대신 신고 결과 `closed: true`일 때  
     "넘친 돈은 '남을 때' 기준" 안내. 유지하려면 마감 가까운 펀딩에서 남은 금액 · 목표 추정 위험을 받아들여야 함  
  3. 10만 원 이상은 목표와 관계없이 한 번 더 물음(친구 입장에서 확인 창이 조금 늘어남). 값은 설정으로 조정  
  4. 친구 신고 수정 3회 제한(FR-18에 횟수 규정 없음). 넘으면 주인공 정정(FR-22) 안내  
  5. 친구용 % 표시: 20 단위 계단, 내 보탬 제외, 수정 미반영(FR-27 화면 15 · 16 · 19 · 20, 반영 결과표 D7)  
- 남는 위험 (0으로 만들 수 없음)  
  - 목표 20만 원 미만: 50% 확인 창 자체(FR-15)가 "목표 절반이 얼마보다 작다"를 알려 줌 → 몇 번 묻기로 추정 가능  
  - 추천 금액(FR-14)은 1인당 예상 부담액의 1/4 · 1/2 · 1배(1만 원 단위)라, 친구가 예상 인원을 알면 목표를 ±10% 안팎으로 짐작 가능  
  - 모인 %(FR-27): 수정 경로는 막힘(4번). 남는 것은 신고 직후 토큰 없는 요약 1회 관측(확신 0 / 40, 적중은 기준선 + 1건)과  
    신고를 여러 건(인원 상한 50) 만드는 방법. 가디언 측정: 같은 친구가 저장소를 지우고 가짜 신고 2건이면 적중 15 / 40 · 확신 1,  
    3건 이상이면 확신 2. 송금 없이 비용 0원이라 막는 수단은 "주인공 목록에 별명과 함께 보이고 합계에 더해져 드러남"뿐임.  
    FR-27이 승인되지 않으면 친구용 % 자체를 빼서 이 경로가 사라짐  
- 바꾼 파일: `api/funding-api.yaml`, 내부 시퀀스 친구용요약조회 · 보냈어요신고 · 신고수정, 외부 시퀀스 05, `class/funding.puml`,  
  `database/funding-schema.md` · `funding.md` · `funding-erd.puml`, `sequence/api-sequence-traceability.md` 9장(9.3 재리뷰 보완)

### 13.3 트레이드오프 분석

#### 13.3.1 성능 vs 확장성

- **고려사항**: 서비스 3개 통합(`funding` 비대화) vs 5개 분리(독립 확장)  
- **선택**: 3개 통합 + 모듈 경계 유지  
- **근거**: 3년 차에도 초당 수십 건 수준. 분리 시 Saga · 서비스 간 호출 지연이 늘어 NFR-02 · 03에 불리. 수취정보 · 참여 모듈은  
  처리량 · 보안 점검 결과로 Phase 2에 분리 재검토

#### 13.3.2 일관성 vs 가용성 (CAP 정리)

- **고려사항**: 합계 · 상태 · 받을 곳은 지연된 값이 헛송금으로 이어짐(DE-10)  
- **선택**: CP 쪽 — `funding` 안 강한 일관성(단일 DB 트랜잭션). 서비스 간 삭제 · 사진 정리만 결과적 일관성  
- **근거**: 단일 리전 · 단일 DB라 분할 상황이 드묾. DB 장애 시 응답을 멈추는 편이 틀린 받을 곳을 보이는 것보다 안전

#### 13.3.3 비용 vs 가용성

- **고려사항**: Multi-AZ RDS(약 +20) · NAT 2개(약 +45)는 월 약 65달러 추가. 노드 3대는 v0.2부터 용량 때문에 이미 기준(7.2.1.1)  
- **선택**: 단일 AZ DB · NAT 1개(시범 운영 99.0%)  
- **근거**: 99.0%는 월 7시간 이상 중단을 허용. 공개 출시(99.5%) 때 Multi-AZ로 올림

---

## 14. 구현 로드맵

### 14.1 개발 단계

| 단계 | 기간 | 주요 산출물 | 마일스톤 |
|------|------|-------------|-----------|
| 준비 | 2026-12 | AWS 계정 · 도메인, Terraform으로 EKS · RDS · WAF · CloudFront 구축(10.3), 카카오 개발자 앱 등록, 송금 앱 링크 약관 확인(가-3), 예산 상한 결정(ADR-003) | 빈 서비스 3개가 `prod`에 배포됨, 수동 생성 자원 0개 |
| Phase 1 스프린트 1 | 2027-01 | API Gateway · 인가자 · `member`(카카오 로그인) · 설정 저장소 · 상태 점검 · CI/CD(NFR-SYS-080), 통합 시험 틀(testcontainers), `max_connections` · TargetGroupBinding 확인 | 로그인 → 토큰 → 인가 경로 통과 |
| Phase 1 스프린트 2 | 2027-01 | `funding` 펀딩 · 수취정보 모듈(KMS), CronJob 틀 · 작업 경보(10.2.1.1) | 펀딩 열기 · 마감 종료, 15분 무성공 경보 동작 |
| Phase 1 스프린트 3 | 2027-01 | 참여 모듈(합계 · 자동 종료 · ADR-017), WAF RL-01 ~ RL-04, `share` 초대 카드 · 미리보기 경로, 수집기 UA 실측 | 12.4.1 S3 행 · 12.4.2 표 · 12.4.4 통과 |
| Phase 1 스프린트 4 | 2027-01 | 정정 · 다 받았어요 · 삭제, 사진 처리 · 마무리 카드, 규모 흉내 시험(NFR-SYS-020), 실기기 3초 측정, 복구 연습 · 장애 주입 | 12.4.1 S4 행 · 12.4.3 통과 → 시범 운영 시작 판단 |
| 시범 운영 | 2027-02 ~ 03 | 지표 수집(NFR-21), 비용 · 성능 실측 | KPI 첫 측정 |
| Phase 2 확장 | 2027-04 ~ 06 | RDS Multi-AZ, Circuit Breaker, 필요 시 Cache-Aside · Valet Key · Gatekeeper | 공개 출시 99.5% |
| Phase 3 고도화 | 2027-07 ~ | 계기 확장, Publisher-Subscriber, `ai` 서비스 후보 | 고객 가치 확인 뒤 |

### 14.2 마이그레이션 전략 (레거시 시스템이 있는 경우)

- **데이터 마이그레이션**: 없음. 프로토타입(Netlify + Supabase)의 시연 데이터는 옮기지 않음  
- **기능 마이그레이션**: 프로토타입 화면 20개의 구조 · 문구 · 이미지를 React 컴포넌트로 옮김(코드 재사용이 아닌 재작성)  
- **병행 운영**: 시범 운영 시작 시 프로토타입 주소는 안내 페이지로 바꾸거나 내림(데브-프론트 · 파이프 확인)

---

## 15. 위험 관리

### 15.1 아키텍처 위험

| 위험 | 영향도 | 확률 | 완화 방안 |
|------|--------|------|-----------|
| 단일 AZ RDS 장애 시 마지막 5분 이내 "저장됨" 기록 유실 가능 (NFR-06 유실 0건과 긴장) | High | Low | 시점 복구 + 친구 브라우저 저장소의 신고 ID 재전송(멱등)으로 회복 경로 확보. 공개 출시 때 Multi-AZ |
| 월 비용이 시범 예산을 넘음 (v0.2 재계산 약 411달러) | Medium | High | 예산 상한 결정(ADR-003 담당자 판단), 비용 경보(AWS Budgets 80%), ECS 전환 경로, 업무 시간 밖 개발 축소, 공백 기간 축소 |
| 친구가 목표 금액을 짐작함 (목표 20만 원 미만 · 추천 금액 · 가짜 신고 반복) | Medium | Low | ADR-017, 남는 위험은 13.2.5. 가짜 신고는 주인공 목록에 드러남 |
| 주기 작업이 조용히 멈춰 종료 · 삭제가 밀림 | High | Low | 15분 무성공 경보 · `overdue_open` 경보(8.4.2), 부분 실패 계속(10.2.1.1) |
| 시점 복구 뒤 지운 받을 곳이 되살아남 | High | Low | 복구 뒤 재적용 절차(12.3.2) · 시험(12.4.3) |
| 카카오 로그인 · 앱 심사 일정 지연 | Medium | Medium | 스프린트 1 전 등록 완료(유저스토리 9.1 준비 표), 친구 흐름은 로그인과 무관 |
| 같은 와이파이 친구들이 WAF 제한에 함께 걸림 | Low | Medium | 한도 넉넉히, 2주 측정 뒤 조정, 차단 수 지표 |
| 수집기 판별 누락으로 미리보기가 기본 카드로 보임 | Low | Medium | User-Agent 목록 관리, 단톡방 미리보기 실측 |
| 송금 앱 링크 약관 문제로 계좌번호가 주 방식이 됨 | Medium | Medium | 수취정보 분리 · Gatekeeper를 Phase 1로 당길지 재평가(패턴 정의서 9장) |
| 작은 팀의 Kubernetes 운영 부담 | Medium | Medium | EKS Auto Mode, GitOps, 관리형 서비스 우선 |

### 15.2 기술 부채 관리

- **식별된 기술 부채**: Circuit Breaker 미적용, 분산 추적 없음, 단일 AZ DB, 운영자 멈춤 화면 없음(내부 경로 수동 호출),  
  측정 기록 집계를 SQL 수동 추출  
- **해결 우선순위**: ① Multi-AZ(공개 출시 조건) ② 운영자 화면(스프린트 5) ③ Circuit Breaker ④ 추적 · 대시보드  
- **해결 계획**: Phase 2 착수 때 시범 운영 측정값(가용성 · p95 · 차단 수 · 비용)으로 순서를 다시 정함  
- **정기 운영 작업**: EKS Kubernetes 버전 올림 연 1 ~ 2회(표준 지원 종료 3개월 전), Terraform 공급자 · 애드온 버전 올림 분기 1회,  
  수집기 UA 목록 점검 분기 1회, 미리보기 문구 변경 시 카카오 개발자 도구로 미리보기 캐시 초기화(담당: 데브-프론트)

---

## 16. 부록

### 16.1 참조 아키텍처

- **업계 표준**: 4+1 뷰 모델, Microsoft Azure Architecture Center Cloud Design Patterns(패턴 이름 기준)  
- **내부 표준**: NPD 설계 공통 원칙(`common-principles.md`), Python Layered Architecture 가이드, `/npd:deploy` · `/npd:cicd` 표준  
- **외부 참조**: AWS Well-Architected Framework(비용 최적화 · 보안 기둥), AWS 요금 페이지(7.2.5 재계산 시)

### 16.2 용어집

| 용어 | 정의 |
|------|------|
| 주인공 | 생일을 맞아 펀딩을 여는 사람. 카카오 로그인 사용 |
| 친구 | 초대 링크로 들어와 금액을 보태는 사람. 가입 없음 |
| 받을 곳 | 주인공의 송금 앱 링크 또는 계좌번호. 서비스는 문자열만 보여 줌 |
| 보냈어요 신고 | 친구가 자기 송금 앱으로 보낸 뒤 금액을 알리는 것. 서비스는 신고값만 다룸 |
| S1 · S2 | 서비스 간 호출 2가지(`member` → `funding`, `share` → `funding`) |
| 봉투 암호화 | 데이터를 데이터 키로 암호화하고, 데이터 키를 KMS 키로 다시 암호화하는 방식 |
| WAF 요청 비율 규칙 | 일정 시간 동안 같은 집계 키(IP · 경로)의 요청 수가 한도를 넘으면 막는 AWS WAF 규칙 |
| Lambda 인가자 | API Gateway가 요청을 서비스로 넘기기 전 토큰을 검사하는 함수 |
| HPA | Horizontal Pod Autoscaler. Pod 수를 부하에 따라 자동 조정 |
| GitOps | Git 저장소의 매니페스트를 기준으로 클러스터 상태를 맞추는 배포 방식(ArgoCD) |

### 16.3 관련 문서

| 산출물 | 파일 위치 |
|-------|---------|
| 아키텍처 패턴 정의서 | `docs/design/pattern-definition.md` |
| 논리 아키텍처 설계서 · 다이어그램 | `docs/design/logical-architecture.md`, `docs/design/logical-architecture.mmd` |
| 외부 시퀀스 (10개) | `docs/design/sequence/outer/01-카카오톡로그인.puml` ~ `10-탈퇴보관기간삭제.puml` |
| 내부 시퀀스 (26개) | `docs/design/sequence/inner/{member · funding · share}-*.puml` |
| API-시퀀스 추적표 | `docs/design/sequence/api-sequence-traceability.md` |
| API 설계서 | `docs/design/api/member-api.yaml`, `funding-api.yaml`, `share-api.yaml` |
| 클래스 설계서 | `docs/design/class/common-base.puml`, `{member · funding · share}.puml`, `*-simple.puml` |
| 패키지 구조도 | `docs/design/class/package-structure.md` |
| 데이터 설계서 | `docs/design/database/{member · funding · share}.md`, `*-erd.puml`, `*-schema.md` |
| 캐시 DB 설계서 | `docs/design/database/cache-db-design.md` |
| AI 서비스 설계서 | `docs/design/ai-service-design.md` (9장 반영: 0장 · 1.4 · 16장) |
| HighLevel 리뷰 반영 결과표 | `docs/design/high-level-architecture-review.md` |
| PRD | `docs/plan/design/PRD_20261209.md` |
| 유저스토리 | `docs/plan/design/userstory_20261209.md` |
| UI/UX 설계서 | `docs/plan/design/uiux/uiux_20261209.md` |
| 브랜딩 (색 · 글꼴 · 로고, 팀 확정) | `docs/plan/design/uiux/branding/moodboard-final_20261211.html`, `branding/wishmoa-logoA*_20261211.svg` |
| 프로토타입 (시연용, 팀 확정) | `docs/plan/design/uiux/prototype-final/` (개발 기준, 공개 주소 https://wishmoa.netlify.app/prototype/) |

### 16.4 리뷰 요청 (멀티 리뷰 담당)

| 리뷰어 | 담당 장 | 특히 봐 줄 점 |
|-------|-------|------------|
| 데브-백 | 6장, 8장 | Python 버전, psycopg 3 · 행 잠금, ADR-015 서명 방식, 커넥션 풀 크기 |
| 데브-프론트 | 6장, 8장 | React + Vite 선택, 수집기 판별(ADR-009), 브라우저 저장소 범위 |
| 파이프 | 7장, 10장 | EKS vs ECS(ADR-003), NLB · VPC Link 구성, CronJob, 비용 추정 |
| 가디언 | 12장 | 동시 신고 · 마감 경계 · 복구 연습 시험 기준, 캐시 금지 대상 확인 |
| 마법사 | 9장 | AI 서비스 설계서 0장 · 1.4 · 16장 반영 내용, ADR-016 |

### 16.5 검토 결과

| 체크 항목 | 결과 |
|---------|-----|
| 템플릿 1 ~ 16장 누락 | 없음 (7.2.4 백업 · 7.2.5 비용 · 13.2 상세 · 16.4 · 16.5는 추가 절) |
| 앞 산출물과 일치 (서비스 3개 · S1 · S2 · 브로커 없음 · Redis 없음 · 단일 트리거) | 일치. 새로 정한 것은 제품 선택뿐이며 ADR 상태 "제안"으로 표시 |
| 결제 · 정산 구성요소 | 없음 |
| AI 서비스 | v0.1 없음, 확장 후보만. AI 서비스 설계서 0장 · 1.4 · 16장과 일치 |
| Java 전용 참조 | 없음 (Python 가이드 링크만) |
| Mermaid 문법 검사 | 5개 블록(4.2.2, 5.1.1, 7.2.2, 8.2.2, 9.1.2) 모두 종료 코드 0 (`check-mermaid.sh`, 2026-12-11) |
| v0.2 리뷰 반영 | 높음 11건 모두 반영(담당자 판단 필요 2건: ADR-003 예산, ADR-017 기획 규칙). 결과표 `docs/design/high-level-architecture-review.md` |
| v0.2 검사 | Mermaid 5개 블록 다시 검사, 바뀐 API swagger-cli 통과, 바뀐 PlantUML 6개 종료 코드 0 (리뷰 결과표 4장) |

---

## 문서 이력
| 버전 | 일자 | 작성자 | 변경 내용 | 승인자 |
|------|------|--------|-----------|-------|
| v0.1 | 2026-12-11 | 아키 | 초기 작성 (멀티 리뷰 전). 9장은 AI 서비스 설계서 반영, ADR-016 반영 완료 | - |
| v0.2 | 2026-12-11 | 아키 | 멀티 리뷰 반영(높음 11 · 중간 · 낮음). 실행 방식 · 시험 계층, `/i/*` 규칙, 노드 3대 비용 재계산, Terraform, 주기 작업 경보, 12.4 시험 기준, ADR-017 ~ 019 | 재리뷰 대기 |
| v0.3 | 2026-12-11 | 아키 | 가디언 재리뷰 조건 반영: ADR-017 #4(친구용 % 처음 신고 금액 · 본인 제외 · 20 단위), 13.2.5 효과 문장 정정 · 대안 비교, 12.4.4 판정 용어 · 시험 케이스 4개 · 시뮬레이션 결과 | 가디언 재확인 대기 |
| v0.3.1 | 2026-12-11 | 클로니 | wishmoa 브랜딩 확정 반영: 스타일 출처를 무드보드 최종안으로, 참고 문서의 프로토타입 경로를 prototype-final(v0.2, 개발 기준)로 변경 (설계 내용 변경 없음) | - |
