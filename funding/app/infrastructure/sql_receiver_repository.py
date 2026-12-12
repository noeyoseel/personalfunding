"""받을 곳 저장소 어댑터: 암호문과 가림값만 저장함. 평문은 이 계층에 오지 않음."""

from datetime import datetime

from app.application.ports import ReceiverRepositoryPort
from app.domain.model import Receiver, ReceiverType, ReceiverVisibility
from app.infrastructure.sql_unit_of_work import current_connection, translate_db_errors


class SqlReceiverRepository(ReceiverRepositoryPort):
    """ReceiverRepositoryPort 구현."""

    @translate_db_errors
    def find(self, funding_id: str) -> Receiver | None:
        """받을 곳을 읽음."""
        row = (
            current_connection()
            .execute(
                "SELECT funding_id, receiver_type, cipher_text, masked_value, visibility, delete_due_at "
                "FROM receiver WHERE funding_id = %s::uuid",
                (funding_id,),
            )
            .fetchone()
        )
        if row is None:
            return None
        return Receiver(
            funding_id=str(row["funding_id"]),
            receiver_type=ReceiverType(row["receiver_type"]),
            cipher_text=row["cipher_text"],
            masked_value=row["masked_value"],
            visibility=ReceiverVisibility(row["visibility"]),
            delete_due_at=row["delete_due_at"],
        )

    @translate_db_errors
    def upsert(self, receiver: Receiver) -> None:
        """받을 곳을 추가하거나 덮어씀."""
        current_connection().execute(
            "INSERT INTO receiver (funding_id, receiver_type, cipher_text, masked_value, visibility, delete_due_at) "
            "VALUES (%s::uuid, %s, %s, %s, %s, %s) ON CONFLICT (funding_id) DO UPDATE SET "
            "receiver_type = EXCLUDED.receiver_type, cipher_text = EXCLUDED.cipher_text, "
            "masked_value = EXCLUDED.masked_value, visibility = EXCLUDED.visibility, "
            "delete_due_at = EXCLUDED.delete_due_at",
            (
                receiver.funding_id,
                receiver.receiver_type.value,
                receiver.cipher_text,
                receiver.masked_value,
                receiver.visibility.value,
                receiver.delete_due_at,
            ),
        )

    @translate_db_errors
    def hide(self, funding_id: str, delete_due_at: datetime) -> None:
        """받을 곳을 가리고 삭제 기한을 정함."""
        current_connection().execute(
            "UPDATE receiver SET visibility = 'HIDDEN', delete_due_at = %s WHERE funding_id = %s::uuid",
            (delete_due_at, funding_id),
        )

    @translate_db_errors
    def show(self, funding_id: str) -> None:
        """받을 곳을 다시 보이게 하고 삭제 기한을 비움."""
        current_connection().execute(
            "UPDATE receiver SET visibility = 'VISIBLE', delete_due_at = NULL WHERE funding_id = %s::uuid",
            (funding_id,),
        )

    @translate_db_errors
    def delete(self, funding_id: str) -> bool:
        """받을 곳 행을 삭제함."""
        cursor = current_connection().execute("DELETE FROM receiver WHERE funding_id = %s::uuid", (funding_id,))
        return cursor.rowcount > 0

    @translate_db_errors
    def delete_due(self, now: datetime, limit: int) -> list[str]:
        """삭제 기한이 지난 받을 곳을 SKIP LOCKED로 골라 삭제하고 펀딩 ID를 반환함."""
        rows = (
            current_connection()
            .execute(
                "DELETE FROM receiver WHERE funding_id IN (SELECT funding_id FROM receiver "
                "WHERE delete_due_at IS NOT NULL AND delete_due_at <= %s ORDER BY delete_due_at LIMIT %s "
                "FOR UPDATE SKIP LOCKED) RETURNING funding_id",
                (now, limit),
            )
            .fetchall()
        )
        return [str(row["funding_id"]) for row in rows]
