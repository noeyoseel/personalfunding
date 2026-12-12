"""담당자 결정 D-14(개인정보 보관 공백 G1 ~ G3)에 필요한 칸 · 제약 · 색인.

- funding.updated_at 추가(작성 중 마지막 수정 시각, G1). 기존 행은 created_at으로 채운 뒤 NOT NULL · 기본값 now()
- 색인 idx_funding_draft_updated(작성 중 정리, G1) · idx_funding_paused_purge(멈춘 펀딩 정리, G2)
- report.nickname NULL 허용(정리 때 별명만 비우고 금액은 남김, G3). ck_report_nickname은 NULL을 명시적으로 허용
앱 계정의 report_correction DELETE 권한은 DevOps 절차(0001과 같이 GRANT는 포함하지 않음).

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

FUNDING = "funding.funding"
REPORT = "funding.report"
NICKNAME_CHECK_NULLABLE = "nickname IS NULL OR char_length(nickname) BETWEEN 1 AND 10"
NICKNAME_CHECK_BEFORE = "char_length(nickname) BETWEEN 1 AND 10"

UPGRADE = [
    f"ALTER TABLE {FUNDING} ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ",
    f"UPDATE {FUNDING} SET updated_at = created_at WHERE updated_at IS NULL",
    f"ALTER TABLE {FUNDING} ALTER COLUMN updated_at SET DEFAULT now()",
    f"ALTER TABLE {FUNDING} ALTER COLUMN updated_at SET NOT NULL",
    f"COMMENT ON COLUMN {FUNDING}.updated_at IS "
    "'마지막 수정 시각. 작성 중 저장마다 갱신, 작성 중 30일 정리 기준 (D-14 G1)'",
    f"CREATE INDEX IF NOT EXISTS idx_funding_draft_updated ON {FUNDING} (updated_at) WHERE status = 'DRAFT'",
    f"CREATE INDEX IF NOT EXISTS idx_funding_paused_purge ON {FUNDING} "
    "((GREATEST(deadline_at, paused_at))) WHERE status = 'PAUSED'",
    f"COMMENT ON COLUMN {FUNDING}.birthday IS '생일 날짜. PURGED 시 NULL (D-14 G3)'",
    f"COMMENT ON COLUMN {FUNDING}.gift_name IS '선물 이름. PURGED 시 NULL (D-14 G3)'",
    f"ALTER TABLE {REPORT} ALTER COLUMN nickname DROP NOT NULL",
    f"ALTER TABLE {REPORT} DROP CONSTRAINT IF EXISTS ck_report_nickname",
    f"ALTER TABLE {REPORT} ADD CONSTRAINT ck_report_nickname CHECK ({NICKNAME_CHECK_NULLABLE})",
    f"COMMENT ON COLUMN {REPORT}.nickname IS "
    "'친구 별명. 펀딩 PURGED 정리 때만 NULL, 금액은 남김 (D-14 G3). 그 밖에는 앱이 필수 검사'",
]

# 되돌리기: 별명이 빈 신고는 0002 기준으로는 정리 때 지워졌어야 할 행이라 지운 뒤 NOT NULL을 되돌림
DOWNGRADE = [
    f"DELETE FROM {REPORT} WHERE nickname IS NULL",
    f"ALTER TABLE {REPORT} DROP CONSTRAINT IF EXISTS ck_report_nickname",
    f"ALTER TABLE {REPORT} ADD CONSTRAINT ck_report_nickname CHECK ({NICKNAME_CHECK_BEFORE})",
    f"ALTER TABLE {REPORT} ALTER COLUMN nickname SET NOT NULL",
    f"COMMENT ON COLUMN {REPORT}.nickname IS NULL",
    f"COMMENT ON COLUMN {FUNDING}.birthday IS NULL",
    f"COMMENT ON COLUMN {FUNDING}.gift_name IS NULL",
    "DROP INDEX IF EXISTS funding.idx_funding_paused_purge",
    "DROP INDEX IF EXISTS funding.idx_funding_draft_updated",
    f"ALTER TABLE {FUNDING} DROP COLUMN IF EXISTS updated_at",
]


def upgrade() -> None:
    """칸 추가 · 채우기 · 제약 · 색인을 순서대로 실행함."""
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    """0002 상태로 되돌림. 별명이 빈(정리된) 신고 행은 지워짐."""
    for statement in DOWNGRADE:
        op.execute(statement)
