from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from xms_dns._browser import browser_headers

FIXTURES = Path(__file__).parent / "fixtures"


@dataclass
class MockRecord:
    host: str
    type: str
    value: str
    reg_id: str


class FakeXmsPanel:
    """Stateful mock of the XMS CGI for offline client tests."""

    def __init__(
        self,
        domain: str = "example.tld",
        *,
        zone_fixture: str = "zone-example.html",
        dashboard_fixture: str = "dashboard.html",
        login_fixture: str = "login.html",
    ) -> None:
        self.domain = domain
        self.zone_template = (FIXTURES / zone_fixture).read_text()
        self.dashboard_html = (FIXTURES / dashboard_fixture).read_text()
        self.login_html = (FIXTURES / login_fixture).read_text()
        self.dynamic_records: dict[str, MockRecord] = {}
        self._next_reg_id = 900_000
        self.authenticated = False
        self.request_log: list[tuple[str, str, dict[str, str]]] = []
        self.last_request_headers: dict[str, str] = {}

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, request: httpx.Request) -> httpx.Response:
        parsed = urlparse(str(request.url))
        params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        body = self._parse_body(request)

        self.last_request_headers = {
            key.decode().lower(): value.decode()
            for key, value in request.headers.raw
        }
        self.request_log.append((request.method, parsed.path, {**params, **body}))

        if request.method == "POST" and body.get("Login"):
            return self._login(body)
        if not self._is_authenticated(request):
            return httpx.Response(200, text=self.login_html)

        operation = body.get("Operacion") or params.get("Operacion", "")

        if request.method == "GET" and not operation:
            return httpx.Response(200, text=self.dashboard_html)
        if operation == "Dominios":
            return httpx.Response(200, text=self.dashboard_html)
        if operation == "Modificar zona":
            return httpx.Response(200, text=self._zone_html())
        if operation == "Insertar registro zona":
            return self._insert(body)
        if operation == "Borrar registro zona":
            return self._delete(params)
        return httpx.Response(404, text="unknown operation")

    def _parse_body(self, request: httpx.Request) -> dict[str, str]:
        if not request.content:
            return {}
        raw = request.content.decode()
        if request.headers.get("content-type", "").startswith("application/x-www-form-urlencoded"):
            return {k: unquote(v[0]) for k, v in parse_qs(raw).items()}
        return {}

    def _is_authenticated(self, request: httpx.Request) -> bool:
        if self.authenticated:
            return True
        cookie = request.headers.get("cookie", "")
        return "XMS=" in cookie

    def _login(self, body: dict[str, str]) -> httpx.Response:
        if body.get("Passwd") != "test-password":
            return httpx.Response(200, text=self.login_html)
        self.authenticated = True
        return httpx.Response(
            200,
            text=self.dashboard_html,
            headers={
                "Set-Cookie": "XMS=XMS.mock123; domain=xms.test; path=http://xms.test/XMS;",
            },
        )

    def _insert(self, body: dict[str, str]) -> httpx.Response:
        reg_id = str(self._next_reg_id)
        self._next_reg_id += 1
        record = MockRecord(
            host=body["nomdns"],
            type=body["tipo"].upper(),
            value=body["destino"],
            reg_id=reg_id,
        )
        self.dynamic_records[self._record_key(record.host, record.type)] = record
        return httpx.Response(200, text=self._zone_html())

    def _delete(self, params: dict[str, str]) -> httpx.Response:
        reg_id = params.get("REGDNS", "")
        for key, record in list(self.dynamic_records.items()):
            if record.reg_id == reg_id:
                del self.dynamic_records[key]
                break
        return httpx.Response(200, text=self._zone_html())

    def _record_key(self, host: str, rtype: str) -> str:
        return f"{host}:{rtype.upper()}"

    def _zone_html(self) -> str:
        html = self.zone_template
        if not self.dynamic_records:
            return html

        rows = []
        for index, record in enumerate(self.dynamic_records.values()):
            css = "fila0" if index % 2 == 0 else "fila1"
            rows.append(
                f'<tr class="{css}"><td>{record.host}</td><td>{record.type}</td>'
                f"<td style='display:block;word-break: break-word;'>{record.value}</td>"
                f'<td><a href="/cgi-bin/xms3.cgi?Operacion=Borrar+registro+zona&REGDNS={record.reg_id}'
                f"&OPD=DNS&INLINE=consultardominio&Dominio={self.domain}&\">eliminar</A></td></tr>"
            )

        marker = "<THEAD>\n<tr><td><B>nombre</B></td>"
        return html.replace(marker, "<THEAD>\n" + "".join(rows) + marker, 1)


def make_mock_client(panel: FakeXmsPanel | None = None) -> tuple[httpx.Client, FakeXmsPanel]:
    fake = panel or FakeXmsPanel()
    base_url = "https://xms.test"
    client = httpx.Client(
        base_url=base_url,
        transport=fake.transport(),
        follow_redirects=True,
        headers=browser_headers(base_url),
        http2=False,
    )
    return client, fake
