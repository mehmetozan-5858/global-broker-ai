from datetime import date
import unittest
from src.ted_open_discovery import discover_ted


def notice(number, deadline, form="competition", ended=False, masked=True):
    return {"source":"TED","publication-number":number,"form-type":form,
            "buyer_masked":masked,"deadline-receipt-tender-date-lot":deadline,"competition-termination-proc":ended,
            "publication-date":"2026-11-30"}


class TedOpenDiscoveryTests(unittest.TestCase):
    def test_two_scans_keep_open_notices_across_publication_boundary(self):
        old = notice("828133-2026", ["2026-12-29+01:00"] * 3)
        new = notice("831828-2026", "2026-12-30+01:00")
        today = date(2026, 12, 15)
        calls = []
        def search(query, limit, *, only_latest=False):
            calls.append((query, limit, only_latest))
            rows = [old] if "20261130" in query or only_latest else [new]
            return {"notices": rows, "totalNoticeCount": len(rows)}
        previous = discover_ted(search, date(2026,12,14), [], recovery={})
        result = discover_ted(search, today, previous, recovery={})
        self.assertEqual([row["publication-number"] for row in result], ["828133-2026","831828-2026"])
        self.assertIn("publication-date >= 20261201", calls[1][0])
        self.assertIn('publication-number = "828133-2026"', calls[2][0])
        self.assertTrue(calls[2][2])

    def test_fresh_recheck_never_copies_withdrawn_expired_or_awarded_records(self):
        rows = [notice(f"82813{i}-2026", "2026-12-29") for i in range(4)]
        def search(query, limit, *, only_latest=False):
            current = [
                notice("828131-2026","2026-12-29",ended=True),
                notice("828132-2026","2026-12-29",form="result"),
                notice("828133-2026","2026-12-14"),
            ] if only_latest else []
            return {"notices":current,"totalNoticeCount":len(current)}
        self.assertEqual(discover_ted(search,date(2026,12,15),rows,recovery={}),[])

    def test_incomplete_recheck_fails_before_replacement_not_silent_zero(self):
        old = notice("828133-2026", "2026-12-29")
        def search(query, limit, *, only_latest=False):
            return {"notices": [], "totalNoticeCount": 1 if only_latest else 0}
        with self.assertRaisesRegex(RuntimeError,"keep last published snapshot"):
            discover_ted(search,date(2026,12,15),[old],recovery={})
