"""SQL 어댑터 통합 시험(로컬 PostgreSQL 필요). 기본 실행에서는 빠지며 `pytest -m integration`으로 실행함.

사전 조건: alembic upgrade head 적용, 환경변수 DB_DSN · DB_SCHEMA. 시험이 만든 행은 시험 끝에 회원 ID 기준으로 지움.
"""

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.application.correction_service import CorrectionService
from app.application.funding_job_service import FundingJobService
from app.application.funding_query_service import FundingQueryService
from app.application.funding_retention_service import FundingRetentionService
from app.application.funding_service import FundingService
from app.application.funding_services import FundingServices
from app.application.invitation_service import InvitationService
from app.application.models import ApiConfig, ReportCreateRequest
from app.application.participation_service import ParticipationService
from app.application.receiver_service import ReceiverService
from app.domain.model import FundingStatus
from app.infrastructure.hmac_edit_token_signer import HmacEditTokenSigner
from app.infrastructure.sql_activity_log_repository import SqlActivityLogRepository
from app.infrastructure.sql_funding_repository import SqlFundingRepository
from app.infrastructure.sql_receiver_repository import SqlReceiverRepository
from app.infrastructure.sql_report_repository import SqlReportRepository
from app.infrastructure.sql_unit_of_work import SqlUnitOfWork, create_pool
from app.presentation.api import create_app
from app.presentation.security import InternalTokenGuard
from tests.fakes import EDIT_SECRET, INTERNAL_TOKEN, NOW, FakeCipher, FakeClock, FakePolicy, FakeTokens, World

pytestmark = pytest.mark.integration


@pytest.fixture()
def env():
    """실제 DB에 붙은 서비스 묶음, 앱, 시험 회원 ID. 시험 뒤 회원의 행을 지움."""
    dsn, schema = os.environ.get("DB_DSN"), os.environ.get("DB_SCHEMA")
    if not dsn or not schema:
        pytest.skip("DB_DSN · DB_SCHEMA 환경변수가 없음")
    pool = create_pool(dsn, schema, 1, 12, 5.0)
    uow, fundings, reports = SqlUnitOfWork(pool), SqlFundingRepository(), SqlReportRepository()
    receivers, activity = SqlReceiverRepository(), SqlActivityLogRepository()
    clock, policy, cipher, tokens = FakeClock(), FakePolicy(), FakeCipher(), FakeTokens()
    tokens.count = int(uuid.uuid4().int % 10**9)  # 시험 간 초대 토큰이 겹치지 않게 함
    links = World().links
    edit = HmacEditTokenSigner(EDIT_SECRET)
    services = FundingServices(
        funding=FundingService(uow, fundings, receivers, activity, policy, tokens, clock, links),
        query=FundingQueryService(uow, fundings, reports, receivers, policy, clock, links),
        invitation=InvitationService(uow, fundings, activity, policy, clock, links),
        participation=ParticipationService(uow, fundings, reports, receivers, activity, policy, edit, clock),
        correction=CorrectionService(uow, fundings, reports, receivers, activity, policy, clock),
        receiver=ReceiverService(uow, fundings, receivers, cipher, activity, policy, clock),
        job=FundingJobService(uow, fundings, receivers, activity, policy, clock),
        retention=FundingRetentionService(uow, fundings, reports, receivers, activity, policy, clock),
    )
    app = create_app(services, InternalTokenGuard(INTERNAL_TOKEN), ApiConfig())
    member = str(uuid.uuid4())
    yield services, TestClient(app, raise_server_exceptions=False), member, clock, uow, fundings
    with uow.transaction():
        for row in fundings.find_all_by_member_for_update(member):
            fundings.delete_by_ids([row.funding_id])
    pool.close()


def _open_funding(client, member, clock):
    """초안 → 선물 → 목표 → 기준 → 마감 → 받을 곳 → 열기를 HTTP로 진행함."""
    head = {"X-Member-Id": member}
    created = client.post("/api/v1/fundings", headers=head, json={"occasion": "BIRTHDAY", "ownerNickname": "하나"})
    assert created.status_code == 201, created.text
    fid = created.json()["fundingId"]
    steps = [
        ("patch", "gift", {"name": "에어팟", "price": 100000, "shopUrl": "https://shop.example.com/p/1"}),
        ("patch", "target", {"targetAmount": 100000, "expectedFriendCount": 5}),
        ("patch", "rules", {"shortfallRule": "OWNER_COVERS", "surplusRule": "SPEND_ON_GIFT"}),
        ("patch", "deadline", {"birthday": "2026-12-20", "deadlineAt": "2026-12-19T14:59:00Z"}),
        (
            "put",
            "receiver",
            {"type": "BANK_ACCOUNT", "bankCode": "088", "accountNumber": "110-123-45678", "holderName": "김하나"},
        ),
    ]
    for method, tail, body in steps:
        response = getattr(client, method)(f"/api/v1/fundings/{fid}/{tail}", headers=head, json=body)
        assert response.status_code == 200, (tail, response.text)
    opened = client.post(f"/api/v1/fundings/{fid}/open", headers=head, json={"ruleAcknowledged": True})
    assert opened.status_code == 200, opened.text
    return fid, opened.json()["inviteToken"], head


def test_full_flow_on_real_postgres(env):
    """초안부터 열기 · 신고 · 목표 도달 종료 · 정정 · 다 받았어요까지 실제 SQL로 왕복함."""
    services, client, member, clock, uow, fundings = env
    fid, token, head = _open_funding(client, member, clock)
    assert (
        client.post(
            "/api/v1/fundings", headers=head, json={"occasion": "BIRTHDAY", "ownerNickname": "하나"}
        ).status_code
        == 409
    )
    reveal = client.get(f"/api/v1/invitations/{token}/receiver")
    assert reveal.status_code == 200 and reveal.json()["accountNumber"] == "110-123-45678"
    rid = str(uuid.uuid4())
    first = client.post(
        f"/api/v1/invitations/{token}/reports", json={"reportId": rid, "nickname": "민수", "amount": 60000}
    )
    assert first.status_code == 201 and first.json()["closed"] is False
    again = client.post(
        f"/api/v1/invitations/{token}/reports", json={"reportId": rid, "nickname": "민수", "amount": 60000}
    )
    assert again.status_code == 200 and again.json()["editToken"] == first.json()["editToken"]
    edited = client.patch(
        f"/api/v1/invitations/{token}/reports/{rid}",
        headers={"X-Edit-Token": first.json()["editToken"]},
        json={"nickname": "민수", "amount": 50000},
    )
    assert edited.status_code == 200
    clock.advance(seconds=1)  # 신고 시각이 달라야 별명 순서가 고정됨
    goal = client.post(
        f"/api/v1/invitations/{token}/reports",
        json={"reportId": str(uuid.uuid4()), "nickname": "지수", "amount": 50000},
    )
    assert goal.status_code == 201 and goal.json()["closed"] is True
    assert client.get(f"/api/v1/invitations/{token}/receiver").status_code == 409
    view = client.get(f"/api/v1/fundings/{fid}", headers=head).json()
    assert view["status"] == "CLOSED_GOAL" and view["totalReported"] == 100000 and view["cheerCount"] == 2
    assert view["cheererNicknames"] == ["민수", "지수"] and view["receiver"]["maskedValue"] == "신한 ****5678"
    listing = client.get(f"/api/v1/fundings/{fid}/reports", headers=head).json()
    fix = client.post(
        f"/api/v1/fundings/{fid}/reports/{rid}/corrections", headers=head, json={"type": "AMOUNT_FIX", "amount": 30000}
    )
    assert fix.status_code == 200 and fix.json()["totalReported"] == 80000 and len(listing["items"]) == 2
    corrections_url = f"/api/v1/fundings/{fid}/reports/{rid}/corrections"
    unconfirmed = client.post(corrections_url, headers=head, json={"type": "UNCONFIRMED"})
    assert unconfirmed.status_code == 200 and unconfirmed.json()["totalReported"] == 50000
    restored = client.post(corrections_url, headers=head, json={"type": "RESTORE"})  # DB 종류 제약(0002)까지 확인
    assert restored.status_code == 200 and restored.json()["totalReported"] == 80000
    assert restored.json()["report"]["status"] == "ACTIVE"
    assert client.post(corrections_url, headers=head, json={"type": "RESTORE"}).json()["totalReported"] == 80000
    manual = client.post(
        f"/api/v1/fundings/{fid}/manual-deposits", headers=head, json={"nickname": "현금", "amount": 20000}
    )
    assert manual.status_code == 201 and manual.json()["totalReported"] == 100000
    receipt = client.post(f"/api/v1/fundings/{fid}/receipt-confirmation", headers=head)
    assert receipt.status_code == 200 and receipt.json()["receiverDeleted"] is True
    assert client.post(f"/api/v1/fundings/{fid}/receipt-confirmation", headers=head).status_code == 200
    summary = client.get(f"/internal/v1/fundings/{fid}/public-summary", headers={"X-Internal-Token": INTERNAL_TOKEN})
    assert summary.status_code == 200 and summary.json()["status"] == "CLOSED_GOAL"
    deleted = client.post(
        "/internal/v1/fundings/member-deletions",
        headers={"X-Internal-Token": INTERNAL_TOKEN},
        json={"memberId": member},
    )
    assert deleted.json()["deletedFundingIds"] == [fid]


def test_concurrent_reports_do_not_lose_or_double_count(env):
    """같은 펀딩에 20건을 동시에 보내도 합계 누락 · 중복이 없고 종료는 한 번만 일어남(행 잠금)."""
    services, client, member, clock, uow, fundings = env
    fid, token, head = _open_funding(client, member, clock)

    def send(index: int):
        request = ReportCreateRequest(report_id=str(uuid.uuid4()), nickname=f"친구{index}", amount=3000)
        return services.participation.create_report(token, request)

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(send, range(20)))
    assert all(created for _, created in results)
    with uow.transaction():
        saved = fundings.find(fid)
    assert saved.total_reported == 60000 and saved.friend_report_count == 20 and saved.status is FundingStatus.OPEN

    def send_big(index: int):
        try:
            return services.participation.create_report(
                token, ReportCreateRequest(report_id=str(uuid.uuid4()), nickname=f"큰{index}", amount=30000)
            )
        except Exception as error:  # 종료 뒤 도착한 신고는 FUNDING_CLOSED
            return error

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(send_big, range(6)))
    accepted = [o for o in outcomes if isinstance(o, tuple)]
    assert len(accepted) == 2 and sum(1 for _, _ in accepted) == 2  # 60000 + 30000 + 30000 = 목표 도달 뒤 나머지는 거절
    with uow.transaction():
        saved = fundings.find(fid)
    assert saved.status is FundingStatus.CLOSED_GOAL and saved.total_reported == 120000
    assert sum(1 for o in outcomes if getattr(o, "code", "") == "FUNDING_CLOSED") == 4


def test_unique_index_blocks_second_active_funding(env):
    """회원별 진행 중 1건 · 작성 중 1건 유일 제약이 DB에서 막음(두 번째 방어선)."""
    from dataclasses import replace

    from app.application.ports import RepositoryConflict

    services, client, member, clock, uow, fundings = env
    fid, token, head = _open_funding(client, member, clock)
    with uow.transaction():
        base = fundings.find(fid)
    with pytest.raises(RepositoryConflict):
        with uow.transaction():
            fundings.insert(replace(base, funding_id=str(uuid.uuid4()), invite_token="other-" + token))
    with uow.transaction():
        assert fundings.find(fid).status is FundingStatus.OPEN  # 롤백되어 원래 펀딩은 그대로


def test_batch_queries_run_on_postgres(env):
    """SKIP LOCKED · 배열 조건 SQL이 문법 오류 없이 돌아감(과거 기준 시각이라 대상 없음)."""
    services, client, member, clock, uow, fundings = env
    long_ago = NOW - timedelta(days=36500)
    receivers = SqlReceiverRepository()
    with uow.transaction():
        assert fundings.find_open_expired_for_update(long_ago, 10) == []
        assert fundings.find_purgeable_for_update(long_ago, 10) == []
        assert receivers.delete_due(long_ago, 10) == []
        assert fundings.find_by_photo_keys(["none"]) == [] and fundings.find_by_ids([str(uuid.uuid4())]) == []


def test_list_my_fundings_on_real_postgres(env):
    """D-09 내 펀딩 기록: 실제 SQL에서 작성 중은 빠지고 연 펀딩만, 남에게는 보이지 않음."""
    services, client, member, clock, uow, fundings = env
    head = {"X-Member-Id": member}
    assert client.get("/api/v1/fundings", headers=head).json() == {"items": []}
    fid, _token, _ = _open_funding(client, member, clock)
    items = client.get("/api/v1/fundings", headers=head).json()["items"]
    assert [(i["fundingId"], i["status"], i["giftName"]) for i in items] == [(fid, "OPEN", "에어팟")]
    assert client.get("/api/v1/fundings", headers={"X-Member-Id": str(uuid.uuid4())}).json() == {"items": []}


def test_d14_retention_gaps_on_real_postgres(env):
    """D-14: 작성 중 30일 통째 삭제(G1), 멈춘 펀딩은 마감 · 멈춘 시각 중 늦은 때부터(G2), 정리 뒤 남는 칸(G3)을 실제 SQL로 확인.

    다른 행(시험 자료)을 건드리지 않도록 이 시험의 행만 2001 ~ 2002년으로 옮기고 시계도 그때로 맞춤.
    정리된 행은 회원 ID가 비어 고정 장치가 못 지우므로 끝에서 펀딩 ID로 직접 지움.
    """
    from datetime import UTC, datetime

    from app.domain.model import CorrectionKind, CorrectionRecord
    from app.infrastructure.sql_unit_of_work import current_connection

    services, client, member, clock, uow, fundings = env
    kst = "Asia/Seoul"
    fid, token, head = _open_funding(client, member, clock)
    rid = str(uuid.uuid4())
    reported = client.post(
        f"/api/v1/invitations/{token}/reports", json={"reportId": rid, "nickname": "민수", "amount": 30000}
    )
    assert reported.status_code == 201
    paused = client.post(
        f"/internal/v1/fundings/{fid}/pause",
        headers={"X-Internal-Token": INTERNAL_TOKEN, "X-Operator-Id": "op-1"},
        json={"reasonCode": "FRAUD_REPORTED"},
    )
    assert paused.status_code == 200, paused.text
    drafter = str(uuid.uuid4())
    draft_head = {"X-Member-Id": drafter}
    created = client.post("/api/v1/fundings", headers=draft_head, json={"occasion": "BIRTHDAY", "ownerNickname": "둘"})
    draft_id = created.json()["fundingId"]
    receiver_body = {"type": "BANK_ACCOUNT", "bankCode": "088", "accountNumber": "110-123-45678", "holderName": "김둘"}
    assert (
        client.put(f"/api/v1/fundings/{draft_id}/receiver", headers=draft_head, json=receiver_body).status_code == 200
    )
    reports = SqlReportRepository()
    try:
        with uow.transaction():
            sql = current_connection()
            sql.execute(
                "UPDATE funding SET created_at = '2001-03-15 10:00+09', updated_at = '2001-03-16 10:00+09', "
                "opened_at = '2001-03-17 10:00+09', deadline_at = '2001-05-20 23:59+09', "
                "paused_at = '2001-06-10 12:00+09', birthday = '2001-05-21' WHERE funding_id = %s::uuid",
                (fid,),
            )
            sql.execute("UPDATE report SET reported_at = '2001-05-02 08:00+09' WHERE funding_id = %s::uuid", (fid,))
            reports.add_correction(CorrectionRecord(rid, CorrectionKind.FRIEND_EDIT, 30000, 30000, NOW))
            sql.execute(
                "UPDATE funding SET created_at = '2002-04-01 10:00+09', updated_at = '2002-04-01 10:00+09' "
                "WHERE funding_id = %s::uuid",
                (draft_id,),
            )
        # 멈춘 시각(2001-06-10) + 365일 직전: 마감(2001-05-20)은 지났어도 늦은 쪽인 멈춤 기준이라 아직 정리 안 됨
        clock.current = datetime(2002, 6, 9, 0, 0, tzinfo=UTC)
        first = services.retention.purge_expired()
        assert first.deleted_draft_count == 1  # 2002-04-01 수정 뒤 30일 넘음
        with uow.transaction():
            sql = current_connection()
            assert (
                sql.execute("SELECT count(*) AS n FROM funding WHERE funding_id = %s::uuid", (draft_id,)).fetchone()[
                    "n"
                ]
                == 0
            )
            assert (
                sql.execute("SELECT count(*) AS n FROM receiver WHERE funding_id = %s::uuid", (draft_id,)).fetchone()[
                    "n"
                ]
                == 0
            )
            assert fundings.find(fid).status is FundingStatus.PAUSED
        clock.current = datetime(2002, 6, 11, 0, 0, tzinfo=UTC)
        second = services.retention.purge_expired()
        assert second.purged_count == 1 and second.deleted_draft_count == 0
        with uow.transaction():
            sql = current_connection()
            row = sql.execute(
                "SELECT status, owner_member_id, owner_nickname, invite_token, birthday, gift_name, gift_photo_key, "
                "gift_shop_url, gift_price, target_amount, total_reported, friend_report_count, grade, "
                "to_char(created_at AT TIME ZONE %s, 'YYYY-MM-DD HH24:MI') AS created, "
                "to_char(updated_at AT TIME ZONE %s, 'YYYY-MM-DD HH24:MI') AS updated, "
                "to_char(opened_at AT TIME ZONE %s, 'YYYY-MM-DD HH24:MI') AS opened, "
                "to_char(deadline_at AT TIME ZONE %s, 'YYYY-MM-DD HH24:MI') AS deadline, "
                "to_char(paused_at AT TIME ZONE %s, 'YYYY-MM-DD HH24:MI') AS paused, closed_at "
                "FROM funding WHERE funding_id = %s::uuid",
                (kst, kst, kst, kst, kst, fid),
            ).fetchone()
            assert row["status"] == "PURGED" and row["owner_member_id"] is None and row["owner_nickname"] is None
            assert row["invite_token"] is None and row["birthday"] is None and row["gift_name"] is None
            assert row["gift_photo_key"] is None and row["gift_shop_url"] is None
            assert (row["gift_price"], row["target_amount"], row["total_reported"]) == (100000, 100000, 30000)
            assert row["friend_report_count"] == 1 and row["grade"] == "NORMAL" and row["closed_at"] is None
            assert {row[k] for k in ("created", "updated", "opened")} == {"2001-03-01 00:00"}
            assert (row["deadline"], row["paused"]) == ("2001-05-01 00:00", "2001-06-01 00:00")
            report = sql.execute(
                "SELECT nickname, amount, to_char(reported_at AT TIME ZONE %s, 'YYYY-MM-DD HH24:MI') AS at "
                "FROM report WHERE funding_id = %s::uuid",
                (kst, fid),
            ).fetchall()
            assert [(r["nickname"], r["amount"], r["at"]) for r in report] == [(None, 30000, "2001-05-01 00:00")]
            assert (
                sql.execute(
                    "SELECT count(*) AS n FROM report_correction WHERE report_id = %s::uuid", (rid,)
                ).fetchone()["n"]
                == 0
            )
            assert (
                sql.execute("SELECT count(*) AS n FROM receiver WHERE funding_id = %s::uuid", (fid,)).fetchone()["n"]
                == 0
            )
        assert services.retention.purge_expired().purged_count == 0  # 이미 정리된 행은 다시 고르지 않음(멱등)
    finally:
        with uow.transaction():
            fundings.delete_by_ids([fid, draft_id])
            for row in fundings.find_all_by_member_for_update(drafter):
                fundings.delete_by_ids([row.funding_id])
