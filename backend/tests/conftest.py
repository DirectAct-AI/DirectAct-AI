import pytest


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    """Each test starts with clean rate-limit counters (limits themselves are tested explicitly)."""
    from app.core.rate_limit import limiter
    from app.api.routes.auth import login_backoff
    limiter.clear()
    login_backoff.clear()
    yield
    limiter.clear()
    login_backoff.clear()
