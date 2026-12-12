# funding 서비스 DB 스키마 스크립트

- 작성: 아키 (2026-12-11), /npd:design Phase 2/Step 4  
- 대상 DBMS: PostgreSQL 15 이상 (물리 제품 선택은 HighLevel 단계. AWS 관리형 PostgreSQL 가정)  
- 기준: `docs/design/database/funding.md`, `docs/design/database/funding-erd.puml`, `docs/design/class/funding.puml`  
- 범위: `CREATE SCHEMA funding` + 테이블 5개(funding · report · report_correction · receiver · activity_log),  
  제약 · 인덱스 · 주석. 다른 서비스 스키마(member · share) 참조 없음

## 1. 실행 방법

```bash
# 마이그레이션 계정(스키마 소유자)으로 실행. 한 트랜잭션(BEGIN ~ COMMIT)이라 중간 실패 시 전부 되돌림
psql "$FUNDING_DB_MIGRATION_DSN" -v ON_ERROR_STOP=1 -f funding-schema.sql
```

- 아래 2장 SQL 블록을 그대로 `funding-schema.sql`로 저장해 실행  
- `IF NOT EXISTS`로 두 번 실행해도 오류 없음(재실행 안전). 컬럼 변경은 이 파일이 아니라 마이그레이션 도구로 처리  
  (도구 선택은 개발 단계. 예: Alembic)  
- 접속 정보 · 비밀번호는 이 문서에 적지 않음. 환경변수 이름만 사용(`FUNDING_DB_MIGRATION_DSN`)  
- 운영 계정 권한(3장)은 DevOps가 계정 생성 뒤 별도 실행

## 2. DDL

```sql
-- wishmoa funding 서비스 스키마 (PostgreSQL 15 이상)
-- 작성: 아키 (2026-12-11), 기준: docs/design/class/funding.puml, docs/design/database/funding.md
-- 재실행 안전: IF NOT EXISTS 사용. 다른 서비스 스키마(member · share) 참조 없음

BEGIN;

CREATE SCHEMA IF NOT EXISTS funding;

-- ---------------------------------------------------------------------
-- 1. funding : 펀딩 (Funding + Gift + FundingRules 값 객체 펼침)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS funding.funding (
    funding_id            UUID          NOT NULL,
    owner_member_id       UUID,
    occasion              VARCHAR(20)   NOT NULL,
    owner_nickname        VARCHAR(20),
    status                VARCHAR(20)   NOT NULL,
    gift_name             VARCHAR(40),
    gift_price            INTEGER,
    gift_shop_url         VARCHAR(2048),
    gift_photo_key        VARCHAR(255),
    target_amount         INTEGER,
    expected_friend_count SMALLINT,
    usual_gift_amount     INTEGER,
    shortfall_rule        VARCHAR(20),
    surplus_rule          VARCHAR(20),
    birthday              DATE,
    deadline_at           TIMESTAMPTZ,
    invite_token          VARCHAR(64),
    grade                 VARCHAR(10),
    total_reported        BIGINT        NOT NULL DEFAULT 0,
    friend_report_count   INTEGER       NOT NULL DEFAULT 0,
    created_at            TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ   NOT NULL DEFAULT now(),
    opened_at             TIMESTAMPTZ,
    closed_at             TIMESTAMPTZ,
    receipt_confirmed_at  TIMESTAMPTZ,
    paused_at             TIMESTAMPTZ,
    status_reason         VARCHAR(40),

    CONSTRAINT pk_funding PRIMARY KEY (funding_id),
    CONSTRAINT uq_funding_invite_token UNIQUE (invite_token),
    CONSTRAINT ck_funding_status CHECK (status IN
        ('DRAFT', 'OPEN', 'CLOSED_GOAL', 'CLOSED_DEADLINE', 'PAUSED', 'PURGED')),
    CONSTRAINT ck_funding_occasion CHECK (occasion IN ('BIRTHDAY')),
    CONSTRAINT ck_funding_grade CHECK (grade IS NULL OR grade IN ('NORMAL', 'HIGH', 'PREMIUM')),
    CONSTRAINT ck_funding_shortfall_rule CHECK (shortfall_rule IS NULL
        OR shortfall_rule IN ('OWNER_COVERS', 'SWITCH_GIFT')),
    CONSTRAINT ck_funding_surplus_rule CHECK (surplus_rule IS NULL
        OR surplus_rule IN ('SPEND_ON_GIFT', 'OWNER_RETURNS')),
    CONSTRAINT ck_funding_rules_pair CHECK ((shortfall_rule IS NULL) = (surplus_rule IS NULL)),
    CONSTRAINT ck_funding_gift_price CHECK (gift_price IS NULL OR gift_price >= 1),
    CONSTRAINT ck_funding_gift_name_price CHECK (gift_name IS NULL OR gift_price IS NOT NULL),
    CONSTRAINT ck_funding_gift_source CHECK (gift_name IS NULL
        OR gift_photo_key IS NOT NULL OR gift_shop_url IS NOT NULL),
    CONSTRAINT ck_funding_target_range CHECK (target_amount IS NULL
        OR target_amount BETWEEN 50000 AND 1000000),
    CONSTRAINT ck_funding_friend_count CHECK (expected_friend_count IS NULL
        OR expected_friend_count BETWEEN 1 AND 50),
    CONSTRAINT ck_funding_usual_gift CHECK (usual_gift_amount IS NULL OR usual_gift_amount >= 1),
    CONSTRAINT ck_funding_totals CHECK (total_reported >= 0 AND friend_report_count >= 0),
    CONSTRAINT ck_funding_owner_present CHECK (status = 'PURGED'
        OR (owner_member_id IS NOT NULL AND owner_nickname IS NOT NULL)),
    CONSTRAINT ck_funding_opened_fields CHECK (
        status NOT IN ('OPEN', 'CLOSED_GOAL', 'CLOSED_DEADLINE', 'PAUSED')
        OR (opened_at IS NOT NULL AND invite_token IS NOT NULL AND grade IS NOT NULL
            AND gift_name IS NOT NULL AND target_amount IS NOT NULL
            AND shortfall_rule IS NOT NULL AND birthday IS NOT NULL AND deadline_at IS NOT NULL)),
    CONSTRAINT ck_funding_closed_at CHECK (
        status NOT IN ('CLOSED_GOAL', 'CLOSED_DEADLINE') OR closed_at IS NOT NULL),
    CONSTRAINT ck_funding_paused_at CHECK (status <> 'PAUSED' OR paused_at IS NOT NULL),
    CONSTRAINT ck_funding_receipt_state CHECK (receipt_confirmed_at IS NULL
        OR status IN ('CLOSED_GOAL', 'CLOSED_DEADLINE', 'PURGED'))
);

-- 회원별 진행 중(OPEN · PAUSED) 1건: 펀딩 열기 동시 요청의 두 번째 방어선 → ACTIVE_FUNDING_EXISTS
CREATE UNIQUE INDEX IF NOT EXISTS uq_funding_member_active
    ON funding.funding (owner_member_id) WHERE status IN ('OPEN', 'PAUSED');
-- 회원별 작성 중(DRAFT) 1건: create_draft 동시 요청 시 기존 초안 반환(200)
CREATE UNIQUE INDEX IF NOT EXISTS uq_funding_member_draft
    ON funding.funding (owner_member_id) WHERE status = 'DRAFT';
-- find_owner_stats · find_latest_by_member · find_all_by_member_for_update
CREATE INDEX IF NOT EXISTS idx_funding_member_created
    ON funding.funding (owner_member_id, created_at DESC);
-- close_expired: OPEN이고 deadline_at <= now
CREATE INDEX IF NOT EXISTS idx_funding_open_deadline
    ON funding.funding (deadline_at) WHERE status = 'OPEN';
-- find_purgeable_ids: 종료 시각 <= cutoff인 CLOSED_*
CREATE INDEX IF NOT EXISTS idx_funding_closed_at
    ON funding.funding (closed_at) WHERE status IN ('CLOSED_GOAL', 'CLOSED_DEADLINE');
-- find_purgeable_ids: 멈춘 펀딩은 마감 · 멈춘 시각 중 늦은 때 <= cutoff (D-14 G2)
CREATE INDEX IF NOT EXISTS idx_funding_paused_purge
    ON funding.funding ((GREATEST(deadline_at, paused_at))) WHERE status = 'PAUSED';
-- find_stale_drafts: 마지막 수정 <= now - 작성 중 보관 기간(기본 30일) (D-14 G1)
CREATE INDEX IF NOT EXISTS idx_funding_draft_updated
    ON funding.funding (updated_at) WHERE status = 'DRAFT';
-- find_by_photo_keys (share 사진 정리, S2)
CREATE INDEX IF NOT EXISTS idx_funding_photo_key
    ON funding.funding (gift_photo_key) WHERE gift_photo_key IS NOT NULL;

COMMENT ON TABLE funding.funding IS '펀딩 (Funding 엔티티, Gift · FundingRules 값 객체 포함)';
COMMENT ON COLUMN funding.funding.owner_member_id IS 'member 서비스 회원 ID (외래 키 없음). PURGED 시 NULL';
COMMENT ON COLUMN funding.funding.gift_photo_key IS 'share 서비스 사진 키 문자열 (외래 키 없음)';
COMMENT ON COLUMN funding.funding.total_reported IS '종류별 신고 합계 (UNCONFIRMED 제외). 신고와 같은 트랜잭션에서 갱신';
COMMENT ON COLUMN funding.funding.status_reason IS '운영자 멈춤 · 되돌리기 이유 코드 (자유 메모는 저장하지 않음)';
COMMENT ON COLUMN funding.funding.updated_at IS '마지막 수정 시각. 작성 중 저장마다 갱신, 작성 중 30일 정리 기준 (D-14 G1)';
COMMENT ON COLUMN funding.funding.birthday IS '생일 날짜. PURGED 시 NULL (D-14 G3)';
COMMENT ON COLUMN funding.funding.gift_name IS '선물 이름. PURGED 시 NULL (D-14 G3)';

-- ---------------------------------------------------------------------
-- 2. report : 보냈어요 신고 (Report)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS funding.report (
    report_id       UUID         NOT NULL,
    funding_id      UUID         NOT NULL,
    nickname        VARCHAR(10),
    amount          INTEGER      NOT NULL,
    original_amount INTEGER,
    kind            VARCHAR(20)  NOT NULL,
    status          VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    reported_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    corrected_at    TIMESTAMPTZ,
    edit_count      SMALLINT     NOT NULL DEFAULT 0,
    first_amount    INTEGER,

    CONSTRAINT pk_report PRIMARY KEY (report_id),
    CONSTRAINT fk_report_funding FOREIGN KEY (funding_id)
        REFERENCES funding.funding (funding_id) ON DELETE CASCADE,
    CONSTRAINT ck_report_kind CHECK (kind IN ('FRIEND', 'OWNER_SHARE', 'MANUAL')),
    CONSTRAINT ck_report_status CHECK (status IN ('ACTIVE', 'UNCONFIRMED')),
    CONSTRAINT ck_report_amount CHECK (amount >= 1),
    CONSTRAINT ck_report_original_amount CHECK (original_amount IS NULL OR original_amount >= 1),
    CONSTRAINT ck_report_nickname CHECK (nickname IS NULL OR char_length(nickname) BETWEEN 1 AND 10),
    CONSTRAINT ck_report_edit_count CHECK (edit_count >= 0),
    CONSTRAINT ck_report_first_amount CHECK (
        (kind = 'FRIEND' AND first_amount >= 1) OR (kind <> 'FRIEND' AND first_amount IS NULL))
);

-- list_by_funding · list_cheerer_nicknames · aggregate · count_unconfirmed · delete_by_funding_ids
CREATE INDEX IF NOT EXISTS idx_report_funding_reported
    ON funding.report (funding_id, reported_at);
-- upsert_owner_share: 펀딩당 주인공 몫 1건 (ON CONFLICT 대상)
CREATE UNIQUE INDEX IF NOT EXISTS uq_report_owner_share
    ON funding.report (funding_id) WHERE kind = 'OWNER_SHARE';

COMMENT ON TABLE funding.report IS '보냈어요 신고 (Report). 친구 신고 report_id = 웹 앱 생성 UUID(멱등 키)';
COMMENT ON COLUMN funding.report.first_amount IS '친구 신고의 처음 신고 금액. 저장 뒤 바꾸지 않음. 친구용 모인 % 계산 전용 (ADR-017 #4)';
COMMENT ON COLUMN funding.report.nickname IS '친구 별명. 펀딩 PURGED 정리 때만 NULL, 금액은 남김 (D-14 G3). 그 밖에는 앱이 필수 검사';
COMMENT ON COLUMN funding.report.edit_count IS '친구 종료 전 수정 횟수. 상한(설정, 기본 3) 이상이면 EDIT_LIMIT_REACHED (ADR-017)';

-- ---------------------------------------------------------------------
-- 3. report_correction : 정정 이력 (CorrectionRecord, 추가 전용)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS funding.report_correction (
    correction_id   BIGINT       GENERATED ALWAYS AS IDENTITY,
    report_id       UUID         NOT NULL,
    kind            VARCHAR(20)  NOT NULL,
    previous_amount INTEGER,
    new_amount      INTEGER,
    recorded_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),

    CONSTRAINT pk_report_correction PRIMARY KEY (correction_id),
    CONSTRAINT fk_report_correction_report FOREIGN KEY (report_id)
        REFERENCES funding.report (report_id) ON DELETE CASCADE,
    CONSTRAINT ck_report_correction_kind CHECK (kind IN
        ('FRIEND_EDIT', 'AMOUNT_FIX', 'UNCONFIRMED', 'RESTORE', 'MANUAL_ADD'))
);

CREATE INDEX IF NOT EXISTS idx_report_correction_report
    ON funding.report_correction (report_id, recorded_at);

COMMENT ON TABLE funding.report_correction IS '신고 정정 이력 (CorrectionRecord). 추가 전용, 수정 없음. 삭제는 보관 기간 정리(D-14) · 탈퇴 때만';

-- ---------------------------------------------------------------------
-- 4. receiver : 받을 곳 (Receiver, 암호문만 저장)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS funding.receiver (
    funding_id    UUID         NOT NULL,
    receiver_type VARCHAR(20)  NOT NULL,
    cipher_text   TEXT         NOT NULL,
    masked_value  VARCHAR(40)  NOT NULL,
    visibility    VARCHAR(10)  NOT NULL DEFAULT 'VISIBLE',
    delete_due_at TIMESTAMPTZ,

    CONSTRAINT pk_receiver PRIMARY KEY (funding_id),
    CONSTRAINT fk_receiver_funding FOREIGN KEY (funding_id)
        REFERENCES funding.funding (funding_id) ON DELETE CASCADE,
    CONSTRAINT ck_receiver_type CHECK (receiver_type IN ('TRANSFER_LINK', 'BANK_ACCOUNT')),
    CONSTRAINT ck_receiver_visibility CHECK (visibility IN ('VISIBLE', 'HIDDEN'))
);

-- delete_due: 삭제 기한 <= now인 행
CREATE INDEX IF NOT EXISTS idx_receiver_delete_due
    ON funding.receiver (delete_due_at) WHERE delete_due_at IS NOT NULL;

COMMENT ON TABLE funding.receiver IS '받을 곳 (Receiver). 평문 없음. 삭제는 행 삭제(삭제 여부 컬럼 없음)';
COMMENT ON COLUMN funding.receiver.cipher_text IS 'KMS 받을 곳 전용 키 봉투 암호화 결과 (KeyCipherPort.encrypt)';
COMMENT ON COLUMN funding.receiver.masked_value IS '가림값: 링크 "연결됨", 계좌 은행 이름 + 끝 4자리';

-- ---------------------------------------------------------------------
-- 5. activity_log : 측정 · 운영 기록 (ActivityLogEntry, 추가 전용, NFR-21)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS funding.activity_log (
    log_id      BIGINT        GENERATED ALWAYS AS IDENTITY,
    event_name  VARCHAR(50)   NOT NULL,
    occurred_at TIMESTAMPTZ   NOT NULL,
    funding_id  UUID,
    step        VARCHAR(40),
    choice      VARCHAR(40),
    amount      NUMERIC(10,4),

    CONSTRAINT pk_activity_log PRIMARY KEY (log_id)
);

CREATE INDEX IF NOT EXISTS idx_activity_log_occurred
    ON funding.activity_log (occurred_at);
CREATE INDEX IF NOT EXISTS idx_activity_log_event_occurred
    ON funding.activity_log (event_name, occurred_at);
-- count_recent: 펀딩별 금액 확인 24시간 횟수 (ADR-017 목표 금액 역산 방지)
CREATE INDEX IF NOT EXISTS idx_activity_log_funding_event
    ON funding.activity_log (funding_id, event_name, occurred_at);

COMMENT ON TABLE funding.activity_log IS '측정 · 운영 기록. 이름 · 연락처 · 계좌번호 · 송금 링크 · 토큰 값 저장 금지 (NFR-21)';
COMMENT ON COLUMN funding.activity_log.amount IS '금액 비율(amount_ratio). 원래 금액 저장 금지';

COMMIT;
```

## 3. 운영 계정 권한 (DevOps 실행, 참고)

- 앱 계정 `funding_app`은 `funding` 스키마에만 권한. member · share 스키마 권한 없음(서비스별 스키마 원칙)  
- `activity_log`는 추가 전용: 앱 계정에 UPDATE · DELETE를 주지 않음  
- `report_correction`은 탈퇴 때 펀딩 삭제의 연쇄 삭제(ON DELETE CASCADE)로 지워짐.  
  D-14부터 보관 기간 정리는 신고 행을 남기고(별명만 NULL) 정정 이력만 지우므로 앱 계정에 DELETE를 줌.  
  UPDATE는 주지 않아 추가 전용(수정 없음)은 유지됨  
- 정리 작업 SQL 요지(D-14 G3, 연월화 = `date_trunc('month', 칸 AT TIME ZONE 'Asia/Seoul') AT TIME ZONE 'Asia/Seoul'`)  
  - `DELETE FROM report_correction WHERE report_id IN (SELECT report_id FROM report WHERE funding_id = ANY($1))`  
  - `UPDATE report SET nickname = NULL, reported_at = 연월화(reported_at), corrected_at = 연월화(corrected_at) WHERE funding_id = ANY($1)`  
  - `DELETE FROM receiver WHERE funding_id = ANY($1)`  
  - `UPDATE funding SET status = 'PURGED', owner_member_id · owner_nickname · invite_token · gift_name · birthday ·`  
    `gift_shop_url · gift_photo_key · usual_gift_amount = NULL, 시각 7개 = 연월화(...) WHERE funding_id = ANY($1)`  
    `AND status IN ('CLOSED_GOAL', 'CLOSED_DEADLINE', 'PAUSED')`  
- 작성 중 정리(D-14 G1): `DELETE FROM funding WHERE funding_id = ANY($1) AND status = 'DRAFT'` (받을 곳 · 신고 CASCADE)

```sql
-- 계정 생성은 DevOps 절차(비밀번호는 비밀값 저장소). 아래는 권한 부여만
GRANT USAGE ON SCHEMA funding TO funding_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON funding.funding, funding.report, funding.receiver TO funding_app;
GRANT SELECT, INSERT, DELETE ON funding.report_correction TO funding_app;  -- DELETE: 보관 기간 정리(D-14)
GRANT SELECT, INSERT ON funding.activity_log TO funding_app;
REVOKE ALL ON SCHEMA funding FROM PUBLIC;
```

## 4. 검증 결과 (2026-12-11, 실제 실행)

- 환경: Docker `postgres:16-alpine` 임시 컨테이너(검증 뒤 삭제)  
- DDL 1회 실행 종료 코드 0, 재실행 종료 코드 0(NOTICE "already exists, skipping"만 출력)  
- 동작 확인 쿼리(펀딩 데이터 설계서 5장 SQL 패턴)

| 확인 항목 | 결과 |
|-----------|------|
| DRAFT → OPEN 조건부 갱신(`WHERE status = 'DRAFT'`) | UPDATE 1 |
| 같은 report_id 신고 두 번(`ON CONFLICT (report_id) DO NOTHING`) | INSERT 1 → INSERT 0 (멱등) |
| 주인공 몫 두 번 저장(`ON CONFLICT (funding_id) WHERE kind = 'OWNER_SHARE'`) | 1행, 금액 20,000으로 교체 |
| 마감 일괄 종료(`FOR UPDATE SKIP LOCKED` + `status = 'OPEN'` 재확인) | CLOSED_DEADLINE 1건 |
| 받을 곳 기한 삭제(`delete_due_at <= now()`) | 행 1개 삭제 |
| 보관 기간 정리(신고 삭제 + 식별 항목 NULL + PURGED) | PURGED, 회원 ID NULL, 합계 유지 |
| 거부 기대 1: 필수 항목 없이 OPEN | `ck_funding_opened_fields` 위반 ERROR |
| 거부 기대 2: 같은 회원 DRAFT 2건 | `uq_funding_member_draft` 위반 ERROR |
| 거부 기대 3: 신고 금액 0원 | `ck_report_amount` 위반 ERROR |

- 미확인: 동시 요청 부하(두 세션 경합) 시험, AWS 관리형 DB에서의 실행. 개발 단계 통합 시험에서 확인
- 2026-12-11 HighLevel 리뷰 반영(ADR-017): `report.edit_count`, `idx_activity_log_funding_event` 추가.
  같은 날 `postgres:16-alpine` 임시 컨테이너에서 DDL 1회 · 재실행 모두 종료 코드 0, `edit_count` 기본값 0 확인,
  펀딩별 24시간 확인 횟수 쿼리가 `idx_activity_log_funding_event` 인덱스만 읽음(Index Only Scan) 확인
- 2026-12-11 가디언 재리뷰 보완(ADR-017 #4): `report.first_amount` · `ck_report_first_amount` 추가.  
  친구 신고만 값이 있고(1 이상) 수정 · 정정 때 바꾸지 않음. 친구용 모인 % 합계 = 주인공 몫 + 직접 더한 금액 +  
  친구 신고(ACTIVE)의 `first_amount` 합. 실행 결과는 아래 DDL 재실행 기록 참고  
- 2026-12-12 담당자 결정 D-14(개인정보 보관 공백 G1 ~ G3) 반영: `funding.updated_at` · `idx_funding_draft_updated` ·  
  `idx_funding_paused_purge` 추가, `report.nickname` NULL 허용(`ck_report_nickname` 조건 변경),  
  `report_correction` 앱 계정 DELETE 권한 추가. 기존 행의 `updated_at`은 마이그레이션에서 `created_at`으로 채움.  
  이 변경의 DDL 실행 확인은 설계 단계에서 하지 않음(서버 미기동). 개발 단계 Alembic 0003 통합 시험으로 확인
