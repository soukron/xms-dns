from __future__ import annotations

# Captured from real XMS panel usage (Chrome on macOS).
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/149.0.0.0 Safari/537.36"
)


def browser_headers(base_url: str) -> dict[str, str]:
    return {
        "User-Agent": BROWSER_USER_AGENT,
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,image/apng,*/*;q=0.8"
        ),
        "Accept-Language": "en-US,en;q=0.7",
        "Accept-Encoding": "gzip, deflate",
        # httpx needs this for the old XMS Apache; browsers use keep-alive.
        "Connection": "close",
    }


def form_post_headers(base_url: str) -> dict[str, str]:
    return {
        "Origin": base_url,
        "Referer": f"{base_url}/cgi-bin/xms3.cgi",
        "Cache-Control": "max-age=0",
    }
