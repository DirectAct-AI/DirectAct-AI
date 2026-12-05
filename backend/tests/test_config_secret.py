"""JWT signing secret is never the public default."""
import os
import stat

from app.core.config import Settings, _WEAK_JWT_SECRET


def test_generates_and_persists_private_secret(tmp_path):
    s1 = Settings(jwt_secret_key="", browser_data_dir=str(tmp_path))
    s1.ensure_jwt_secret()
    path = tmp_path / "jwt_secret.key"
    assert len(s1.jwt_secret_key) >= 32 and path.read_text() == s1.jwt_secret_key
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    s2 = Settings(jwt_secret_key="", browser_data_dir=str(tmp_path))
    s2.ensure_jwt_secret()
    assert s2.jwt_secret_key == s1.jwt_secret_key          # stable across restarts


def test_weak_or_short_secret_is_replaced(tmp_path):
    for weak in (_WEAK_JWT_SECRET, "short"):
        s = Settings(jwt_secret_key=weak, browser_data_dir=str(tmp_path))
        s.ensure_jwt_secret()
        assert s.jwt_secret_key != weak and len(s.jwt_secret_key) >= 32


def test_strong_configured_secret_is_kept(tmp_path):
    strong = "x" * 48
    s = Settings(jwt_secret_key=strong, browser_data_dir=str(tmp_path))
    s.ensure_jwt_secret()
    assert s.jwt_secret_key == strong
