# funding 서비스 데이터 설계서

- 작성: 아키 (2026-12-11), /npd:design Phase 2/Step 4  
- 기준: `docs/design/class/funding.puml`(domain 엔티티 · 값 객체 · 포트), `docs/design/api/funding-api.yaml`,  
  `docs/design/sequence/inner/funding-*.puml`, `docs/design/sequence/api-sequence-traceability.md` 8.5,  
  `docs/design/logical-architecture.md` 5장, `docs/design/pattern-definition.md` 9장  
- 관련 파일: ERD `funding-erd.puml`, 스키마 스크립트 `funding-schema.md`  
- 독자: 백엔드 개발자(저장소 어댑터 구현), DevOps(DB 생성 · 권한 · 백업)

## 데이터설계 요약

| 항목 | 내용 |
|------|------|
| DBMS · 위치 | PostgreSQL 15 이상, 관계형 DB 1개 안의 `funding` 스키마 (물리 제품은 HighLevel 단계) |
| 테이블 | 5개: `funding` · `report` · `report_correction` · `receiver` · `activity_log` |
| 서비스 간 참조 | 외래 키 없음. `owner_member_id`(member 회원 ID), `gift_photo_key`(share 사진 키)는 값만 보관 |
| 상태 | `DRAFT · OPEN · CLOSED_GOAL · CLOSED_DEADLINE · PAUSED · PURGED` (API `FundingStatus` 실제 값) |
| 동시성 | 펀딩 행 잠금(`SELECT ... FOR UPDATE`) 1차 + 유일 제약 2차 (신고 ID PK, 회원별 진행 중 1건, 주인공 몫 1건) |
| 개인정보 | 받을 곳은 별도 테이블 · KMS 받을 곳 전용 키 봉투 암호화 암호문만 저장. 삭제는 행 삭제 |
| 보관 · 삭제 | 받을 곳: 종료 + 7일 기한 삭제 · "다 받았어요" 즉시 삭제. 작성 중: 마지막 수정 + 30일 뒤 통째 삭제. 종료 · 멈춤: 보관 기간 뒤 PURGED(누구인지 알 수 있는 칸 삭제, 금액 · 상태 · 연월만 남김) (D-14, 6장) |
| 측정 기록 | `activity_log` 추가 전용. 이름 · 연락처 · 계좌번호 · 링크 · 토큰 컬럼 없음, 금액은 비율만 (NFR-21) |
| 캐시 | 사용 안 함 (논리 아키텍처 P8 · 3장: 합계 · 상태 · 받을 곳은 즉시 일관성 필요). Redis DB 할당 없음 |
| AI 데이터 | 없음 (v0.1 AI 기능 미사용, PRD WN-07). 벡터 DB · 프롬프트 저장소 · AI 응답 캐시 없음 |
| 규모 가정 | 첫해 펀딩 약 1,270건, 펀딩당 친구 신고 최대 50건 → 신고 약 6만 행 이하. 단일 인스턴스로 충분 |

## 1. 클래스 ↔ 테이블 매핑

### 1.1 저장 대상 (domain 엔티티 · 값 객체)

| 클래스 (funding.puml) | 종류 | 테이블 · 컬럼 | 비고 |
|------------------------|------|---------------|------|
| `Funding` | 엔티티 | `funding` | 필드 22개 전부 컬럼(값 객체는 펼침) |
| `Gift` | 값 객체 | `funding.gift_name · gift_price · gift_shop_url · gift_photo_key` | 1:0..1 합성 → 같은 행 |
| `FundingRules` | 값 객체 | `funding.shortfall_rule · surplus_rule` | 둘 다 NULL 또는 둘 다 값 |
| `Report` | 엔티티 | `report` | 필드 9개 전부 |
| `CorrectionRecord` | 엔티티(이력) | `report_correction` | 필드 5개 + 대리 키 `correction_id` |
| `Receiver` | 엔티티 | `receiver` | 필드 5개 + `masked_value`(아래 1.3) |
| `ActivityLogEntry` | 기록 | `activity_log` | 필드 6개 + 대리 키 `log_id` |
| enum 9종 | 열거형 | `VARCHAR` + `CHECK (... IN ...)` | PostgreSQL ENUM 타입 대신 CHECK (값 추가 시 제약만 교체) |

### 1.2 저장하지 않는 클래스 (계산 · 전달용)

| 클래스 | 이유 |
|--------|------|
| `ReceiverSecret` | 평문. `KeyCipherPort`로 암호화한 결과만 `receiver.cipher_text`에 저장 |
| `ReportTotals` | `report` 집계 결과(`aggregate`) |
| `OwnerFundingStats` | `funding` 조회 결과(`find_owner_stats`) |
| `PolicyLimits` · `LinkSettings` | 설정 저장소(External Configuration Store) 값 |
| `BurdenEstimate` · `AmountCheck` · `OwnerView` · `InvitationView` · `PublicSummary` · `PhotoKeyState` · `FundingExistence` | 규칙 계산 결과 |
| 수정 토큰 · Idempotency-Key | 저장 안 함. 수정 토큰은 HMAC 재계산, 열기 · 다 받았어요 멱등은 상태 기반(클래스 FundingService Note) |

### 1.3 클래스와 다른 점 (근거)

| 항목 | 내용 | 근거 |
|------|------|------|
| `receiver.masked_value` | `ReceiverSummary.masked_value`(값 객체)를 저장 시점에 계산해 보관 | `ReceiverRepositoryPort.find_summary`는 복호화 포트를 받지 않음. 주인공 화면 조회마다 KMS 복호화 호출을 피함. 평문 아님(링크 "연결됨", 계좌 끝 4자리) |
| `correction_id` · `log_id` | 대리 키(BIGINT IDENTITY) | 이력 · 기록 클래스에 식별자 필드가 없음. 추가 전용 행의 PK |
| 상태 값 | 지시서의 `CLOSED` 1개 대신 `CLOSED_GOAL · CLOSED_DEADLINE` 2개 | API `FundingStatus` · 클래스 enum 실제 값. 마감 · 목표 종료 구분이 화면 · 측정에 필요 |
| 운영자 ID · 자유 메모 | 저장 컬럼 없음. `status_reason`에는 이유 코드만 | `ActivityLogEntry`에 운영자 필드가 없음 → 클래스 보완 후보(6장 R-1) |

## 2. 테이블 정의

시각은 모두 `TIMESTAMPTZ`(UTC 저장), 금액은 원 단위 정수.

### 2.1 funding (펀딩)

| 컬럼 | 타입 | NULL | 설명 · 제약 |
|------|------|------|-------------|
| funding_id | UUID | N | PK. 서버 생성 |
| owner_member_id | UUID | Y | member 회원 ID(FK 없음). PURGED 아니면 NOT NULL |
| occasion | VARCHAR(20) | N | `BIRTHDAY` (계기 확장 시 CHECK 값 추가) |
| owner_nickname | VARCHAR(20) | Y | 주인공 별명. PURGED 아니면 NOT NULL |
| status | VARCHAR(20) | N | 6개 상태 CHECK |
| gift_name | VARCHAR(40) | Y | 있으면 `gift_price` 필수, 사진 키 · 쇼핑몰 주소 중 하나 필수. PURGED 때 NULL (D-14 G3) |
| gift_price | INTEGER | Y | >= 1 |
| gift_shop_url | VARCHAR(2048) | Y | API maxLength 2048 |
| gift_photo_key | VARCHAR(255) | Y | share 사진 키 문자열 |
| target_amount | INTEGER | Y | 50,000 ~ 1,000,000 (DB 하드 범위. 시범 상한은 설정값으로 앱이 검사) |
| expected_friend_count | SMALLINT | Y | 1 ~ 50 |
| usual_gift_amount | INTEGER | Y | >= 1 |
| shortfall_rule · surplus_rule | VARCHAR(20) | Y | 쌍으로 NULL / 값 |
| birthday | DATE | Y | PURGED 때 NULL (D-14 G3) |
| deadline_at | TIMESTAMPTZ | Y | PURGED 때 그 달 1일 00:00(KST)로 낮춤 (D-14 G3) |
| invite_token | VARCHAR(64) | Y | UNIQUE. 무작위 128비트 이상, URL-safe |
| grade | VARCHAR(10) | Y | `NORMAL · HIGH · PREMIUM` |
| total_reported | BIGINT | N | 기본 0, >= 0. UNCONFIRMED 제외 합계 |
| friend_report_count | INTEGER | N | 기본 0, >= 0. 인원 상한(50명) 판단용 |
| created_at · opened_at · closed_at · receipt_confirmed_at · paused_at | TIMESTAMPTZ | created_at만 N | 상태 시각. PURGED 때 그 달 1일 00:00(KST)로 낮춤 (D-14) |
| updated_at | TIMESTAMPTZ | N | 마지막 수정 시각, 기본 now(). 작성 중 저장(선물 · 목표 · 받을 곳 · 기준 · 마감)마다 갱신. 작성 중 30일 정리 기준 (D-14 G1) |
| status_reason | VARCHAR(40) | Y | 멈춤 · 되돌리기 이유 코드(`FundingStatusChangeRequest.reasonCode`) |

`total_reported` · `friend_report_count`는 `report` 집계의 비정규화 값임. 신고 저장과 같은 트랜잭션(펀딩 행 잠금 안)에서만
갱신하므로 어긋나지 않음. 정정 화면은 `aggregate`로 다시 계산해 대조 가능.

### 2.2 report (보냈어요 신고)

| 컬럼 | 타입 | NULL | 설명 · 제약 |
|------|------|------|-------------|
| report_id | UUID | N | PK. 친구 신고는 웹 앱 생성 UUID(멱등 키), 주인공 몫 · 입금 더하기는 서버 생성 |
| funding_id | UUID | N | FK → funding, ON DELETE CASCADE |
| nickname | VARCHAR(10) | Y | 1 ~ 10자. 펀딩 PURGED 때만 NULL (D-14 G3, 금액은 남김) |
| amount | INTEGER | N | >= 1 |
| original_amount | INTEGER | Y | 정정 전 원래 금액 |
| kind | VARCHAR(20) | N | `FRIEND · OWNER_SHARE · MANUAL` |
| status | VARCHAR(20) | N | `ACTIVE · UNCONFIRMED`, 기본 ACTIVE |
| reported_at | TIMESTAMPTZ | N | 펀딩 PURGED 때 그 달 1일 00:00(KST)로 낮춤 (D-14) |
| corrected_at | TIMESTAMPTZ | Y | 위와 같음 |
| edit_count | SMALLINT | N | 친구 종료 전 수정 횟수, 기본 0. 상한(설정, 기본 3) 이상이면 수정 거부 (ADR-017) |
| first_amount | INTEGER | Y | 친구 신고의 처음 신고 금액(친구 신고만 필수, 1 이상). 수정 · 정정 때 바꾸지 않음. 친구용 모인 % 계산 전용 (ADR-017 #4) |

### 2.3 report_correction (정정 이력, 추가 전용)

| 컬럼 | 타입 | NULL | 설명 · 제약 |
|------|------|------|-------------|
| correction_id | BIGINT IDENTITY | N | PK (대리 키) |
| report_id | UUID | N | FK → report, ON DELETE CASCADE |
| kind | VARCHAR(20) | N | `FRIEND_EDIT · AMOUNT_FIX · UNCONFIRMED · RESTORE · MANUAL_ADD` |
| previous_amount · new_amount | INTEGER | Y | |
| recorded_at | TIMESTAMPTZ | N | |

### 2.4 receiver (받을 곳)

| 컬럼 | 타입 | NULL | 설명 · 제약 |
|------|------|------|-------------|
| funding_id | UUID | N | PK + FK → funding, ON DELETE CASCADE (펀딩당 0..1) |
| receiver_type | VARCHAR(20) | N | `TRANSFER_LINK · BANK_ACCOUNT` |
| cipher_text | TEXT | N | **암호화 컬럼**. 링크 또는 은행 코드 · 계좌번호 · 예금주를 묶은 평문의 KMS 봉투 암호문 |
| masked_value | VARCHAR(40) | N | 가림값 (평문 아님) |
| visibility | VARCHAR(10) | N | `VISIBLE · HIDDEN`, 기본 VISIBLE |
| delete_due_at | TIMESTAMPTZ | Y | 삭제 기한(종료 · 멈춤 + 7일). NULL이면 기한 없음 |

삭제 여부 컬럼 없음. "다 받았어요" · 기한 도래 · 탈퇴 모두 행 자체를 지움(X-03).

### 2.5 activity_log (측정 · 운영 기록, 추가 전용)

| 컬럼 | 타입 | NULL | 설명 |
|------|------|------|------|
| log_id | BIGINT IDENTITY | N | PK (대리 키) |
| event_name | VARCHAR(50) | N | 예: `FUNDING_OPENED`, `REPORT_CREATED` |
| occurred_at | TIMESTAMPTZ | N | |
| funding_id | UUID | Y | FK 없음(펀딩 삭제 · 정리 뒤에도 기록 유지, 무작위 ID라 개인 식별 불가) |
| step · choice | VARCHAR(40) | Y | 단계 · 선택값(코드만) |
| amount | NUMERIC(10,4) | Y | 금액 ÷ 1인 부담 비율(`amount_ratio`). 원래 금액 저장 금지 |

share 스키마 `activity_log`와 같은 형식(논리 아키텍처 9장 2번). 컬럼 타입은 share 담당과 맞춤(log_id BIGINT, amount NUMERIC(10,4)).

## 3. 인덱스 (조회 패턴 근거)

| 인덱스 | 대상 | 쓰는 포트 메서드 · 쿼리 |
|--------|------|------------------------|
| pk_funding | funding(funding_id) | `find_by_id`, `find_by_ids`(최대 500개, `= ANY($1)`), `delete_by_ids` |
| uq_funding_invite_token | funding(invite_token) | `find_by_invite_token`(친구 경로 전부, 행 잠금 포함) |
| uq_funding_member_active | funding(owner_member_id) WHERE status IN (OPEN, PAUSED) | 회원별 진행 중 1건 유일 + `get_active_funding` |
| uq_funding_member_draft | funding(owner_member_id) WHERE status = DRAFT | 회원별 초안 1건 유일 (`create_draft` 경합) |
| idx_funding_member_created | funding(owner_member_id, created_at DESC) | `find_owner_stats`, `find_latest_by_member`, `find_all_by_member_for_update` |
| idx_funding_open_deadline | funding(deadline_at) WHERE status = OPEN | `close_expired` (5분 주기) |
| idx_funding_closed_at | funding(closed_at) WHERE status IN (CLOSED_*) | `find_purgeable_ids` (종료 펀딩) |
| idx_funding_paused_purge | funding(GREATEST(deadline_at, paused_at)) WHERE status = PAUSED | `find_purgeable_ids` (멈춘 펀딩, D-14 G2) |
| idx_funding_draft_updated | funding(updated_at) WHERE status = DRAFT | `find_stale_drafts` (작성 중 30일 정리, D-14 G1) |
| idx_funding_photo_key | funding(gift_photo_key) WHERE NOT NULL | `find_by_photo_keys` (share 사진 정리, 최대 500개) |
| idx_report_funding_reported | report(funding_id, reported_at) | `list_by_funding`, `list_cheerer_nicknames`, `aggregate`, `count_unconfirmed`, `delete_by_funding_ids` |
| uq_report_owner_share | report(funding_id) WHERE kind = OWNER_SHARE | `upsert_owner_share` (`ON CONFLICT` 대상) |
| idx_report_correction_report | report_correction(report_id, recorded_at) | 정정 이력 조회 · 연쇄 삭제 |
| pk_receiver | receiver(funding_id) | `find`, `find_summary`, `exists`, `show`, `delete` |
| idx_receiver_delete_due | receiver(delete_due_at) WHERE NOT NULL | `delete_due` (5분 주기) |
| idx_activity_log_occurred · _event_occurred | activity_log | 운영자 SQL 추출(기간 · 이벤트별) |
| idx_activity_log_funding_event | activity_log(funding_id, event_name, occurred_at) | `count_recent` 펀딩별 금액 확인 24시간 횟수 (ADR-017) |

`find_owner_stats`의 "마지막 생일 펀딩 개설 시각"은 회원당 행 수가 연 1 ~ 2건이라 `idx_funding_member_created`로 충분함.

## 4. 상태 전이와 DB 제약

```
DRAFT -(열기)-> OPEN -(합계 >= 목표)-> CLOSED_GOAL ---+
  |              |  -(마감 주기 작업)-> CLOSED_DEADLINE -+-(종료 + 보관 기간 지남)-> PURGED
  |              +-(운영자 멈춤)-> PAUSED -(마감 전 되돌리기)-> OPEN
  |                                  +-(max(마감, 멈춘 시각) + 보관 기간 지남)-> PURGED (D-14 G2)
  +-(마지막 수정 + 30일 지남)-> 행 삭제 (D-14 G1)
```

| 구분 | 방법 |
|------|------|
| 상태별 필수 값 (DB CHECK) | OPEN · CLOSED_* · PAUSED → 선물 이름 · 목표 · 처리 기준 · 생일 · 마감 · 초대 토큰 · 등급 · opened_at 필수 (`ck_funding_opened_fields`) / CLOSED_* → closed_at / PAUSED → paused_at / receipt_confirmed_at → CLOSED_* · PURGED만 / PURGED 외 → 회원 ID · 별명 필수 |
| 전이 순서 (앱 + 조건부 갱신) | CHECK는 "이전 값"을 볼 수 없어 전이 순서는 domain 규칙이 판단하고, 저장은 기대 상태를 WHERE에 넣은 조건부 UPDATE로 함. 예: `UPDATE ... SET status='OPEN' WHERE funding_id=$1 AND status='DRAFT'`. 갱신 0건이면 다른 요청이 먼저 바꾼 것 → 다시 읽어 멱등 응답 또는 409 |
| 트리거 | 두지 않음 (YAGNI. 전이 규칙이 domain과 DB 두 곳에 갈라지는 것을 피함) |
| "진행 중" 범위 | OPEN · PAUSED (멈춤은 되돌릴 수 있어 진행 중 1건에 포함) [아키 판단] |

## 5. 동시성 · 트랜잭션

기본 격리 수준 READ COMMITTED. 직렬화가 필요한 곳은 펀딩 행 잠금으로 처리함(금융 결제 시스템의 "계정 행 잠금" 방식과 같음).

| 흐름 | 처리 (한 트랜잭션) | 2차 방어선 |
|------|--------------------|-----------|
| 보냈어요 신고 | ① `SELECT ... FROM funding WHERE invite_token=$1 FOR UPDATE` ② 같은 report_id 있으면 기존 결과(200) ③ 상태 · 인원 검사 ④ `INSERT report ... ON CONFLICT (report_id) DO NOTHING` ⑤ `UPDATE funding SET total_reported, friend_report_count` ⑥ 목표 도달이면 `status='CLOSED_GOAL', closed_at` + `receiver` HIDDEN · delete_due_at ⑦ activity_log | report_id PK |
| 내 신고 수정 · 정정 · 입금 더하기 | 펀딩 행 잠금 → report 갱신 + report_correction 추가 → 합계 재계산 → 목표 도달 시 종료 | 이력 추가 전용 |
| 주인공 몫 | 펀딩 행 잠금 → `INSERT ... ON CONFLICT (funding_id) WHERE kind='OWNER_SHARE' DO UPDATE SET amount` | uq_report_owner_share |
| 펀딩 열기 | 펀딩 행 잠금 → 한도 검사 → `status='OPEN'` 조건부 갱신 | uq_funding_member_active 위반 → `ACTIVE_FUNDING_EXISTS`(409) |
| 초안 만들기 | `INSERT ... ON CONFLICT DO NOTHING` 후 0건이면 기존 초안 조회(200) | uq_funding_member_draft |
| 마감 일괄 종료 | `WITH due AS (SELECT ... WHERE status='OPEN' AND deadline_at <= now() LIMIT n FOR UPDATE SKIP LOCKED) UPDATE ... WHERE status='OPEN'` + 받을 곳 숨김 | 신고 트랜잭션이 잠근 행은 건너뛰고 다음 주기에 처리 |
| 받을 곳 기한 삭제 | `DELETE FROM receiver WHERE funding_id IN (SELECT ... WHERE delete_due_at <= now() LIMIT n FOR UPDATE SKIP LOCKED) RETURNING funding_id` | 조건부 삭제라 멱등 |
| 탈퇴 삭제 | `find_all_by_member_for_update`(행 잠금) → receiver · report 삭제 → funding 삭제 | FK CASCADE |
| 작성 중 정리 (D-14 G1) | `SELECT ... WHERE status='DRAFT' AND updated_at <= now() - 30일 LIMIT n FOR UPDATE SKIP LOCKED` → `DELETE FROM funding WHERE funding_id = ANY($1) AND status='DRAFT'` | FK CASCADE(받을 곳 · 신고), 조건부 삭제라 멱등 |
| 보관 기간 정리 (D-14 G2 · G3) | 종료(`closed_at`) · 멈춤(`GREATEST(deadline_at, paused_at)`) 기준 시각 <= now() - 보관 기간 행을 SKIP LOCKED로 잠금 → 정정 이력 삭제 → 신고 별명 NULL · 시각 연월화 → 받을 곳 삭제 → 펀딩 식별 칸 NULL · 시각 연월화 · PURGED | `status IN (...)` 재확인 조건부 갱신 |

- 잠금 순서는 항상 funding → report/receiver 순. 교착 방지  
- 주기 작업 1회 건수(`job_batch_size`)는 설정값. 시범 규모(연 1,270건)에서는 1회로 끝남  
- 위 SQL 패턴은 `funding-schema.md` 4장에서 PostgreSQL 16으로 실제 실행해 확인함

## 6. 개인정보 · 보관 기한

### 6.1 암호화

| 대상 | 방법 |
|------|------|
| `receiver.cipher_text` | **앱 계층 암호화**: KMS 받을 곳 전용 키(CMK, 다른 용도와 공유 금지)로 봉투 암호화. 평문은 DB · 로그로 가지 않음(NFR-09) |
| DB 전체 · 백업 | 저장 시 암호화(관리형 DB 기본 기능, DevOps 설정) |
| 그 밖 컬럼 | 별명 · 선물 이름은 평문(조회 조건 · 화면 표시용). 보관 기간 정리로 삭제 |

### 6.2 삭제 주기

| 데이터 | 언제 | 방법 | 인덱스 |
|--------|------|------|--------|
| 받을 곳 | "다 받았어요" 즉시 | `DELETE FROM receiver WHERE funding_id=$1` | PK |
| 받을 곳 | 종료 · 멈춤 + 7일 | 5분 주기 `delete_due` | idx_receiver_delete_due |
| 작성 중 펀딩 (D-14 G1) | 마지막 수정(`updated_at`) + 30일(설정값 `draft_retention_days`) | 펀딩 행 삭제 + CASCADE(받을 곳 · 신고). 사진은 share 정리 작업이 "참조 없음"으로 지움 | idx_funding_draft_updated |
| 정정 이력 | 종료 · 멈춤 + 보관 기간(설정값 `report_retention_days`, 현재 365일 · 확정 전) | `delete_corrections_by_funding_ids` 행 삭제 | idx_funding_closed_at · idx_funding_paused_purge → idx_report_funding_reported |
| 신고 (D-14 G3) | 위와 같은 때 | `anonymize_by_funding_ids`: 별명 NULL, `reported_at` · `corrected_at` 연월화. 금액 · 종류 · 상태 남김 | idx_report_funding_reported |
| 펀딩 식별 항목 (D-14 G2 · G3) | 위와 같은 때. 멈춘 펀딩 기준 시각 = 마감 · 멈춘 시각 중 늦은 때 | 6.3 표대로 NULL · 연월화, 상태 PURGED | pk_funding |
| 탈퇴 회원 펀딩 | 탈퇴 요청(S1-b) 즉시 | 펀딩 행 삭제 + CASCADE | idx_funding_member_created |
| 백업 보관본 | 7일 | 관리형 DB 자동 백업 보존 7일 (NFR-08) | - |

- 별명 · 초대 토큰 삭제는 포트 계약(`purge_identifiers`: 선물 이름 · 사진 키 · 쇼핑몰 주소 · 회원 ID)보다 넓힘.  
  보관기한정리 시퀀스의 "통계용 금액 · 상태 · 연월만 남김"에 맞춤 [아키 판단]  
- `activity_log`는 개인정보가 없어 삭제 주기 대상 아님. 보관 기간은 운영 정책으로 따로 정함(G4, 7장 R-6)  
- 멈춘 펀딩은 마감 주기 작업(`close_expired`, OPEN만)이 닫지 않음. 그래서 정리 작업이 PAUSED를 직접 고름 (D-14 G2)

### 6.3 정리(PURGED) 뒤 칸 처리 (D-14 G3, 2026-12-12 담당자 확정)

연월화 = KST 기준 그 달 1일 00:00으로 낮춤:  
`date_trunc('month', 칸 AT TIME ZONE 'Asia/Seoul') AT TIME ZONE 'Asia/Seoul'`.  
금액 칸만으로는 누구인지 알 수 없고, 생일 날짜 · 선물 이름 · 정확한 시각은 다른 정보와 합치면 사람을 알아볼 수 있어 지움.

| 테이블 | 지움(NULL · 행 삭제) | 연월로 낮춤 | 그대로 남김(통계) |
|--------|----------------------|-------------|-------------------|
| funding | `owner_member_id` · `owner_nickname` · `invite_token` · `gift_name` · `birthday` · `gift_shop_url` · `gift_photo_key` · `usual_gift_amount` | `created_at` · `updated_at` · `opened_at` · `deadline_at` · `closed_at` · `paused_at` · `receipt_confirmed_at` | `gift_price` · `target_amount` · `total_reported` · `friend_report_count` · `expected_friend_count` · `grade` · 처리 기준 · `status`(PURGED) · `status_reason` · `occasion` |
| report | `nickname` | `reported_at` · `corrected_at` | `amount` · `original_amount` · `first_amount` · `kind` · `status` · `edit_count` |
| report_correction | 행 삭제 | - | - |
| receiver | 행 삭제(남아 있으면) | - | - |

- `gift_photo_key` NULL이어도 share 사진 정리(S2)는 "어느 펀딩도 참조 안 함"으로 판단해 사진을 지움. 결과는 PURGED 유지와 같음  
- 작성 중(DRAFT) 펀딩은 연월화 없이 행째 지움. 열린 적이 없어 통계 가치가 낮음 (D-14 G1)  
- 정리 뒤 PURGED 행은 주인공 · 친구 API 어디서도 보이지 않음(존재 확인 `exists=false`)

## 7. 남은 판단 · 다른 산출물로 넘기는 점

| ID | 내용 | 넘길 곳 |
|----|------|---------|
| R-1 | 멈춤 · 되돌리기의 운영자 ID(`X-Operator-Id`) · 자유 메모 저장 위치 없음. `ActivityLogEntry`에 `operator_id` 추가 또는 구조화 앱 로그 기록 중 결정 필요 | 클래스 설계 보완 / 개발 |
| R-2 | 신고 보관 기간 값 미정(종료 뒤 1년 이내). 현재 365일 대체값으로 개발 (G5, D-14 적용 대상) | 담당자 · 설정값 |
| R-3 | "종료 뒤 7일" 기준(날짜 vs 168시간). `delete_due_at` 값 계산만 바꾸면 되도록 기한 컬럼으로 둠 | 담당자 판단 |
| R-4 | DB 계정 분리(마이그레이션 계정 · 앱 계정), 자동 백업 7일, 저장 시 암호화 | 물리 아키텍처 · DevOps |
| R-5 | 목표 금액 DB 상한 100만 원은 프리미엄 등급 상한. 시범 상한은 설정값으로 앱이 검사 | - |
| R-6 | `activity_log` 보관 기한 없음(G4). 펀딩 ID · 정확한 시각이 남음. 기한 · 연월화 여부 결정 필요 | 담당자 · 운영 정책 |
| R-7 | 받을 곳 삭제 기한에 멈춤 + 7일 포함(G6). 되돌리기 뒤 받을 곳이 이미 지워졌을 수 있음 | 담당자 판단 |
