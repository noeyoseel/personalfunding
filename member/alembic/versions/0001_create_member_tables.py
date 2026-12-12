"""member 스키마 테이블 생성: member, pending_deletion (설계서 member-schema.md 버전 0001).

여러 번 실행해도 오류가 없도록 IF NOT EXISTS를 씀. 서비스 계정은 DB의 스키마 생성 권한이 없으므로
스키마가 이미 있으면 만들지 않음(로컬 init 스크립트 또는 인프라 코드가 먼저 만듦).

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
        IF NOT EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'member') THEN
            CREATE SCHEMA member;
        END IF;
    END
    $$
    """,
    """
    CREATE TABLE IF NOT EXISTS member.member (
        member_id        UUID         NOT NULL DEFAULT gen_random_uuid(),
        kakao_member_no  VARCHAR(32)  NOT NULL,
        nickname         VARCHAR(100) NOT NULL,
        joined_at        TIMESTAMPTZ  NOT NULL,
        last_login_at    TIMESTAMPTZ  NOT NULL,
        CONSTRAINT pk_member PRIMARY KEY (member_id),
        CONSTRAINT uq_member_kakao_member_no UNIQUE (kakao_member_no),
        CONSTRAINT ck_member_nickname_not_blank CHECK (length(btrim(nickname)) > 0),
        CONSTRAINT ck_member_login_after_join CHECK (last_login_at >= joined_at)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS member.pending_deletion (
        member_id       UUID        NOT NULL,
        requested_at    TIMESTAMPTZ NOT NULL,
        attempt_count   INTEGER     NOT NULL DEFAULT 0,
        last_failed_at  TIMESTAMPTZ NULL,
        CONSTRAINT pk_pending_deletion PRIMARY KEY (member_id),
        CONSTRAINT ck_pending_deletion_attempt_count CHECK (attempt_count >= 0)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_pending_deletion_requested_at
        ON member.pending_deletion (requested_at, member_id)
    """,
    "COMMENT ON TABLE member.member IS '회원. 탈퇴 시 즉시 물리 삭제'",
    "COMMENT ON COLUMN member.member.member_id IS '회원 ID (UUID, JWT sub)'",
    "COMMENT ON COLUMN member.member.kakao_member_no IS '카카오 회원 번호 (개인정보, 로그 금지)'",
    "COMMENT ON COLUMN member.member.nickname IS '카카오 닉네임 (개인정보, 친구 화면 주인공 이름)'",
    "COMMENT ON COLUMN member.member.joined_at IS '가입 시각 (UTC)'",
    "COMMENT ON COLUMN member.member.last_login_at IS '마지막 로그인 시각 (UTC)'",
    "COMMENT ON TABLE member.pending_deletion IS '탈퇴 회원의 funding 데이터 삭제 대기 (개인정보 없음)'",
    "COMMENT ON COLUMN member.pending_deletion.member_id IS '탈퇴한 회원 ID'",
    "COMMENT ON COLUMN member.pending_deletion.requested_at IS '삭제 요청 시각 (UTC)'",
    "COMMENT ON COLUMN member.pending_deletion.attempt_count IS 'funding 삭제 실패 횟수. 12 이상이면 지연 알림'",
    "COMMENT ON COLUMN member.pending_deletion.last_failed_at IS '마지막 실패 시각 (UTC)'",
]


def upgrade() -> None:
    """member 스키마의 테이블·인덱스·주석을 만듦."""
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    """테이블만 지움. 스키마는 인프라가 만든 것이므로 남김."""
    op.execute("DROP TABLE IF EXISTS member.pending_deletion")
    op.execute("DROP TABLE IF EXISTS member.member")
