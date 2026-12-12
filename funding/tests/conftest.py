"""공통 시험 환경."""

import pytest

from tests.fakes import World


@pytest.fixture()
def world() -> World:
    """가짜 포트로 조립한 시험 환경 한 벌."""
    return World()
