from __future__ import annotations

import json
from datetime import datetime, timezone
from html import escape
from urllib.parse import urlparse

from xms_dns.server.checkip import _display_all_value, checkip_info_for_json

# "Your Connection" table (matches ifconfig.me browser view)
DISPLAY_FIELDS = (
    ("IP Address", "ip_addr"),
    ("User Agent", "user_agent"),
    ("Language", "language"),
    ("Referer", "referer"),
    ("Method", "method"),
    ("Encoding", "encoding"),
    ("MIME Type", "mime"),
    ("Charset", "charset"),
    ("X-Forwarded-For", "forwarded"),
)

ALL_INFO_KEYS = (
    "ip_addr",
    "remote_host",
    "user_agent",
    "port",
    "language",
    "referer",
    "connection",
    "keep_alive",
    "method",
    "encoding",
    "mime",
    "charset",
    "via",
    "forwarded",
)

CLI_COMMANDS = (
    ("{base}", "ip_addr"),
    ("{base}/ip", "ip_addr"),
    ("{base}/ua", "user_agent"),
    ("{base}/lang", "language"),
    ("{base}/encoding", "encoding"),
    ("{base}/mime", "mime"),
    ("{base}/charset", "charset"),
    ("{base}/forwarded", "forwarded"),
    ("{base}/all", "__all__"),
    ("{base}/all.json", "__all_json__"),
)

IFCONFIG_CSS = """
* {
  margin: 0;
  padding: 0;
  font-style: normal;
  font-weight: normal;
  font-family: Arial, sans-serif;
  font-size: 13px;
  color: #333;
}
#container {
  background: white;
  width: 750px;
  margin: 10px auto 10px;
  border: solid 1px #888;
}
#header {
  height: 50px;
  padding: 15px 0 10px 10px;
}
#header table {
  width: 100%;
}
h1 a {
  font-size: 20px;
  margin: 10px;
  letter-spacing: 1px;
  text-decoration: none;
  color: #555;
}
#info_area {
  float: left;
  margin-left: 11px;
}
#info_table {
  border-collapse: collapse;
  margin: 0 auto;
  line-height: 20px;
  width: 728px;
  table-layout: fixed;
}
#info_table tr {
  height: 30px;
}
#info_table td {
  border: solid 1px #888;
  padding: 0 10px;
}
.info_table_label {
  width: 100px;
}
#cli_wrap {
  margin: 0 10px;
  clear: both;
  padding-top: 20px;
}
h2 {
  height: 30px;
  line-height: 30px;
  font-size: 18px;
  margin: 0 5px;
  padding-left: 5px;
}
#cli_table {
  border: solid 1px #888;
  border-collapse: collapse;
  width: 728px;
  margin: 0 auto;
  line-height: 20px;
  table-layout: fixed;
  padding-top: 20px;
}
#cli_table tr {
  height: 30px;
}
#cli_table td {
  border-bottom: solid 1px #888;
  padding-top: 3px;
  padding-bottom: 3px;
  overflow: hidden;
  vertical-align: top;
}
.cli_command {
  width: 190px;
  padding-left: 10px;
}
.cli_arrow {
  width: 40px;
  text-align: center;
}
#footer {
  background: #777;
  height: 20px;
  line-height: 20px;
  color: #ddd;
  text-align: center;
  margin-top: 15px;
  border-top: none;
  font-size: 13px;
}
#ip_address {
  font-size: 1.9em;
}
#ip_address_cell {
  padding: 5px;
  height: 50px;
}
"""


def _page_label(base_url: str) -> str:
    return urlparse(base_url).netloc or base_url


def _curl_base(base_url: str) -> str:
    """Hostname (and path prefix) for CLI examples, without scheme."""
    parsed = urlparse(base_url.rstrip("/"))
    host = parsed.netloc or base_url.rstrip("/")
    path = parsed.path.rstrip("/")
    if path:
        return f"{host}{path}"
    return host


def _format_all_html(info: dict[str, str]) -> str:
    lines = [
        f"{key}: {_display_all_value(key, info.get(key, ''))}" for key in ALL_INFO_KEYS
    ]
    return "<br>\n".join(escape(line) for line in lines) + "<br>"


def _cli_result(info: dict[str, str], field: str) -> str:
    if field == "__all__":
        return _format_all_html(info)
    if field == "__all_json__":
        return escape(json.dumps(checkip_info_for_json(info), separators=(",", ":")))
    return escape(info.get(field, ""))


def _connection_rows(info: dict[str, str]) -> str:
    rows: list[str] = []
    for label, key in DISPLAY_FIELDS:
        if key == "ip_addr":
            ip = escape(info.get("ip_addr") or "unavailable")
            rows.append(
                "                <tr>\n"
                f'                    <td class="info_table_label">{escape(label)}</td>\n'
                f'                    <td id="ip_address_cell"><strong id="ip_address">{ip}</strong></td>\n'
                "                </tr>"
            )
            continue
        rows.append(
            "                <tr>\n"
            f'                    <td class="info_table_label">{escape(label)}</td>\n'
            f"                    <td>{escape(info.get(key, ''))}</td>\n"
            "                </tr>"
        )
    return "\n".join(rows)


def _cli_rows(info: dict[str, str], base: str) -> str:
    rows: list[str] = []
    for path, field in CLI_COMMANDS:
        command = f"$ curl {path.format(base=base)}"
        result = _cli_result(info, field)
        rows.append(
            "                <tr>\n"
            f'                    <td class="cli_command">{escape(command)}</td>\n'
            '                    <td class="cli_arrow">&rArr;</td>\n'
            f"                    <td>{result}</td>\n"
            "                </tr>"
        )
    return "\n".join(rows)


def render_checkip_html(info: dict[str, str], base_url: str) -> str:
    base = base_url.rstrip("/")
    curl_base = _curl_base(base_url)
    label = escape(_page_label(base_url))
    title = f"What Is My IP Address? - {label}"
    year = datetime.now(timezone.utc).year
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta http-equiv="Content-Type" content="text/html; charset=UTF-8">
    <meta http-equiv="content-style-type" content="text/css">
    <meta http-equiv="content-script-type" content="text/javascript">
    <meta http-equiv="content-language" content="en">
    <meta http-equiv="pragma" content="no-cache">
    <meta http-equiv="cache-control" content="no-cache">
    <meta name="description" content="Get my IP Address">
    <meta name="keywords" content="ip address checkip dyndns">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="canonical" href="{escape(base)}/">
    <title>{title}</title>
    <style>{IFCONFIG_CSS}</style>
</head>
<body>
    <div id="container" class="clearfix">
        <div id="header">
            <table>
                <tr>
                    <td>
                        <h1><a href="{escape(base)}/">{title}</a></h1>
                    </td>
                    <td></td>
                </tr>
            </table>
        </div>
        <div id="info_area">
            <h2>Your Connection</h2>
            <table id="info_table" summary="info">
{_connection_rows(info)}
            </table>
        </div>
        <div id="cli_wrap">
            <h2>Command Line Interface</h2>
            <table id="cli_table" summary="cli">
{_cli_rows(info, curl_base)}
            </table>
        </div>
        <div id="footer">&copy; {year} {label}</div>
    </div>
</body>
</html>
"""
