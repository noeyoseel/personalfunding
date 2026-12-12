from local_gateway.ratelimit import FixedWindowLimiter
from local_gateway.routes import RATE_RULES, WINDOW_SECONDS

RL01 = next(r for r in RATE_RULES if r.rule_id == "rl01")
RL03 = next(r for r in RATE_RULES if r.rule_id == "rl03")


class Clock:
    def __init__(self, now: float = 1_000_000.0):
        self.now = now

    def __call__(self) -> float:
        return self.now


def test_blocks_after_limit_and_resets_next_window():
    clock = Clock(WINDOW_SECONDS * 100)
    limiter = FixedWindowLimiter(clock, secret=b"k")
    assert all(limiter.allow(RL01, "1.1.1.1", "/p") for _ in range(RL01.limit))
    assert limiter.allow(RL01, "1.1.1.1", "/p") is False
    clock.now += WINDOW_SECONDS
    assert limiter.allow(RL01, "1.1.1.1", "/p") is True


def test_per_path_rule_counts_each_path_separately():
    limiter = FixedWindowLimiter(Clock(), secret=b"k")
    for _ in range(RL01.limit):
        limiter.allow(RL01, "1.1.1.1", "/a")
    assert limiter.allow(RL01, "1.1.1.1", "/a") is False
    assert limiter.allow(RL01, "1.1.1.1", "/b") is True


def test_ip_only_rule_ignores_path_and_separates_ips():
    limiter = FixedWindowLimiter(Clock(), secret=b"k")
    for i in range(RL03.limit):
        assert limiter.allow(RL03, "1.1.1.1", f"/x{i}")
    assert limiter.allow(RL03, "1.1.1.1", "/other") is False
    assert limiter.allow(RL03, "2.2.2.2", "/other") is True


def test_counter_keys_do_not_contain_raw_subject():
    limiter = FixedWindowLimiter(Clock(), secret=b"k")
    limiter.allow(RL01, "9.9.9.9", "/api/v1/invitations/secretTok/receiver")
    assert not any("secretTok" in str(key) or "9.9.9.9" in str(key) for key in limiter._counts)


def test_retry_after_is_within_window():
    limiter = FixedWindowLimiter(Clock(WINDOW_SECONDS * 5 + 120), secret=b"k")
    assert limiter.retry_after_seconds() == WINDOW_SECONDS - 120
