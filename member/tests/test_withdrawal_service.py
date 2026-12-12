"""WithdrawalService(회원 탈퇴) 테스트. 행위 계약 member/회원탈퇴.spec.ts 분기를 따름."""
import pytest

from app.application.services import WithdrawalService

from .fakes import (
    MEMBER_ID,
    NOW,
    FakeClock,
    FakeFundingClient,
    FakeKakaoAuth,
    FakeMemberRepository,
    FakePendingDeletionRepository,
    FakeUnitOfWork,
    make_member,
)


def build(members=None, funding=None, kakao=None):
    repo, pending, uow = FakeMemberRepository(members), FakePendingDeletionRepository(), FakeUnitOfWork()
    funding, kakao = funding or FakeFundingClient(), kakao or FakeKakaoAuth()
    return WithdrawalService(repo, pending, funding, kakao, uow, FakeClock()), repo, pending, funding, kakao, uow


def test_already_withdrawn_member_is_noop():
    """회원 없음(이미 탈퇴): 아무것도 하지 않음(멱등)."""
    service, repo, pending, funding, kakao, uow = build()
    service.withdraw(MEMBER_ID)
    assert repo.calls == [("find_by_id", MEMBER_ID)]
    assert pending.calls == [] and funding.calls == [] and kakao.calls == [] and uow.calls == []


def test_success_deletes_member_then_removes_pending_record():
    """삭제 성공: 회원 삭제 + 대기 기록 추가를 한 트랜잭션으로 확정하고 대기 기록을 제거함."""
    service, repo, pending, funding, _, uow = build([make_member()])
    service.withdraw(MEMBER_ID)
    assert MEMBER_ID not in repo.members
    assert uow.calls == ["begin", "commit"]
    assert [c[0] for c in pending.calls] == ["add", "remove"]
    assert funding.calls == [("delete_member_fundings", MEMBER_ID)]
    assert pending.pendings == {}


def test_funding_failure_keeps_pending_record_with_failure_count():
    """funding 실패: 대기 기록을 남기고 시도 횟수 +1. 예외 없이 끝남."""
    service, _, pending, _, _, _ = build([make_member()], funding=FakeFundingClient(delete_error=True))
    service.withdraw(MEMBER_ID)
    assert pending.pendings[MEMBER_ID].attempt_count == 1
    assert pending.pendings[MEMBER_ID].last_failed_at == NOW


def test_kakao_unlink_uses_number_captured_before_deletion():
    service, _, _, _, kakao, _ = build([make_member(kakao_member_no="777")])
    service.withdraw(MEMBER_ID)
    assert kakao.calls == [("unlink", "777")]


@pytest.mark.parametrize("kakao", [FakeKakaoAuth(unlink_result=False), FakeKakaoAuth(unlink_error=RuntimeError("x"))])
def test_kakao_unlink_failure_does_not_fail_withdrawal(kakao):
    """카카오 연결 끊기 실패: 탈퇴는 완료됨."""
    service, repo, *_ = build([make_member()], kakao=kakao)
    service.withdraw(MEMBER_ID)
    assert MEMBER_ID not in repo.members


def test_transaction_failure_rolls_back_and_skips_follow_up_calls():
    """트랜잭션 안 실패: 롤백하고 funding · 카카오를 부르지 않으며 예외를 올림."""
    service, repo, pending, funding, kakao, uow = build([make_member()])
    repo.fail_delete = True
    with pytest.raises(RuntimeError):
        service.withdraw(MEMBER_ID)
    assert uow.calls == ["begin", "rollback"]
    assert pending.calls == [] and funding.calls == [] and kakao.calls == []
