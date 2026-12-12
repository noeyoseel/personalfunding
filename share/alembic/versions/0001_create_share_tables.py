"""share 스키마 테이블 생성: photo, closing_card, activity_log (설계서 share-schema.md 버전 0001).

여러 번 실행해도 오류가 없도록 IF NOT EXISTS를 씀. 서비스 계정은 DB의 스키마 생성 권한이 없으므로
스키마가 이미 있으면 만들지 않음(로컬 init 스크립트 또는 인프라 코드가 먼저 만듦).
권한(GRANT) 부분은 운영 계정 생성 뒤 인프라 코드가 실행하므로 이 마이그레이션에 넣지 않음.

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
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'share') THEN
            CREATE SCHEMA share;
        END IF;
    END
    $$
    """,
    """
    CREATE TABLE IF NOT EXISTS share.photo (
        photo_key        VARCHAR(64)  NOT NULL,
        storage_path     VARCHAR(200) NOT NULL,
        owner_member_id  UUID         NOT NULL,
        purpose          VARCHAR(10)  NOT NULL,
        width            INTEGER      NOT NULL,
        height           INTEGER      NOT NULL,
        byte_size        INTEGER      NOT NULL,
        uploaded_at      TIMESTAMPTZ  NOT NULL,
        funding_id       UUID         NULL,
        linked_at        TIMESTAMPTZ  NULL,
        CONSTRAINT pk_photo PRIMARY KEY (photo_key),
        CONSTRAINT uq_photo_storage_path UNIQUE (storage_path),
        CONSTRAINT ck_photo_key_format CHECK (photo_key ~ '^[A-Za-z0-9_-]{22,64}$'),
        CONSTRAINT ck_photo_purpose CHECK (purpose IN ('GIFT', 'PURCHASE')),
        CONSTRAINT ck_photo_width CHECK (width BETWEEN 1 AND 1280),
        CONSTRAINT ck_photo_height CHECK (height BETWEEN 1 AND 1280),
        CONSTRAINT ck_photo_byte_size CHECK (byte_size > 0),
        CONSTRAINT ck_photo_link_pair CHECK ((funding_id IS NULL) = (linked_at IS NULL))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS share.closing_card (
        funding_id         UUID        NOT NULL,
        owner_member_id    UUID        NOT NULL,
        phrase_id          VARCHAR(20) NOT NULL,
        has_extra_line     BOOLEAN     NOT NULL DEFAULT FALSE,
        photo_key          VARCHAR(64) NULL,
        invite_token_hash  CHAR(64)    NOT NULL,
        saved_at           TIMESTAMPTZ NOT NULL,
        CONSTRAINT pk_closing_card PRIMARY KEY (funding_id),
        CONSTRAINT uq_closing_card_invite_token_hash UNIQUE (invite_token_hash),
        CONSTRAINT ck_closing_card_token_hash_hex CHECK (invite_token_hash ~ '^[0-9a-f]{64}$'),
        CONSTRAINT fk_closing_card_photo FOREIGN KEY (photo_key)
            REFERENCES share.photo (photo_key) ON DELETE SET NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_closing_card_photo_key
        ON share.closing_card (photo_key)
        WHERE photo_key IS NOT NULL
    """,
    """
    CREATE TABLE IF NOT EXISTS share.activity_log (
        log_id       BIGINT GENERATED ALWAYS AS IDENTITY,
        event_name   VARCHAR(50)   NOT NULL,
        occurred_at  TIMESTAMPTZ   NOT NULL,
        funding_id   UUID          NULL,
        step         VARCHAR(50)   NULL,
        choice       VARCHAR(50)   NULL,
        amount       NUMERIC(10,4) NULL,
        CONSTRAINT pk_activity_log PRIMARY KEY (log_id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_activity_log_occurred_at
        ON share.activity_log (occurred_at)
    """,
    "COMMENT ON SCHEMA share IS 'share 서비스 전용 스키마 (사진, 마무리 카드, 측정 기록)'",
    "COMMENT ON TABLE share.photo IS '처리된 사진 메타. 파일은 객체 저장소, 원본 미저장'",
    "COMMENT ON COLUMN share.photo.photo_key IS '추측 불가 사진 키 (128비트 이상, URL 안전)'",
    "COMMENT ON COLUMN share.photo.storage_path IS '객체 저장소 경로 photos/{photo_key}.jpg'",
    "COMMENT ON COLUMN share.photo.owner_member_id IS '올린 회원 ID (member 외래 키 없음)'",
    "COMMENT ON COLUMN share.photo.purpose IS 'GIFT=선물 사진, PURCHASE=구매 인증 사진'",
    "COMMENT ON COLUMN share.photo.uploaded_at IS '업로드 시각 (정리 유예 24시간 기준)'",
    "COMMENT ON COLUMN share.photo.funding_id IS '카드에 연결된 펀딩 ID (PURCHASE만, funding 외래 키 없음)'",
    "COMMENT ON COLUMN share.photo.linked_at IS '카드 연결 시각'",
    "COMMENT ON TABLE share.closing_card IS '마무리 카드. 펀딩 1개당 1장. exists=false 확인 시에만 정리'",
    "COMMENT ON COLUMN share.closing_card.funding_id IS '펀딩 ID (funding 외래 키 없음)'",
    "COMMENT ON COLUMN share.closing_card.phrase_id IS '인사 문구 ID (문구 본문은 설정값)'",
    "COMMENT ON COLUMN share.closing_card.has_extra_line IS '선물 바꿈 안내 문장 표시 여부'",
    "COMMENT ON COLUMN share.closing_card.photo_key IS '구매 인증 사진 키'",
    "COMMENT ON COLUMN share.closing_card.invite_token_hash IS '초대 토큰 SHA-256 16진 (원문 미저장)'",
    "COMMENT ON TABLE share.activity_log IS '측정 기록 (회원 ID, 이름, 연락처, 계좌번호, 링크 제외)'",
    "COMMENT ON COLUMN share.activity_log.event_name IS 'share_sent | closing_card_saved'",
    "COMMENT ON COLUMN share.activity_log.step IS '공유: shareType, 카드: 사진 있음/없음'",
    "COMMENT ON COLUMN share.activity_log.choice IS '공유: channel, 카드: 문구 ID'",
    "COMMENT ON COLUMN share.activity_log.amount IS 'share는 항상 NULL (funding 형식 통일용)'",
]


def upgrade() -> None:
    """share 스키마의 테이블·인덱스·주석을 만듦."""
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    """테이블만 지움. 스키마는 인프라가 만든 것이므로 남김."""
    op.execute("DROP TABLE IF EXISTS share.activity_log")
    op.execute("DROP TABLE IF EXISTS share.closing_card")
    op.execute("DROP TABLE IF EXISTS share.photo")
