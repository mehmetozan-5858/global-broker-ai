"""Separate TED publication discovery from bounded deadline-based rechecks."""
from datetime import date, timedelta
import json
from pathlib import Path
import re

from src.opportunity_quality import parse_deadline

# Narrow recovery of two notices dropped on 2026-12-15. Both publication numbers
# were rechecked against the official TED Search API in ACTIVE/latest mode.
# The explicit date bounds stop the recovery after the original tender window.
_RECOVERY = {"828133-2026": date(2026, 12, 29), "828220-2026": date(2026, 12, 17)}
_MAX_TRACKED = 120
_BATCH_SIZE = 30


def publication_number(row):
    v = row.get("publication-number")
    if isinstance(v, list) and len(set(x for x in v if isinstance(x, str))) == 1 and all(isinstance(x, str) for x in v):
        v = v[0]
    return v if isinstance(v, str) and re.fullmatch(r"[0-9]{1,8}-[0-9]{4}", v) else None


def _open_until(row):
    form = row.get("form-type")
    if form != "competition" and form != ["competition"]:
        return None
    ended = row.get("competition-termination-proc")
    if ended not in (None, False, "false", [False], ["false"], []):
        return None
    raw = row.get("deadline-receipt-tender-date-lot")
    if isinstance(raw, list):
        values = [parse_deadline(v) for v in raw]
        return min(values) if values and all(values) else None
    return parse_deadline(raw) if isinstance(raw, str) else None


def read_previous_masked_rows(path):
    path = Path(path)
    if not path.exists():
        return []
    prior = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(prior, dict) or prior.get("mode") != "public_masked_feed":
        return []
    return prior.get("opportunities") or []


def _response_rows(response):
    rows = response.get("notices", response.get("results")) if isinstance(response, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise RuntimeError("Malformed TED search response; keep last published snapshot")
    return rows


def discover_ted(search, today, previous, *, recovery=None):
    start = today - timedelta(days=14)
    initial = _response_rows(search(f"publication-date >= {start:%Y%m%d} AND publication-date <= {today:%Y%m%d}", 250))
    # A competition explicitly marked terminated is never a fresh or recovered bid.
    initial = [r for r in initial if r.get("competition-termination-proc") in (None, False, "false", [False], ["false"], [])]
    found = {publication_number(row) for row in initial}
    tracked = {}
    for row in previous:
        if not isinstance(row, dict) or row.get("buyer_masked") is not True or row.get("source") != "TED":
            continue
        number, cutoff = publication_number(row), _open_until(row)
        if number and cutoff and cutoff >= today and number not in found:
            tracked[number] = min(cutoff, tracked.get(number, cutoff))
    for number, cutoff in (_RECOVERY if recovery is None else recovery).items():
        if cutoff >= today and number not in found:
            tracked.setdefault(number, cutoff)
    # Never silently prune open items if the configured recheck budget is hit.
    if len(tracked) > _MAX_TRACKED:
        raise RuntimeError("TED open notice recheck exceeds bounded budget; keep last published snapshot")
    retained = []
    keys = sorted(tracked, key=lambda number: (tracked[number], number))
    for offset in range(0, len(keys), _BATCH_SIZE):
        batch = keys[offset:offset + _BATCH_SIZE]
        clauses = " OR ".join(f'publication-number = "{number}"' for number in batch)
        # ACTIVE and latest are applied by the official search adapter. A missing,
        # withdrawn, replaced or closed row is not copied out of the old file.
        reply = search(f"({clauses}) AND deadline-receipt-tender-date-lot >= {today:%Y%m%d}", len(batch),
                       only_latest=True)
        current = _response_rows(reply)
        if type(reply.get("totalNoticeCount")) is not int or reply["totalNoticeCount"] != len(current):
            raise RuntimeError("Incomplete TED recheck response; keep last published snapshot")
        for row in current:
            number = publication_number(row)
            if number not in batch:
                raise RuntimeError("Unexpected publication in TED recheck response")
            cutoff = _open_until(row)
            if cutoff is not None and cutoff >= today and number not in found:
                retained.append(row)
                found.add(number)
    return [*retained, *initial]
