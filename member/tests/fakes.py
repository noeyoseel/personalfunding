"""서비스 테스트용 가짜 포트 모음. 포트를 상속하지 않고 메서드 모양만 맞추며 호출 기록을 남김."""
from dataclasses import replace
from datetime import UTC, datetime

from app.application.models import FundingUnavailableError, MemberError
from app.domain.member import ActiveFundingSummary, IssuedToken, KakaoUserProfile, Member, PendingDeletion

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)
MEMBER_ID = "3f2b8c1e-7d4a-4f6b-9a1c-2e5d8b7f0a11"


def make_member(member_id: str = MEMBER_ID, kakao_member_no: str = "1001", nickname: str = "민지") -> Member:
    """시험용 회원을 만듦."""
    return Member(member_id, kakao_member_no, nickname, NOW, NOW)


class FakeClock:
    def now(self):
        return NOW


class FakeKakaoAuth:
    def __init__(self, profile=None, error=None, unlink_result=True, unlink_error=None):
        self.profile = profile or KakaoUserProfile("1001", "민지")
        self.error, self.unlink_result, self.unlink_error = error, unlink_result, unlink_error
        self.calls = []

    def fetch_user_profile(self, auth_code, redirect_uri):
        self.calls.append(("fetch_user_profile", auth_code, redirect_uri))
        if self.error:
            raise self.error
        return self.profile

    def unlink(self, kakao_member_no):
        self.calls.append(("unlink", kakao_member_no))
        if self.unlink_error:
            raise self.unlink_error
        return self.unlink_result


class FakeMemberRepository:
    def __init__(self, members=None):
        self.members = {m.member_id: m for m in (members or [])}
        self.calls = []
        self.fail_delete = False

    def find_by_kakao_member_no(self, kakao_member_no):
        self.calls.append(("find_by_kakao_member_no", kakao_member_no))
        return next((m for m in self.members.values() if m.kakao_member_no == kakao_member_no), None)

    def find_by_id(self, member_id):
        self.calls.append(("find_by_id", member_id))
        return self.members.get(member_id)

    def add(self, member):
        self.calls.append(("add", member))
        self.members[member.member_id] = member
        return member

    def update_login(self, member_id, nickname, logged_in_at):
        self.calls.append(("update_login", member_id, nickname, logged_in_at))
        self.members[member_id] = replace(self.members[member_id], nickname=nickname, last_login_at=logged_in_at)

    def delete(self, member_id):
        self.calls.append(("delete", member_id))
        if self.fail_delete:
            raise RuntimeError("삭제 실패")
        self.members.pop(member_id, None)


class FakePendingDeletionRepository:
    def __init__(self, pendings=None):
        self.pendings = {p.member_id: p for p in (pendings or [])}
        self.calls = []

    def add(self, member_id, requested_at):
        self.calls.append(("add", member_id, requested_at))
        self.pendings[member_id] = PendingDeletion(member_id, requested_at, 0, None)

    def lock_oldest(self, limit):
        self.calls.append(("lock_oldest", limit))
        ordered = sorted(self.pendings.values(), key=lambda p: (p.requested_at, p.member_id))
        return ordered[:limit]

    def remove(self, member_id):
        self.calls.append(("remove", member_id))
        self.pendings.pop(member_id, None)

    def record_failure(self, member_id, failed_at):
        self.calls.append(("record_failure", member_id, failed_at))
        pending = self.pendings[member_id]
        updated = replace(pending, attempt_count=pending.attempt_count + 1, last_failed_at=failed_at)
        self.pendings[member_id] = updated
        return updated.attempt_count

    def count(self):
        self.calls.append(("count",))
        return len(self.pendings)


class FakeTokenIssuer:
    def __init__(self):
        self.calls = []

    def issue(self, member_id):
        self.calls.append(member_id)
        return IssuedToken(f"token-for-{member_id}", "Bearer", 604800)


class FakeFundingClient:
    def __init__(self, summary=None, active_error=None, delete_error=None, fail_for=()):
        self.summary = summary or ActiveFundingSummary(None, None, "GIFT_CREATE")
        self.active_error, self.delete_error, self.fail_for = active_error, delete_error, set(fail_for)
        self.calls = []

    def find_active_funding(self, member_id):
        self.calls.append(("find_active_funding", member_id))
        if self.active_error:
            raise self.active_error
        return self.summary

    def delete_member_fundings(self, member_id):
        self.calls.append(("delete_member_fundings", member_id))
        if self.delete_error or member_id in self.fail_for:
            raise FundingUnavailableError("시간 초과")
        return 1


class FakeUnitOfWork:
    def __init__(self):
        self.calls = []

    def begin(self):
        self.calls.append("begin")

    def commit(self):
        self.calls.append("commit")

    def rollback(self):
        self.calls.append("rollback")


def kakao_error(code: str, status: int) -> MemberError:
    """카카오 어댑터가 올리는 오류를 흉내 냄."""
    return MemberError(code, "메시지", status)
