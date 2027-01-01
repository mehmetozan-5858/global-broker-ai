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

    def test_240_rechecks_are_bounded_parallel_deterministic_and_fresh(self):
        import re
        import threading
        from collections import Counter
        rows = [notice(f"{800000+i}-2026", "2027-01-20") for i in range(240)]
        active = peak = 0
        barrier = threading.Barrier(4)
        lock = threading.Lock()
        calls = []
        def search(query, limit, *, only_latest=False):
            nonlocal active, peak
            if not only_latest:
                return {"notices": [], "totalNoticeCount": 0}
            ids = re.findall(r'publication-number = "([^"]+)"', query)
            self.assertLessEqual(len(ids), 30)
            self.assertEqual(limit, len(ids))
            with lock:
                calls.append(ids)
                active += 1
                peak = max(peak, active)
            barrier.wait(timeout=5)
            result = [{**notice(n, "2027-01-20"), "source_payload": "fresh"} for n in reversed(ids)]
            with lock:
                active -= 1
            return {"notices": result, "totalNoticeCount": len(result)}
        out = discover_ted(search, date(2027,1,1), rows, recovery={}, procedure_pilot=False)
        self.assertEqual(len(calls), 8)
        self.assertEqual(peak, 4)
        self.assertEqual(Counter(n for batch in calls for n in batch), Counter(row["publication-number"] for row in rows))
        self.assertEqual([r["publication-number"] for r in out], [r["publication-number"] for r in rows])
        self.assertTrue(all(r["source_payload"] == "fresh" for r in out))

    def test_over_budget_and_duplicate_fail_closed(self):
        rows = [notice(f"{800000+i}-2026", "2027-01-20") for i in range(241)]
        calls = []
        def search(query, limit, *, only_latest=False):
            calls.append(query)
            result = [rows[0], rows[0]] if only_latest else []
            return {"notices": result, "totalNoticeCount": len(result)}
        with self.assertRaisesRegex(RuntimeError, "241/240"):
            discover_ted(search, date(2027,1,1), rows, recovery={}, procedure_pilot=False)
        self.assertEqual(len(calls), 1)
        with self.assertRaisesRegex(RuntimeError, "duplicate"):
            discover_ted(search, date(2027,1,1), rows[:2], recovery={}, procedure_pilot=False)

    def test_recheck_timeout_and_one_failed_batch_never_return_partial_pool(self):
        from unittest.mock import patch
        from io import BytesIO
        import re
        from src.broker import ted_search
        with patch("src.broker.urllib.request.urlopen", side_effect=[
                BytesIO(b"{}"), BytesIO(b"{}")]) as open_url:
            ted_search("publication-date >= 20270101", 250)
            ted_search('publication-number = "1-2026"', 1, only_latest=True)
            self.assertEqual([c.kwargs["timeout"] for c in open_url.call_args_list], [40, 12])
        rows = [notice(f"{800000+i}-2026", "2027-01-20") for i in range(150)]
        rows.append(notice("900000-2026", "2027-01-20", masked=False))
        def search(query, limit, *, only_latest=False):
            if not only_latest:
                return {"notices": [], "totalNoticeCount": 0}
            ids = re.findall(r'publication-number = "([^"]+)"', query)
            self.assertNotIn("900000-2026", ids)
            if "800149-2026" in ids:
                return {"notices": [], "totalNoticeCount": 1}
            result = [notice(n,"2027-01-20") for n in ids]
            return {"notices":result,"totalNoticeCount":len(result)}
        with self.assertRaisesRegex(RuntimeError,"Incomplete TED recheck"):
            discover_ted(search,date(2027,1,1),rows,recovery={},procedure_pilot=False)
