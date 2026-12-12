"""funding 스키마 초기 생성(펀딩 · 신고 · 정정 이력 · 받을 곳 · 측정 기록).

기준: docs/design/database/funding-schema.md 의 DDL. 문장은 op.execute로 그대로 실행함(IF NOT EXISTS라 재실행 안전).
스키마 생성 · 계정 생성 · GRANT는 DevOps 절차라 포함하지 않음(스키마가 있어야 실행됨). report.first_amount 설명은 D-04에 맞춰 문구만 바꿨음.

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

STATEMENTS = [
    """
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
)
    """,
    """
CREATE UNIQUE INDEX IF NOT EXISTS uq_funding_member_active
    ON funding.funding (owner_member_id) WHERE status IN ('OPEN', 'PAUSED')
    """,
    """
CREATE UNIQUE INDEX IF NOT EXISTS uq_funding_member_draft
    ON funding.funding (owner_member_id) WHERE status = 'DRAFT'
    """,
    """
CREATE INDEX IF NOT EXISTS idx_funding_member_created
    ON funding.funding (owner_member_id, created_at DESC)
    """,
    """
CREATE INDEX IF NOT EXISTS idx_funding_open_deadline
    ON funding.funding (deadline_at) WHERE status = 'OPEN'
    """,
    """
CREATE INDEX IF NOT EXISTS idx_funding_closed_at
    ON funding.funding (closed_at) WHERE status IN ('CLOSED_GOAL', 'CLOSED_DEADLINE')
    """,
    """
CREATE INDEX IF NOT EXISTS idx_funding_photo_key
    ON funding.funding (gift_photo_key) WHERE gift_photo_key IS NOT NULL
    """,
    """
COMMENT ON TABLE funding.funding IS '펀딩 (Funding 엔티티, Gift · FundingRules 값 객체 포함)'
    """,
    """
COMMENT ON COLUMN funding.funding.owner_member_id IS 'member 서비스 회원 ID (외래 키 없음). PURGED 시 NULL'
    """,
    """
COMMENT ON COLUMN funding.funding.gift_photo_key IS 'share 서비스 사진 키 문자열 (외래 키 없음)'
    """,
    """
COMMENT ON COLUMN funding.funding.total_reported IS '종류별 신고 합계 (UNCONFIRMED 제외). 신고와 같은 트랜잭션에서 갱신'
    """,
    """
COMMENT ON COLUMN funding.funding.status_reason IS '운영자 멈춤 · 되돌리기 이유 코드 (자유 메모는 저장하지 않음)'
    """,
    """
CREATE TABLE IF NOT EXISTS funding.report (
    report_id       UUID         NOT NULL,
    funding_id      UUID         NOT NULL,
    nickname        VARCHAR(10)  NOT NULL,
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
    CONSTRAINT ck_report_nickname CHECK (char_length(nickname) BETWEEN 1 AND 10),
    CONSTRAINT ck_report_edit_count CHECK (edit_count >= 0),
    CONSTRAINT ck_report_first_amount CHECK (
        (kind = 'FRIEND' AND first_amount >= 1) OR (kind <> 'FRIEND' AND first_amount IS NULL))
)
    """,
    """
CREATE INDEX IF NOT EXISTS idx_report_funding_reported
    ON funding.report (funding_id, reported_at)
    """,
    """
CREATE UNIQUE INDEX IF NOT EXISTS uq_report_owner_share
    ON funding.report (funding_id) WHERE kind = 'OWNER_SHARE'
    """,
    """
COMMENT ON TABLE funding.report IS '보냈어요 신고 (Report). 친구 신고 report_id = 웹 앱 생성 UUID(멱등 키)'
    """,
    """
COMMENT ON COLUMN funding.report.first_amount IS '친구 신고의 처음 신고 금액. 저장 뒤 바꾸지 않음. 친구 화면 계산에는 쓰지 않음 (D-04)'
    """,
    """
COMMENT ON COLUMN funding.report.edit_count IS '친구 종료 전 수정 횟수. 상한(설정, 기본 3) 이상이면 EDIT_LIMIT_REACHED (ADR-017)'
    """,
    """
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
        ('FRIEND_EDIT', 'AMOUNT_FIX', 'UNCONFIRMED', 'MANUAL_ADD'))
)
    """,
    """
CREATE INDEX IF NOT EXISTS idx_report_correction_report
    ON funding.report_correction (report_id, recorded_at)
    """,
    """
COMMENT ON TABLE funding.report_correction IS '신고 정정 이력 (CorrectionRecord). 추가 전용, 수정 · 삭제 없음(보관 기간 정리 · 탈퇴 제외)'
    """,
    """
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
)
    """,
    """
CREATE INDEX IF NOT EXISTS idx_receiver_delete_due
    ON funding.receiver (delete_due_at) WHERE delete_due_at IS NOT NULL
    """,
    """
COMMENT ON TABLE funding.receiver IS '받을 곳 (Receiver). 평문 없음. 삭제는 행 삭제(삭제 여부 컬럼 없음)'
    """,
    """
COMMENT ON COLUMN funding.receiver.cipher_text IS 'KMS 받을 곳 전용 키 봉투 암호화 결과 (KeyCipherPort.encrypt)'
    """,
    """
COMMENT ON COLUMN funding.receiver.masked_value IS '가림값: 링크 "연결됨", 계좌 은행 이름 + 끝 4자리'
    """,
    """
CREATE TABLE IF NOT EXISTS funding.activity_log (
    log_id      BIGINT        GENERATED ALWAYS AS IDENTITY,
    event_name  VARCHAR(50)   NOT NULL,
    occurred_at TIMESTAMPTZ   NOT NULL,
    funding_id  UUID,
    step        VARCHAR(40),
    choice      VARCHAR(40),
    amount      NUMERIC(10,4),

    CONSTRAINT pk_activity_log PRIMARY KEY (log_id)
)
    """,
    """
CREATE INDEX IF NOT EXISTS idx_activity_log_occurred
    ON funding.activity_log (occurred_at)
    """,
    """
CREATE INDEX IF NOT EXISTS idx_activity_log_event_occurred
    ON funding.activity_log (event_name, occurred_at)
    """,
    """
CREATE INDEX IF NOT EXISTS idx_activity_log_funding_event
    ON funding.activity_log (funding_id, event_name, occurred_at)
    """,
    """
COMMENT ON TABLE funding.activity_log IS '측정 · 운영 기록. 이름 · 연락처 · 계좌번호 · 송금 링크 · 토큰 값 저장 금지 (NFR-21)'
    """,
    """
COMMENT ON COLUMN funding.activity_log.amount IS '금액 비율(amount_ratio). 원래 금액 저장 금지'
    """,
]


def upgrade() -> None:
    """DDL 문장을 순서대로 실행함."""
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    """초기 버전이라 되돌리기를 지원하지 않음(데이터 손실 방지). 필요하면 스키마를 직접 정리함."""
    raise NotImplementedError("0001 이전으로 되돌리지 않음")
