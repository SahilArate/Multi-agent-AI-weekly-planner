from app.core.rate_limit import SlidingWindowLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_allows_calls_up_to_the_limit():
    limiter = SlidingWindowLimiter(2, 60, clock=FakeClock())
    assert limiter.check("user") is None
    assert limiter.check("user") is None
    assert limiter.check("user") is not None


def test_blocked_call_reports_how_long_to_wait():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(1, 60, clock=clock)
    limiter.check("user")
    clock.now = 20
    assert limiter.check("user") == 40


def test_window_slides_forward():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(1, 60, clock=clock)
    limiter.check("user")
    clock.now = 61
    assert limiter.check("user") is None


def test_users_are_limited_separately():
    limiter = SlidingWindowLimiter(1, 60, clock=FakeClock())
    assert limiter.check("alice") is None
    assert limiter.check("bob") is None
    assert limiter.check("alice") is not None