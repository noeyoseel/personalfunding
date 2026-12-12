"""펀딩 저장소 어댑터: psycopg 직접 SQL(ADR-019). 행 잠금과 유일 제약으로 동시성을 다룸."""

from datetime import datetime
from typing import Any

from app.application.ports import FundingRepositoryPort
from app.domain.model import (
    ACTIVE_STATUSES,
    Funding,
    FundingGrade,
    FundingRules,
    FundingStatus,
    Gift,
    OwnerFundingStats,
    ShortfallRule,
    SurplusRule,
)
from app.infrastructure.sql_unit_of_work import current_connection, translate_db_errors

_COLUMNS = (
    "funding_id, owner_member_id, occasion, owner_nickname, status, gift_name, gift_price, gift_shop_url, "
    "gift_photo_key, target_amount, expected_friend_count, usual_gift_amount, shortfall_rule, surplus_rule, "
    "birthday, deadline_at, invite_token, grade, total_reported, friend_report_count, created_at, updated_at, "
    "opened_at, closed_at, receipt_confirmed_at, paused_at, status_reason"
)
_ACTIVE = tuple(status.value for status in ACTIVE_STATUSES)


def _text(value: Any) -> str | None:
    """UUID 등 열 값을 문자열로 바꿈. None은 그대로 둠."""
    return None if value is None else str(value)


def _to_funding(row: dict[str, Any]) -> Funding:
    """DB 행을 펀딩 엔티티로 바꿈."""
    gift = (  # 정리됨(PURGED)은 이름 없이 가격만 남음(D-14 G3)
        Gift(row["gift_name"], row["gift_price"], row["gift_shop_url"], row["gift_photo_key"])
        if row["gift_name"] is not None or row["gift_price"] is not None
        else None
    )
    rules = (
        FundingRules(ShortfallRule(row["shortfall_rule"]), SurplusRule(row["surplus_rule"]))
        if row["shortfall_rule"] is not None
        else None
    )
    return Funding(
        funding_id=str(row["funding_id"]),
        owner_member_id=_text(row["owner_member_id"]),
        occasion=row["occasion"],
        owner_nickname=row["owner_nickname"],
        status=FundingStatus(row["status"]),
        gift=gift,
        target_amount=row["target_amount"],
        expected_friend_count=row["expected_friend_count"],
        usual_gift_amount=row["usual_gift_amount"],
        rules=rules,
        birthday=row["birthday"],
        deadline_at=row["deadline_at"],
        invite_token=row["invite_token"],
        grade=FundingGrade(row["grade"]) if row["grade"] else None,
        total_reported=row["total_reported"],
        friend_report_count=row["friend_report_count"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        opened_at=row["opened_at"],
        closed_at=row["closed_at"],
        receipt_confirmed_at=row["receipt_confirmed_at"],
        paused_at=row["paused_at"],
        status_reason=row["status_reason"],
    )


def _params(funding: Funding) -> dict[str, Any]:
    """펀딩 엔티티를 SQL 이름 인자로 펼침."""
    gift = funding.gift
    rules = funding.rules
    return {
        "funding_id": funding.funding_id,
        "owner_member_id": funding.owner_member_id,
        "occasion": funding.occasion,
        "owner_nickname": funding.owner_nickname,
        "status": funding.status.value,
        "gift_name": gift.name if gift else None,
        "gift_price": gift.price if gift else None,
        "gift_shop_url": gift.shop_url if gift else None,
        "gift_photo_key": gift.photo_key if gift else None,
        "target_amount": funding.target_amount,
        "expected_friend_count": funding.expected_friend_count,
        "usual_gift_amount": funding.usual_gift_amount,
        "shortfall_rule": rules.shortfall_rule.value if rules else None,
        "surplus_rule": rules.surplus_rule.value if rules else None,
        "birthday": funding.birthday,
        "deadline_at": funding.deadline_at,
        "invite_token": funding.invite_token,
        "grade": funding.grade.value if funding.grade else None,
        "total_reported": funding.total_reported,
        "friend_report_count": funding.friend_report_count,
        "created_at": funding.created_at,
        "updated_at": funding.updated_at,
        "opened_at": funding.opened_at,
        "closed_at": funding.closed_at,
        "receipt_confirmed_at": funding.receipt_confirmed_at,
        "paused_at": funding.paused_at,
        "status_reason": funding.status_reason,
    }


class SqlFundingRepository(FundingRepositoryPort):
    """FundingRepositoryPort 구현. 모든 메서드는 SqlUnitOfWork.transaction() 안에서 호출됨."""

    @translate_db_errors
    def insert(self, funding: Funding) -> None:
        """새 펀딩 행을 추가함."""
        names = [name.strip() for name in _COLUMNS.split(",")]
        placeholders = ", ".join(f"%({name})s" for name in names)
        current_connection().execute(f"INSERT INTO funding ({_COLUMNS}) VALUES ({placeholders})", _params(funding))

    def _one(self, where: str, params: tuple[Any, ...], lock: bool) -> Funding | None:
        """조건에 맞는 펀딩 1건을 읽음. lock이면 행을 잠금."""
        suffix = " FOR UPDATE" if lock else ""
        row = current_connection().execute(f"SELECT {_COLUMNS} FROM funding WHERE {where}{suffix}", params).fetchone()
        return _to_funding(row) if row else None

    def _many(self, sql: str, params: tuple[Any, ...] | dict[str, Any]) -> list[Funding]:
        """SELECT 결과를 펀딩 목록으로 바꿈."""
        return [_to_funding(row) for row in current_connection().execute(sql, params).fetchall()]

    @translate_db_errors
    def find(self, funding_id: str) -> Funding | None:
        """펀딩 ID로 읽음."""
        return self._one("funding_id = %s::uuid", (funding_id,), lock=False)

    @translate_db_errors
    def find_for_update(self, funding_id: str) -> Funding | None:
        """펀딩 ID로 읽고 행을 잠금."""
        return self._one("funding_id = %s::uuid", (funding_id,), lock=True)

    @translate_db_errors
    def find_by_invite_token(self, invite_token: str) -> Funding | None:
        """초대 토큰으로 읽음."""
        return self._one("invite_token = %s", (invite_token,), lock=False)

    @translate_db_errors
    def find_by_invite_token_for_update(self, invite_token: str) -> Funding | None:
        """초대 토큰으로 읽고 행을 잠금."""
        return self._one("invite_token = %s", (invite_token,), lock=True)

    @translate_db_errors
    def save(self, funding: Funding) -> None:
        """펀딩의 바뀔 수 있는 열을 모두 갱신함."""
        names = [name.strip() for name in _COLUMNS.split(",") if name.strip() != "funding_id"]
        assignments = ", ".join(f"{name} = %({name})s" for name in names)
        current_connection().execute(
            f"UPDATE funding SET {assignments} WHERE funding_id = %(funding_id)s", _params(funding)
        )

    @translate_db_errors
    def find_owner_stats(self, member_id: str) -> OwnerFundingStats:
        """진행 중 건수 · 마지막 개설 시각 · 작성 중 초안을 읽음."""
        connection = current_connection()
        active = connection.execute(
            "SELECT count(*) AS n FROM funding WHERE owner_member_id = %s::uuid AND status = ANY(%s)",
            (member_id, list(_ACTIVE)),
        ).fetchone()
        last = connection.execute(
            "SELECT max(opened_at) AS last_opened FROM funding WHERE owner_member_id = %s::uuid",
            (member_id,),
        ).fetchone()
        draft = self._one("owner_member_id = %s::uuid AND status = 'DRAFT'", (member_id,), lock=False)
        assert active is not None and last is not None
        return OwnerFundingStats(active["n"], last["last_opened"], draft)

    @translate_db_errors
    def find_latest_by_member(self, member_id: str) -> Funding | None:
        """회원의 가장 최근 펀딩(정리됨 제외)을 읽음."""
        rows = self._many(
            f"SELECT {_COLUMNS} FROM funding WHERE owner_member_id = %s::uuid AND status <> 'PURGED' "
            "ORDER BY created_at DESC LIMIT 1",
            (member_id,),
        )
        return rows[0] if rows else None

    @translate_db_errors
    def find_history_by_member(self, member_id: str) -> list[Funding]:
        """회원의 작성 중 · 정리됨이 아닌 펀딩을 최근 만든 순으로 읽음(색인 idx_funding_member_created 사용)."""
        return self._many(
            f"SELECT {_COLUMNS} FROM funding WHERE owner_member_id = %s::uuid "
            "AND status NOT IN ('DRAFT', 'PURGED') ORDER BY created_at DESC",
            (member_id,),
        )

    @translate_db_errors
    def find_all_by_member_for_update(self, member_id: str) -> list[Funding]:
        """회원의 모든 펀딩을 잠그고 읽음."""
        return self._many(
            f"SELECT {_COLUMNS} FROM funding WHERE owner_member_id = %s::uuid ORDER BY created_at FOR UPDATE",
            (member_id,),
        )

    @translate_db_errors
    def delete_by_ids(self, funding_ids: list[str]) -> None:
        """펀딩 행을 삭제함(신고 · 이력 · 받을 곳은 연쇄 삭제)."""
        current_connection().execute("DELETE FROM funding WHERE funding_id = ANY(%s::uuid[])", (funding_ids,))

    @translate_db_errors
    def find_open_expired_for_update(self, now: datetime, limit: int) -> list[Funding]:
        """마감이 지난 진행 중 펀딩을 SKIP LOCKED로 잠그고 읽음."""
        return self._many(
            f"SELECT {_COLUMNS} FROM funding WHERE status = 'OPEN' AND deadline_at <= %s "
            "ORDER BY deadline_at LIMIT %s FOR UPDATE SKIP LOCKED",
            (now, limit),
        )

    @translate_db_errors
    def find_purgeable_for_update(self, cutoff: datetime, limit: int) -> list[Funding]:
        """보관 기간이 지난 종료 · 멈춘 펀딩을 SKIP LOCKED로 잠그고 읽음.

        조건은 funding_rules.retention_started_at과 같음: 종료는 closed_at, 멈춤은 GREATEST(deadline_at, paused_at)
        (색인 idx_funding_closed_at · idx_funding_paused_purge).
        """
        return self._many(
            f"SELECT {_COLUMNS} FROM funding WHERE "
            "(status IN ('CLOSED_GOAL', 'CLOSED_DEADLINE') AND closed_at <= %(cutoff)s) "
            "OR (status = 'PAUSED' AND GREATEST(deadline_at, paused_at) <= %(cutoff)s) "
            "ORDER BY COALESCE(closed_at, GREATEST(deadline_at, paused_at)) LIMIT %(limit)s FOR UPDATE SKIP LOCKED",
            {"cutoff": cutoff, "limit": limit},
        )

    @translate_db_errors
    def find_stale_draft_ids(self, updated_before: datetime, limit: int) -> list[str]:
        """오래 고치지 않은 작성 중 펀딩 ID를 SKIP LOCKED로 잠그고 읽음(색인 idx_funding_draft_updated)."""
        rows = (
            current_connection()
            .execute(
                "SELECT funding_id FROM funding WHERE status = 'DRAFT' AND updated_at <= %s "
                "ORDER BY updated_at LIMIT %s FOR UPDATE SKIP LOCKED",
                (updated_before, limit),
            )
            .fetchall()
        )
        return [str(row["funding_id"]) for row in rows]

    @translate_db_errors
    def find_by_photo_keys(self, photo_keys: list[str]) -> list[Funding]:
        """사진 키를 참조하는 펀딩을 읽음."""
        return self._many(f"SELECT {_COLUMNS} FROM funding WHERE gift_photo_key = ANY(%s)", (photo_keys,))

    @translate_db_errors
    def find_by_ids(self, funding_ids: list[str]) -> list[Funding]:
        """펀딩 ID 목록으로 읽음."""
        return self._many(f"SELECT {_COLUMNS} FROM funding WHERE funding_id = ANY(%s::uuid[])", (funding_ids,))
