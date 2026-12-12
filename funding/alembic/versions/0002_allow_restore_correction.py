"""정정 이력 종류에 RESTORE(확인 안 됨 되돌리기)를 추가함.

ck_report_correction_kind 제약을 RESTORE를 포함하도록 바꿈. 0001은 수정하지 않음.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLE = "funding.report_correction"
CONSTRAINT = "ck_report_correction_kind"
KINDS_WITH_RESTORE = "('FRIEND_EDIT', 'AMOUNT_FIX', 'UNCONFIRMED', 'RESTORE', 'MANUAL_ADD')"
KINDS_BEFORE = "('FRIEND_EDIT', 'AMOUNT_FIX', 'UNCONFIRMED', 'MANUAL_ADD')"


def upgrade() -> None:
    """종류 제약을 RESTORE 포함으로 교체함."""
    op.execute(f"ALTER TABLE {TABLE} DROP CONSTRAINT IF EXISTS {CONSTRAINT}")
    op.execute(f"ALTER TABLE {TABLE} ADD CONSTRAINT {CONSTRAINT} CHECK (kind IN {KINDS_WITH_RESTORE})")


def downgrade() -> None:
    """RESTORE 이력을 지운 뒤 이전 제약으로 되돌림(이력 행이 남아 있으면 제약 추가가 실패하므로 먼저 삭제)."""
    op.execute(f"DELETE FROM {TABLE} WHERE kind = 'RESTORE'")
    op.execute(f"ALTER TABLE {TABLE} DROP CONSTRAINT IF EXISTS {CONSTRAINT}")
    op.execute(f"ALTER TABLE {TABLE} ADD CONSTRAINT {CONSTRAINT} CHECK (kind IN {KINDS_BEFORE})")
