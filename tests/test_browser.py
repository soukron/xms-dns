from xms_dns._browser import BROWSER_USER_AGENT, browser_headers, form_post_headers
from xms_dns.client import XmsClient
from tests.mock_xms import make_mock_client


def test_browser_headers_match_real_browser():
    headers = browser_headers("https://xms.digitalvalue.es")
    assert headers["User-Agent"] == BROWSER_USER_AGENT
    assert "Chrome/" in headers["User-Agent"]
    assert "Safari/" in headers["User-Agent"]
    assert "text/html" in headers["Accept"]


def test_form_post_headers_include_origin_and_referer():
    headers = form_post_headers("https://xms.digitalvalue.es")
    assert headers["Origin"] == "https://xms.digitalvalue.es"
    assert headers["Referer"] == "https://xms.digitalvalue.es/cgi-bin/xms3.cgi"


def test_client_sends_browser_user_agent_on_login():
    http_client, panel = make_mock_client()
    client = XmsClient(
        base_url="https://xms.test",
        login="admin#example.test",
        password="test-password",
        http_client=http_client,
        use_auth_cache=False,
    )
    client.authenticate()

    user_agent = panel.last_request_headers.get("user-agent", "")
    assert user_agent == BROWSER_USER_AGENT
    assert "xms-dns" not in user_agent.lower()
