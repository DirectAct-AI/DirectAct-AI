import pytest


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    """Each test starts with clean rate-limit counters (limits themselves are tested explicitly)."""
    from app.core.rate_limit import limiter
    limiter.clear()
    yield
    limiter.clear()
