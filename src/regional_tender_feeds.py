"""Read current notices from CanadaBuys open data and AusTender public listings."""

import csv
import io
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import unescape
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

CANADA = "https://canadabuys.canada.ca"
CANADA_FEED = CANADA + "/opendata/pub/openTenderNotice-ouvertAvisAppelOffres.csv"
AUSTRALIA = "https://www.tenders.gov.au"
AUSTRALIA_FEED = AUSTRALIA + "/Atm?Page=1&ItemsPerPage=0"
CANADA_TIME = timezone(timedelta(hours=-5))  # Publisher's CSV data dictionary.
CANBERRA = ZoneInfo("Australia/Canberra")
MAX_TRACKED_PER_SOURCE = 60
MAX_AU_PAGES = 12
AU_DETAIL_PATH = re.compile(r"/Atm/Show/[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
AU_FIELD = re.compile(r'<div class="list-desc">\s*<span>(.*?)</span>\s*<div class="list-desc-inner">(.*?)</div>', re.S)
CANADA_BID_TYPES = {
    "request for proposal", "rfp against supply arrangement", "request for quotation",
    "invitation to tender", "request for standing offer", "request for supply arrangement",
}
CANADA_NOTICE_HOSTS = {
    "canadabuys.canada.ca", "discovery.ariba.com", "portal.us.bn.cloud.ariba.com", "www.merx.com",
}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _download(url, limit):
    request = Request(url, headers={"User-Agent": "GlobalBrokerAI/1.0"})
    with build_opener(_NoRedirect()).open(request, timeout=7) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("oversized feed")
    return data.decode("utf-8-sig")


def _plain(html):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def canada_notices(body, now):
    reader = csv.DictReader(io.StringIO(body), strict=True)
    required = {
        "referenceNumber-numeroReference", "title-titre-eng", "tenderClosingDate-appelOffresDateCloture",
        "tenderStatus-appelOffresStatut-eng", "procurementCategory-categorieApprovisionnement",
        "noticeType-avisType-eng", "noticeURL-URLavis-eng",
    }
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("CanadaBuys schema changed")

    latest = {}
    for row in reader:
        reference = row["referenceNumber-numeroReference"] or ""
        if not re.fullmatch(r"[A-Za-z0-9_:.\-/]{1,120}", reference):
            continue
        revision = row.get("amendmentNumber-numeroModification") or ""
        rank = (row.get("amendmentDate-dateModification") or row.get("publicationDate-datePublication") or "",
                int(revision) if revision.isdecimal() and len(revision) <= 8 else -1)
        if reference not in latest or rank > latest[reference][0]:
            latest[reference] = (rank, row)

    rows = []
    for reference, (_, row) in latest.items():
        if row["tenderStatus-appelOffresStatut-eng"] != "Open" or row["procurementCategory-categorieApprovisionnement"] != "*GD":
            continue
        if (row["noticeType-avisType-eng"] or "").casefold() not in CANADA_BID_TYPES:
            continue
        try:
            deadline = datetime.fromisoformat(row["tenderClosingDate-appelOffresDateCloture"])
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=CANADA_TIME)
            url = row["noticeURL-URLavis-eng"] or row.get("noticeURL-URLavis-fra") or ""
            parsed = urlsplit(url)
            trusted_url = parsed.scheme == "https" and parsed.netloc in CANADA_NOTICE_HOSTS
        except (ValueError, TypeError):
            continue
        title = _plain(row["title-titre-eng"] or row.get("title-titre-fra") or "")
        if deadline <= now or not trusted_url or not title:
            continue
        rows.append({
            "id": "canadabuys:" + reference,
            "source": "CANADABUYS",
            "source_url": url,
            "title_original": title,
            "detail_original": _plain(row.get("tenderDescription-descriptionAppelOffres-eng") or "")[:6000] or title,
            "buyer-name": row.get("contractingEntityName-nomEntitContractante-eng") or "",
            "buyer-country": "Canada",
            "country_code": "CA",
            "contract-nature": "goods",
            "publication_date": row.get("publicationDate-datePublication") or "",
            "source_updated_at": row.get("amendmentDate-dateModification") or row.get("publicationDate-datePublication") or "",
            "deadline-receipt-tender-date-lot": deadline.isoformat(),
        })
    return rows


def australia_page(body, now):
    sections = re.split(r'<p class="lead" role="heading" aria-level="2">', body)[1:]
    if not sections:
        raise ValueError("AusTender notice rows missing")
    rows = []
    for section in sections:
        title = _plain(section.split("</p>", 1)[0])
        fields = {_plain(key): value for key, value in AU_FIELD.findall(section)}
        link = re.search(r'href="([^"]+)"', fields.get("ATM ID:", ""))
        if not link or not AU_DETAIL_PATH.fullmatch(link[1]) or not title:
            continue
        if re.match(r"^(?:RFI|EOI|REOI)\b", _plain(fields["ATM ID:"]), re.I):
            continue
        close = _plain(fields.get("Close Date & Time:", ""))
        try:
            deadline = datetime.strptime(close.removesuffix(" (ACT Local Time)"), "%d-%b-%Y %I:%M %p").replace(tzinfo=CANBERRA)
        except ValueError:
            continue
        if deadline <= now:
            continue
        rows.append({
            "id": "austender:" + link[1].rsplit("/", 1)[-1].lower(),
            "source": "AUSTENDER",
            "source_url": AUSTRALIA + link[1],
            "title_original": title,
            "detail_original": _plain(fields.get("Description:", ""))[:6000] or title,
            "buyer-name": _plain(fields.get("Agency:", "")),
            "buyer-country": "Australia",
            "country_code": "AU",
            "deadline-receipt-tender-date-lot": deadline.isoformat(),
        })
    next_link = re.search(r'<li class="next"><a href="(\?Page=[0-9]+&amp;ItemsPerPage=0)"', body)
    return rows, unescape(next_link[1]) if next_link else None


def scan_canada(now):
    try:
        rows = canada_notices(_download(CANADA_FEED, 16 * 1024 * 1024), now)
    except (OSError, ValueError, csv.Error):
        return [], "source_unavailable"
    return rows, "scanned"


def scan_australia(now):
    url = AUSTRALIA_FEED
    rows = {}
    visited = set()
    try:
        while url and len(visited) < MAX_AU_PAGES:
            if url in visited:
                raise ValueError("duplicate AusTender page")
            visited.add(url)
            page, next_query = australia_page(_download(url, 2 * 1024 * 1024), now)
            for row in page:
                rows.setdefault(row["id"], row)
            url = AUSTRALIA + "/Atm" + next_query if next_query else None
    except (OSError, ValueError):
        return [], "source_unavailable"
    return list(rows.values()), "page_limit_reached" if url else "scanned"


def scan(now=None):
    now = now or datetime.now(timezone.utc)
    with ThreadPoolExecutor(max_workers=2) as pool:
        canada = pool.submit(scan_canada, now)
        australia = pool.submit(scan_australia, now)
    return {"CANADABUYS": canada.result(), "AUSTENDER": australia.result()}
