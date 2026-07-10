from xms_dns.auth_cache import (
    AuthCacheEntry,
    clear_auth_cache,
    load_auth_cache,
    save_auth_cache,
    server_auth_cache_file,
    server_auth_cache_key,
)


def test_server_auth_cache_file_is_stable():
    path1 = server_auth_cache_file("https://xms.example.test", "admin#example.test")
    path2 = server_auth_cache_file("https://xms.example.test", "admin#example.test")
    assert path1 == path2
    assert path1.name == f"{server_auth_cache_key('https://xms.example.test', 'admin#example.test')}.cache"
    assert path1.parent.name == "server"


def test_auth_cache_roundtrip(tmp_path):
    cache_file = tmp_path / "auth.cache"
    entry = AuthCacheEntry.create(
        base_url="https://xms.example.test",
        login="admin#example.test",
        cookie_value="XMS.testcookie",
    )
    save_auth_cache(entry, cache_file)
    loaded = load_auth_cache(
        cache_file,
        base_url="https://xms.example.test",
        login="admin#example.test",
    )
    assert loaded is not None
    assert loaded.cookie_value == "XMS.testcookie"


def test_auth_cache_rejects_mismatched_base_url(tmp_path):
    cache_file = tmp_path / "auth.cache"
    save_auth_cache(
        AuthCacheEntry.create("https://a.test", "admin#a.test", "XMS.1"),
        cache_file,
    )
    assert load_auth_cache(cache_file, base_url="https://b.test", login="admin#a.test") is None


def test_clear_auth_cache(tmp_path):
    cache_file = tmp_path / "auth.cache"
    save_auth_cache(AuthCacheEntry.create("https://a.test", "admin#a.test", "XMS.1"), cache_file)
    clear_auth_cache(cache_file)
    assert not cache_file.exists()
