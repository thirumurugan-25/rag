from ratelimit import RateLimiter


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_blocks_after_the_limit_and_recovers_after_the_window():
    clock = FakeClock()
    limiter = RateLimiter(2, window=60, clock=clock)
    assert limiter.allow("a") is True
    assert limiter.allow("a") is True
    assert limiter.allow("a") is False
    clock.now = 61
    assert limiter.allow("a") is True


def test_each_key_has_its_own_allowance():
    clock = FakeClock()
    limiter = RateLimiter(1, window=60, clock=clock)
    assert limiter.allow("a") is True
    assert limiter.allow("a") is False
    assert limiter.allow("b") is True


def test_idle_keys_are_forgotten_so_memory_does_not_grow():
    import ratelimit

    clock = FakeClock()
    limiter = RateLimiter(1, window=60, clock=clock)
    for number in range(ratelimit.MAX_KEYS_BEFORE_CLEANUP + 10):
        limiter.allow(f"visitor-{number}")
    clock.now = 120
    limiter.allow("someone-new")
    assert len(limiter._events) < 100