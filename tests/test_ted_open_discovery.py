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
        previous = discover_ted(search, date(2026,12,14), [], recovery={}, procedure_pilot=False)
        result = discover_ted(search, today, previous, recovery={}, procedure_pilot=False)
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
        self.assertEqual(discover_ted(search,date(2026,12,15),rows,recovery={}, procedure_pilot=False),[])

    def test_incomplete_recheck_fails_before_replacement_not_silent_zero(self):
        old = notice("828133-2026", "2026-12-29")
        def search(query, limit, *, only_latest=False):
            return {"notices": [], "totalNoticeCount": 1 if only_latest else 0}
        with self.assertRaisesRegex(RuntimeError,"keep last published snapshot"):
            discover_ted(search,date(2026,12,15),[old],recovery={}, procedure_pilot=False)

    def test_exact_procedure_replaces_old_revision_and_never_guesses(self):
        procedure = "946b803a-91eb-4bed-8d9b-92a45263fe26"
        old = {**notice("831939-2026", "2027-01-06"), "procedure-identifier": procedure}
        new = {**notice("868439-2026", "2027-01-06"), "procedure-identifier": procedure}

        def get(rows, total=None):
            def search(query, limit, *, only_latest=False):
                if only_latest:
                    self.assertEqual(query, f'procedure-identifier = "{procedure}"')
                    self.assertEqual(limit, 2)
                    return {"notices": rows, "totalNoticeCount": len(rows) if total is None else total}
                return {"notices": [old], "totalNoticeCount": 1}
            return discover_ted(search, date(2026, 12, 16), [old], recovery={})
        self.assertEqual(get([new]), [new])
        for rows in ([], [old], [old, new], [{**new, "form-type": "result"}],
                     [{**new, "competition-termination-proc": True}],
                     [{**new, "deadline-receipt-tender-date-lot": "2026-12-15"}]):
            self.assertEqual(get(rows), [])
        with self.assertRaisesRegex(RuntimeError, "Unexpected TED procedure"):
            get([{**new, "procedure-identifier": "unrelated"}])
        with self.assertRaisesRegex(RuntimeError, "Incomplete TED procedure recheck"):
            get([new], total=2)
