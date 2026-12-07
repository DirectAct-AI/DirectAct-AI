import os
import tempfile

# Tests must never touch the real app database (backend/directact.db) or the real logs: every run gets its own
# temporary folder, set before any test module imports the app. (Before this, the first collected module decided,
# and test users and contact messages ended up in the real database.)
_TEST_DIR = tempfile.mkdtemp(prefix="directact-tests-")
os.environ["DATABASE_URL"] = os.environ.get("DIRECTACT_TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{_TEST_DIR}/test.db"
os.environ.setdefault("AUDIT_LOG_PATH", f"{_TEST_DIR}/audit.log")
os.environ.setdefault("SCREENSHOT_PATH", f"{_TEST_DIR}/screenshots")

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
