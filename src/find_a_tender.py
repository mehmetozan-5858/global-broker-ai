"""Import open UK goods notices from the official Find a Tender OCDS feed."""

import json
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

API = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"
NOTICE_BASE = "https://www.find-tender.service.gov.uk/Notice/"
MAX_BYTES = 8 * 1024 * 1024
MAX_PAGES = 4


def _date(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


def _notice_rows(releases, now):
    latest = {}
    for release in releases:
        if not isinstance(release, dict):
            continue
        ocid = release.get("ocid")
        published = _date(release.get("date"))
        if not published or not isinstance(ocid, str) or not re.fullmatch(r"ocds-h6vhtk-[0-9a-f]{6}", ocid):
            continue
        if ocid not in latest or published > latest[ocid][0]:
            latest[ocid] = (published, release)

    rows = []
    for ocid, (_, release) in latest.items():
        tender = release.get("tender")
        tags = release.get("tag")
        if not isinstance(tender, dict) or tags not in (["tender"], ["tenderUpdate"]):
            continue
        if tender.get("status") != "active" or tender.get("mainProcurementCategory") != "goods":
            continue
        period = tender.get("tenderPeriod") or {}
        deadline = _date(period.get("endDate")) if isinstance(period, dict) else None
        notice_id = release.get("id")
        title = tender.get("title")
        if not deadline or deadline <= now or not isinstance(notice_id, str) or not re.fullmatch(r"[0-9]{6}-[0-9]{4}", notice_id):
            continue
        if not isinstance(title, str) or not title.strip():
            continue
        notice_url = NOTICE_BASE + notice_id
        documents = tender.get("documents") or []
        if not isinstance(documents, list) or not any(
            isinstance(document, dict) and document.get("id") == notice_id
            and document.get("documentType") == "tenderNotice" and document.get("url") == notice_url
            for document in documents
        ):
            continue

        buyer = release.get("buyer")
        buyer_name = buyer.get("name") if isinstance(buyer, dict) else ""
        description = tender.get("description")
        row = {
            "id": ocid,
            "notice_id": notice_id,
            "source": "UK_FIND_A_TENDER",
            "source_name": "UK Find a Tender",
            "source_url": notice_url,
            "source_attribution": "Contains public sector information licensed under the Open Government Licence v3.0.",
            "title_original": title.strip(),
            "detail_original": description.strip() if isinstance(description, str) and description.strip() else title.strip(),
            "buyer-name": buyer_name if isinstance(buyer_name, str) else "",
            "buyer-country": "United Kingdom",
            "country_code": "GB",
            "contract-nature": "goods",
            "publication_date": release["date"],
            "deadline-receipt-tender-date-lot": period["endDate"],
        }
        lots = tender.get("lots")
        if isinstance(lots, list) and len(lots) > 1:
            row["source_lot_selection_required"] = True
            row["lot_count"] = len(lots)
        rows.append(row)
    return rows


def _valid_page_url(url):
    return isinstance(url, str) and urlsplit(url)._replace(query="").geturl() == API


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def scan(now=None):
    now = now or datetime.now(timezone.utc)
    window = {
        "updatedFrom": (now - timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M:%S"),
        "updatedTo": now.strftime("%Y-%m-%dT%H:%M:%S"),
        "limit": 100,
    }
    url = API + "?" + urlencode(window)
    releases = []
    visited = set()
    opener = build_opener(_NoRedirect())
    try:
        while url and len(visited) < MAX_PAGES:
            if url in visited or not _valid_page_url(url):
                raise ValueError("invalid pagination")
            visited.add(url)
            request = Request(url, headers={"Accept": "application/json", "User-Agent": "GlobalBrokerAI/1.0"})
            with opener.open(request, timeout=7) as response:
                if not _valid_page_url(response.geturl()):
                    raise ValueError("unexpected response URL")
                data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError("oversized source response")
            page = json.loads(data)
            if not isinstance(page, dict) or not isinstance(page.get("releases"), list):
                raise ValueError("invalid source response")
            releases.extend(page["releases"])
            links = page.get("links") or {}
            if not isinstance(links, dict):
                raise ValueError("invalid source links")
            url = links.get("next")
    except (OSError, ValueError, TypeError):
        return [], {"status": "source_unavailable", "pages_attempted": len(visited), "count": 0}

    rows = _notice_rows(releases, now)
    return rows, {
        "status": "page_limit_reached" if url else "scanned",
        "pages_attempted": len(visited),
        "releases_read": len(releases),
        "count": len(rows),
    }
