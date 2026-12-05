"""Chrome profile discovery (metadata only) and per-user authorization store."""
import json

import pytest

from app.services.chrome_profiles import (
    ChromeProfileInfo, ProfileAuthorizationStore, discover_profiles, find_profile, profile_slug,
)


@pytest.fixture
def user_data(tmp_path):
    root = tmp_path / "User Data"
    (root / "Default").mkdir(parents=True)
    (root / "Profile 2").mkdir()
    (root / "Profile 10").mkdir()
    (root / "System Profile").mkdir()          # not a user profile
    (root / "Local State").write_text(json.dumps({"profile": {"info_cache": {
        "Default": {"name": "Personal", "user_name": "me@gmail.com"},
        "Profile 2": {"name": "Work", "user_name": ""},
        "Ghost": {"name": "Deleted"},           # listed but folder gone
    }}}), encoding="utf-8")
    (root / "Profile 2" / "Preferences").write_text(json.dumps({"account_info": [{"email": "work@corp.com"}]}), encoding="utf-8")
    (root / "Profile 10" / "Preferences").write_text(json.dumps({"profile": {"name": "Testing"}}), encoding="utf-8")
    return root


def test_discovers_all_profiles_with_names_and_emails(user_data):
    profiles = discover_profiles(user_data)
    assert [p.profile_id for p in profiles] == ["Default", "Profile 2", "Profile 10"]
    by_id = {p.profile_id: p for p in profiles}
    assert by_id["Default"].display_name == "Personal" and by_id["Default"].email == "me@gmail.com"
    assert by_id["Profile 2"].display_name == "Work" and by_id["Profile 2"].email == "work@corp.com"
    assert by_id["Profile 10"].display_name == "Testing" and by_id["Profile 10"].email == ""
    assert by_id["Profile 2"].profile_path.endswith("Profile 2")


def test_missing_user_data_dir_returns_empty(tmp_path):
    assert discover_profiles(tmp_path / "nope") == []


def test_find_profile_and_slug(user_data):
    assert find_profile("Profile 2", user_data).display_name == "Work"
    assert find_profile("Ghost", user_data) is None
    assert profile_slug("Profile 2") == "profile-2"
    with pytest.raises(ValueError):
        profile_slug("///")


def test_authorization_store_lifecycle(tmp_path):
    store = ProfileAuthorizationStore(tmp_path / "auth.json")
    work = ChromeProfileInfo("Profile 2", "Work", "w@x", "p")
    home = ChromeProfileInfo("Default", "Personal", "h@x", "d")
    assert store.active_profile("u1") is None
    with pytest.raises(PermissionError):
        store.set_active("u1", "Default")
    store.authorize("u1", work)
    store.authorize("u1", home, make_active=False)
    assert store.active_profile("u1") == "Profile 2"
    assert sorted(store.authorized_ids("u1")) == ["Default", "Profile 2"]
    assert not store.is_authorized("u2", "Profile 2")      # per DirectAct user
    store.set_active("u1", "Default")
    assert store.active_profile("u1") == "Default"
    assert store.revoke("u1", "Default")
    assert store.active_profile("u1") == "Profile 2"
    assert not store.revoke("u1", "Default")
    # persisted to disk
    assert ProfileAuthorizationStore(tmp_path / "auth.json").active_profile("u1") == "Profile 2"
