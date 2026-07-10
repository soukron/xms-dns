from xms_dns.client import XmsClient
from tests.mock_xms import make_mock_client


def test_validate_cached_session_true(tmp_path, monkeypatch):
    from xms_dns.auth_cache import AuthCacheEntry, save_auth_cache

    monkeypatch.setenv("XMS_CACHE_DIR", str(tmp_path / "cache"))
    save_auth_cache(
        AuthCacheEntry.create("https://xms.test", "admin#example.test", "valid-cookie"),
    )

    http_client, _panel = make_mock_client()
    with XmsClient(
        http_client=http_client,
        base_url="https://xms.test",
        login="admin#example.test",
    ) as client:
        assert client.validate_cached_session() is True


def test_validate_cached_session_false_without_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("XMS_CACHE_DIR", str(tmp_path / "cache"))

    http_client, _panel = make_mock_client()
    with XmsClient(
        http_client=http_client,
        base_url="https://xms.test",
        login="admin#example.test",
    ) as client:
        assert client.validate_cached_session() is False
