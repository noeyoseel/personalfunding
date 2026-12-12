"""신고 저장소 어댑터: 신고와 정정 이력. 펀딩 행 잠금을 잡은 요청 안에서만 호출됨."""

from typing import Any

from app.application.ports import ReportRepositoryPort
from app.domain.model import CorrectionRecord, Report, ReportKind, ReportStatus, ReportTotals
from app.infrastructure.sql_unit_of_work import current_connection, translate_db_errors

_STATS_TIME_ZONE = "Asia/Seoul"  # funding_rules.KST(UTC+9 고정)와 같은 시간대. 1988년 뒤 서머타임 없음


def _month_floor(column: str) -> str:
    """칸 값을 한국 시간 그 달 1일 0시로 낮추는 SQL 식(NULL은 NULL)."""
    return f"(date_trunc('month', {column} AT TIME ZONE '{_STATS_TIME_ZONE}') AT TIME ZONE '{_STATS_TIME_ZONE}')"


_COLUMNS = (
    "report_id, funding_id, nickname, amount, original_amount, kind, status, reported_at, corrected_at, "
    "edit_count, first_amount"
)


def _to_report(row: dict[str, Any]) -> Report:
    """DB 행을 신고 엔티티로 바꿈."""
    return Report(
        report_id=str(row["report_id"]),
        funding_id=str(row["funding_id"]),
        nickname=row["nickname"],
        amount=row["amount"],
        original_amount=row["original_amount"],
        kind=ReportKind(row["kind"]),
        status=ReportStatus(row["status"]),
        reported_at=row["reported_at"],
        corrected_at=row["corrected_at"],
        edit_count=row["edit_count"],
        first_amount=row["first_amount"],
    )


class SqlReportRepository(ReportRepositoryPort):
    """ReportRepositoryPort 구현."""

    @translate_db_errors
    def insert(self, report: Report) -> None:
        """신고를 추가함. 신고 ID가 겹치면 RepositoryConflict."""
        current_connection().execute(
            "INSERT INTO report (report_id, funding_id, nickname, amount, original_amount, kind, status, "
            "reported_at, corrected_at, edit_count, first_amount) VALUES "
            "(%s::uuid, %s::uuid, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                report.report_id,
                report.funding_id,
                report.nickname,
                report.amount,
                report.original_amount,
                report.kind.value,
                report.status.value,
                report.reported_at,
                report.corrected_at,
                report.edit_count,
                report.first_amount,
            ),
        )

    @translate_db_errors
    def find(self, report_id: str) -> Report | None:
        """신고를 읽음."""
        row = (
            current_connection()
            .execute(f"SELECT {_COLUMNS} FROM report WHERE report_id = %s::uuid", (report_id,))
            .fetchone()
        )
        return _to_report(row) if row else None

    @translate_db_errors
    def save(self, report: Report) -> None:
        """신고의 별명 · 금액 · 상태 · 수정 횟수 · 정정 시각을 갱신함."""
        current_connection().execute(
            "UPDATE report SET nickname = %s, amount = %s, original_amount = %s, status = %s, "
            "corrected_at = %s, edit_count = %s WHERE report_id = %s::uuid",
            (
                report.nickname,
                report.amount,
                report.original_amount,
                report.status.value,
                report.corrected_at,
                report.edit_count,
                report.report_id,
            ),
        )

    @translate_db_errors
    def list_by_funding(self, funding_id: str) -> list[Report]:
        """펀딩의 모든 신고를 신고 시각 순으로 읽음."""
        rows = (
            current_connection()
            .execute(
                f"SELECT {_COLUMNS} FROM report WHERE funding_id = %s::uuid ORDER BY reported_at, report_id",
                (funding_id,),
            )
            .fetchall()
        )
        return [_to_report(row) for row in rows]

    @translate_db_errors
    def aggregate(self, funding_id: str) -> ReportTotals:
        """ACTIVE 신고를 종류별로 합산함."""
        rows = (
            current_connection()
            .execute(
                "SELECT kind, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS n FROM report "
                "WHERE funding_id = %s::uuid AND status = 'ACTIVE' GROUP BY kind",
                (funding_id,),
            )
            .fetchall()
        )
        by_kind = {row["kind"]: (int(row["total"]), int(row["n"])) for row in rows}
        return ReportTotals(
            friend_total=by_kind.get("FRIEND", (0, 0))[0],
            owner_share=by_kind.get("OWNER_SHARE", (0, 0))[0],
            manual_total=by_kind.get("MANUAL", (0, 0))[0],
            friend_count=by_kind.get("FRIEND", (0, 0))[1],
        )

    @translate_db_errors
    def list_cheerer_nicknames(self, funding_id: str) -> list[str]:
        """ACTIVE 친구 신고의 별명을 신고 시각 순으로 읽음."""
        rows = (
            current_connection()
            .execute(
                "SELECT nickname FROM report WHERE funding_id = %s::uuid AND kind = 'FRIEND' AND status = 'ACTIVE' "
                "ORDER BY reported_at, report_id",
                (funding_id,),
            )
            .fetchall()
        )
        return [row["nickname"] for row in rows]

    @translate_db_errors
    def count_unconfirmed(self, funding_id: str) -> int:
        """확인 안 됨 신고 수를 셈."""
        row = (
            current_connection()
            .execute(
                "SELECT count(*) AS n FROM report WHERE funding_id = %s::uuid AND status = 'UNCONFIRMED'",
                (funding_id,),
            )
            .fetchone()
        )
        assert row is not None
        return int(row["n"])

    @translate_db_errors
    def anonymize_by_funding_ids(self, funding_ids: list[str]) -> None:
        """정정 이력을 지우고 신고의 별명을 비움. 시각은 funding_rules.month_floor와 같은 한국 시간 그 달 1일로 낮춤."""
        if not funding_ids:
            return
        connection = current_connection()
        connection.execute(
            "DELETE FROM report_correction WHERE report_id IN "
            "(SELECT report_id FROM report WHERE funding_id = ANY(%s::uuid[]))",
            (funding_ids,),
        )
        connection.execute(
            "UPDATE report SET nickname = NULL, "
            f"reported_at = {_month_floor('reported_at')}, corrected_at = {_month_floor('corrected_at')} "
            "WHERE funding_id = ANY(%s::uuid[])",
            (funding_ids,),
        )

    @translate_db_errors
    def add_correction(self, record: CorrectionRecord) -> None:
        """정정 이력을 추가함."""
        current_connection().execute(
            "INSERT INTO report_correction (report_id, kind, previous_amount, new_amount, recorded_at) "
            "VALUES (%s::uuid, %s, %s, %s, %s)",
            (record.report_id, record.kind.value, record.previous_amount, record.new_amount, record.recorded_at),
        )
