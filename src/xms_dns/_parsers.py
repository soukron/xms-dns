import re
from urllib.parse import unquote

from bs4 import BeautifulSoup, Tag

from xms_dns.exceptions import AuthError
from xms_dns.records import DnsRecord, DomainInfo

DOMAIN_LINK_RE = re.compile(
    r"Operacion=_ConsultarDominio[^\"']*Dominio=([a-z0-9.-]+)",
    re.IGNORECASE,
)

REGDNS_RE = re.compile(r"REGDNS=(\d+)", re.IGNORECASE)

_DOMAIN_HEADER_ALIASES = {
    "DOMINIO": "domain",
    "MODALIDAD": "modality",
    "RENOVACION NIC": "nic_renewal",
    "ESTADO": "status",
}


def is_login_page(html: str) -> bool:
    if "Debe identificarse para poder utilizar este servicio" in html:
        return True
    if 'name="Passwd"' in html and 'name="Login"' in html:
        if "Insertar registro zona" not in html and "table dns" not in html.lower():
            return True
    return False


def ensure_authenticated(html: str) -> None:
    if is_login_page(html):
        raise AuthError("Session expired or not authenticated")


def _table_headers(table: Tag) -> list[str]:
    header_row = table.find("thead")
    if header_row is None:
        first_row = table.find("tr")
        if first_row is None:
            return []
        header_row = first_row
    return [
        cell.get_text(strip=True).upper()
        for cell in header_row.find_all(["th", "td"])
    ]


def _cell_text(cell: Tag) -> str:
    link = cell.find("a")
    if link is not None:
        return link.get_text(strip=True)
    return cell.get_text(strip=True)


def _parse_domain_table(table: Tag) -> list[DomainInfo]:
    headers = _table_headers(table)
    if "DOMINIO" not in headers:
        return []

    columns = {
        _DOMAIN_HEADER_ALIASES[header]: index
        for index, header in enumerate(headers)
        if header in _DOMAIN_HEADER_ALIASES
    }
    if "domain" not in columns:
        return []

    domains: list[DomainInfo] = []
    body = table.find("tbody") or table
    for row in body.find_all("tr", recursive=False):
        cells = row.find_all("td", recursive=False)
        if not cells:
            continue

        domain_index = columns["domain"]
        if domain_index >= len(cells):
            continue

        domain = _cell_text(cells[domain_index])
        if not domain:
            continue

        domains.append(
            DomainInfo(
                domain=domain,
                modality=_cell_text(cells[columns["modality"]])
                if "modality" in columns and columns["modality"] < len(cells)
                else "",
                nic_renewal=_cell_text(cells[columns["nic_renewal"]])
                if "nic_renewal" in columns and columns["nic_renewal"] < len(cells)
                else "",
                status=_cell_text(cells[columns["status"]])
                if "status" in columns and columns["status"] < len(cells)
                else "",
            )
        )

    return domains


def parse_domain_list(html: str) -> list[DomainInfo]:
    ensure_authenticated(html)
    soup = BeautifulSoup(html, "lxml")

    dominios_box = soup.select_one("#dominios")
    if dominios_box is not None:
        table = dominios_box.find("table")
        if table is not None:
            domains = _parse_domain_table(table)
            if domains:
                return sorted(domains, key=lambda item: item.domain.lower())

    for table in soup.find_all("table"):
        domains = _parse_domain_table(table)
        if domains:
            return sorted(domains, key=lambda item: item.domain.lower())

    fallback = sorted(set(DOMAIN_LINK_RE.findall(html)), key=str.lower)
    return [DomainInfo(domain=domain) for domain in fallback]


def parse_zone_records(html: str, domain: str) -> list[DnsRecord]:
    ensure_authenticated(html)
    soup = BeautifulSoup(html, "lxml")
    records: list[DnsRecord] = []

    for table in soup.select("table.dns"):
        for row in table.select("tr"):
            cells = row.find_all("td")
            if len(cells) < 3:
                continue
            host = cells[0].get_text(strip=True)
            rtype = cells[1].get_text(strip=True)
            value = cells[2].get_text(strip=True)
            if not host or not rtype or rtype.lower() == "tipo":
                continue

            reg_id = ""
            if len(cells) >= 4:
                link = cells[3].find("a", href=True)
                if link:
                    match = REGDNS_RE.search(unquote(link["href"]))
                    if match:
                        reg_id = match.group(1)

            records.append(
                DnsRecord(
                    host=host,
                    type=rtype.upper(),
                    value=value,
                    reg_id=reg_id,
                    domain=domain,
                )
            )

    return records
