import pytest

from xms_dns.auth_cache import AuthCacheEntry, load_auth_cache, save_auth_cache


def test_auth_cache_loads_by_base_url_only(tmp_path):
    cache_file = tmp_path / "auth.cache"
    save_auth_cache(
        AuthCacheEntry.create("https://xms.example.test", "admin#example.test", "XMS.1"),
        cache_file,
    )
    loaded = load_auth_cache(cache_file, base_url="https://xms.example.test", login=None)
    assert loaded is not None
    assert loaded.login == "admin#example.test"


def test_auth_cache_skips_login_on_second_client(tmp_path, monkeypatch):
    from xms_dns.client import XmsClient
    from tests.mock_xms import make_mock_client

    cache_dir = tmp_path / "cache"
    monkeypatch.setenv("XMS_CACHE_DIR", str(cache_dir))
    monkeypatch.delenv("XMS_LOGIN", raising=False)

    http_client, panel = make_mock_client()
    client1 = XmsClient(
        base_url="https://xms.test",
        login="admin#example.test",
        password="test-password",
        http_client=http_client,
        use_auth_cache=True,
    )
    client1.authenticate()
    login_posts = [
        entry for entry in panel.request_log if entry[0] == "POST" and entry[2].get("Login")
    ]
    assert len(login_posts) == 1

    http_client2, panel2 = make_mock_client()
    client2 = XmsClient(
        base_url="https://xms.test",
        http_client=http_client2,
        use_auth_cache=True,
    )
    client2.list_domains()
    login_posts = [
        entry for entry in panel2.request_log if entry[0] == "POST" and entry[2].get("Login")
    ]
    assert login_posts == []
    assert len(panel2.request_log) == 1
    assert panel2.request_log[0][0] == "GET"
    assert panel2.request_log[0][2].get("Operacion") == "Dominios"
