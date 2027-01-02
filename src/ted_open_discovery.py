"""Separate TED publication discovery from bounded deadline-based rechecks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path
import re

from src.opportunity_quality import parse_deadline

# Narrow recovery of two notices dropped on 2026-12-15. Both publication numbers
# were rechecked against the official TED Search API in ACTIVE/latest mode.
# The explicit date bounds stop the recovery after the original tender window.
_RECOVERY = {"828133-2026": date(2026, 12, 29), "828220-2026": date(2026, 12, 17)}
# Official TED BT-04 identity links two publication IDs but each has notice-version 1.
# Fixed end bound: this pilot never creates a long-lived watch or extends a bid.
_SLOVENIA_PROCEDURE = "946b803a-91eb-4bed-8d9b-92a45263fe26"
_SLOVENIA_PUBLICATIONS = {"831939-2026", "868439-2026"}
_SLOVENIA_RECHECK_UNTIL = date(2027, 1, 6)
# Retain the same official request-size limit. 240 active IDs = 8
# requests, at most 4 concurrently (two waves). Beyond that bound fail closed.
_MAX_TRACKED = 240
_BATCH_SIZE = 30
_MAX_RECHECK_WORKERS = 4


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


def _slovenia_current(search, today):
    reply = search(f'procedure-identifier = "{_SLOVENIA_PROCEDURE}"', 2, only_latest=True)
    rows = _response_rows(reply)
    if type(reply.get("totalNoticeCount")) is not int or reply["totalNoticeCount"] != len(rows):
        raise RuntimeError("Incomplete TED procedure recheck; keep last published snapshot")
    if any(row.get("procedure-identifier") != _SLOVENIA_PROCEDURE for row in rows):
        raise RuntimeError("Unexpected TED procedure in recheck")
    if len(rows) != 1:
        return []
    row = rows[0]
    cutoff = _open_until(row)
    number = publication_number(row)
    explicit_nontermination = row.get("competition-termination-proc") is False
    if (number and number != "831939-2026" and explicit_nontermination
            and cutoff and today <= cutoff <= _SLOVENIA_RECHECK_UNTIL):
        return [row]
    return []


def discover_ted(search, today, previous, *, recovery=None, procedure_pilot=True):
    start = today - timedelta(days=14)
    initial = _response_rows(search(f"publication-date >= {start:%Y%m%d} AND publication-date <= {today:%Y%m%d}", 250))
    # A competition explicitly marked terminated is never a fresh or recovered bid.
    initial = [r for r in initial if r.get("competition-termination-proc") in (None, False, "false", [False], ["false"], [])]
    pilot_checked = procedure_pilot and today <= _SLOVENIA_RECHECK_UNTIL
    def part_of_pilot(row):
        return (row.get("procedure-identifier") == _SLOVENIA_PROCEDURE
                or publication_number(row) in _SLOVENIA_PUBLICATIONS)
    if pilot_checked:
        # Do not let an older search page overwrite the authoritative recheck.
        initial = [r for r in initial if not part_of_pilot(r)]
        initial = _slovenia_current(search, today) + initial
    found = {publication_number(row) for row in initial}
    tracked = {}
    for row in previous:
        if not isinstance(row, dict) or row.get("buyer_masked") is not True or row.get("source") != "TED":
            continue
        if pilot_checked and part_of_pilot(row):
            continue
        number, cutoff = publication_number(row), _open_until(row)
        if number and cutoff and cutoff >= today and number not in found:
            tracked[number] = min(cutoff, tracked.get(number, cutoff))
    for number, cutoff in (_RECOVERY if recovery is None else recovery).items():
        if cutoff >= today and number not in found:
            tracked.setdefault(number, cutoff)
    # Never silently prune open items if the configured recheck budget is hit.
    if len(tracked) > _MAX_TRACKED:
        raise RuntimeError("TED open notice recheck exceeds bounded budget "
                           f"({len(tracked)}/{_MAX_TRACKED}); keep last published snapshot")
    keys = sorted(tracked, key=lambda number: (tracked[number], number))
    batches = [keys[i:i + _BATCH_SIZE] for i in range(0, len(keys), _BATCH_SIZE)]

    def recheck(batch):
        clauses = " OR ".join(f'publication-number = "{number}"' for number in batch)
        # ACTIVE and latest are applied by the official search adapter. A missing,
        # withdrawn, replaced or closed row is never copied from a previous file.
        reply = search(f"({clauses}) AND deadline-receipt-tender-date-lot >= {today:%Y%m%d}", len(batch),
                       only_latest=True)
        current = _response_rows(reply)
        if type(reply.get("totalNoticeCount")) is not int or reply["totalNoticeCount"] != len(current):
            raise RuntimeError("Incomplete TED recheck response; keep last published snapshot")
        unique = {}
        for row in current:
            number = publication_number(row)
            if number not in batch or number in unique:
                raise RuntimeError("Unexpected or duplicate publication in TED recheck response; keep last published snapshot")
            unique[number] = row
        return [unique[number] for number in batch if number in unique]

    # Validate every response before assembling any replacement rows; map keeps the
    # deadline/identity ordering independent of network completion order.
    with ThreadPoolExecutor(max_workers=_MAX_RECHECK_WORKERS) as pool:
        checked = list(pool.map(recheck, batches))
    retained = []
    for current in checked:
        for row in current:
            number = publication_number(row)
            cutoff = _open_until(row)
            if cutoff is not None and cutoff >= today and number not in found:
                retained.append(row)
                found.add(number)
    return [*retained, *initial]
