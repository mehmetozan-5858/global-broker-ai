"""Rank reporting economies by a product's recorded international trade."""

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from src.china_import_radar import API

REPORTERS = "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json"
LIMIT = 500
PILOT_PRODUCTS = ("0805", "1806", "7610", "8415", "6907")


def _json(url):
    request = Request(url, headers={"User-Agent": "GlobalBrokerResearch/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=15) as response:
        body = response.read(5_000_001)
    if len(body) > 5_000_000:
        raise ValueError("oversized Comtrade response")
    return json.loads(body)


def _reporters():
    catalog = _json(REPORTERS)["results"]
    return {
        row["reporterCode"]: (row["reporterCodeIsoAlpha2"], row["reporterDesc"])
        for row in catalog
        if row.get("isGroup") is False and re.fullmatch(r"[A-Z]{2}", row.get("reporterCodeIsoAlpha2") or "")
    }


def _query(hs_code, year, flow, partner, reporters):
    url = API + "?" + urlencode({
        "cmdCode": hs_code, "period": year, "flowCode": flow, "partnerCode": partner,
        "partner2Code": 0, "customsCode": "C00", "motCode": 0, "maxRecords": LIMIT,
    })
    payload = _json(url)
    rows = payload.get("data")
    if payload.get("error") or not isinstance(rows, list) or payload.get("count") != len(rows):
        raise ValueError("invalid Comtrade data")
    values = {}
    conflicts = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        code, value = row.get("reporterCode"), row.get("primaryValue")
        if (
            code not in reporters or row.get("cmdCode") != hs_code or str(row.get("period")) != str(year)
            or row.get("flowCode") != flow or row.get("partnerCode") != partner or row.get("partner2Code") != 0
            or row.get("customsCode") != "C00" or row.get("motCode") != 0
            or type(value) not in (int, float) or not math.isfinite(value) or value < 0
        ):
            continue
        if code in values and values[code] != value:
            conflicts.add(code)
        values[code] = value
    for code in conflicts:
        del values[code]
    return values, {
        "url": url, "rows_received": len(rows), "economies": len(values),
        "preview_limit_reached": len(rows) >= LIMIT, "conflicting_economies": len(conflicts),
    }


def rank_markets(hs_code, year, flow, reporters):
    direction = {"M": "import", "X": "export"}[flow]
    slices = {"world": (year, 0), "previous_year": (year - 1, 0), "turkiye": (year, 792)}
    values, evidence = {}, {}
    for label, (period, partner) in slices.items():
        try:
            values[label], evidence[label] = _query(hs_code, period, flow, partner, reporters)
        except (OSError, ValueError):
            values[label], evidence[label] = {}, {"status": "unavailable"}

    markets = []
    for code, total in sorted(values["world"].items(), key=lambda item: (-item[1], item[0])):
        iso, name = reporters[code]
        previous = values["previous_year"].get(code)
        turkiye = values["turkiye"].get(code)
        markets.append({
            "country_code": iso, "economy": name, "trade_usd": total,
            "previous_year_usd": previous,
            "annual_change_pct": round(100 * (total / previous - 1), 2) if previous else None,
            "turkiye_trade_usd": turkiye,
            "turkiye_share_pct": round(100 * turkiye / total, 4) if total and turkiye is not None and turkiye <= total else None,
        })
    return {"hs_code": hs_code, "year": year, "direction": direction, "markets": markets, "evidence": evidence}


def main():
    now = datetime.now(timezone.utc)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hs", nargs="+", default=PILOT_PRODUCTS)
    parser.add_argument("--year", type=int, default=now.year - 1)
    parser.add_argument("--direction", choices=("import", "export"), default="import")
    parser.add_argument("--check", action="store_true", help="Print coverage counts instead of trade data.")
    args = parser.parse_args()
    codes = list(dict.fromkeys(args.hs))
    if len(codes) > 5 or any(not re.fullmatch(r"(?:[0-9]{4}|[0-9]{6})", code) for code in codes):
        parser.error("use up to five distinct 4- or 6-digit HS codes")
    if not 1993 <= args.year < now.year:
        parser.error("year must be a completed calendar year in the range 1993 to present")

    try:
        reporters = _reporters()
        if not reporters:
            raise ValueError("empty reporter catalog")
    except (OSError, ValueError, TypeError, KeyError):
        sys.exit("UN Comtrade reporter catalog unavailable")
    flow = {"import": "M", "export": "X"}[args.direction]
    products = [rank_markets(code, args.year, flow, reporters) for code in codes]
    if args.check:
        for product in products:
            print(product["hs_code"], "economies", len(product["markets"]),
                  "coverage", json.dumps(product["evidence"]))
    else:
        print(json.dumps({
            "source": "United Nations Statistics Division, UN Comtrade",
            "data_type": "reported_trade_statistics",
            "checked_at": now.isoformat(),
            "products": products,
        }, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if all(product["markets"] for product in products) else 1


if __name__ == "__main__":
    sys.exit(main())
