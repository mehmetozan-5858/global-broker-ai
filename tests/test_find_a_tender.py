import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from src.find_a_tender import API, NOTICE_BASE, _notice_rows, scan
from src.public_opportunity_projection import project_public_opportunity


NOW = datetime(2026, 12, 8, 21, tzinfo=timezone.utc)


def release(notice_id, timestamp, tags=None):
    return {
        "ocid": "ocds-h6vhtk-07bd7b",
        "id": notice_id,
        "date": timestamp,
        "tag": tags or ["tender"],
        "buyer": {"name": "Example authority"},
        "tender": {
            "title": "Supply of generators",
            "status": "active",
            "mainProcurementCategory": "goods",
            "tenderPeriod": {"endDate": "2026-12-14T12:00:00Z"},
            "documents": [{"id": notice_id, "documentType": "tenderNotice", "url": NOTICE_BASE + notice_id}],
            "lots": [{"id": "1"}, {"id": "2"}],
        },
    }


class FindATenderTest(unittest.TestCase):
    def test_revision_has_stable_identity_and_masked_public_projection(self):
        old = release("116350-2026", "2026-12-08T19:00:00Z")
        update = release("116351-2026", "2026-12-08T20:00:00Z", ["tenderUpdate"])
        rows = _notice_rows([update, old], NOW)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["notice_id"], update["id"])
        public = project_public_opportunity(row)
        self.assertEqual(public["opportunity_id"], old["ocid"])
        self.assertEqual(public["country_code"], "GB")
        self.assertTrue(public["lot_selection_required"])
        self.assertIn("Open Government Licence", public["source_attribution"])
        self.assertNotIn("source_url", public)
        self.assertNotIn("buyer-name", public)

    def test_cancellation_supersedes_older_open_notice(self):
        old = release("116350-2026", "2026-12-08T19:00:00Z")
        cancelled = release("116351-2026", "2026-12-08T20:00:00Z", ["tenderCancellation"])
        self.assertEqual(_notice_rows([old, cancelled], NOW), [])

    def test_elapsed_deadline_and_wrong_notice_origin_are_rejected(self):
        row = release("116350-2026", "2026-12-08T19:00:00Z")
        row["tender"]["tenderPeriod"]["endDate"] = "2026-12-08T20:00:00Z"
        self.assertEqual(_notice_rows([row], NOW), [])
        row["tender"]["tenderPeriod"]["endDate"] = "2026-12-14T20:00:00Z"
        row["tender"]["documents"][0]["url"] = API
        self.assertEqual(_notice_rows([row], NOW), [])

    @patch("src.find_a_tender.build_opener")
    def test_source_failure_returns_no_rows(self, opener):
        opener.return_value.open.side_effect = TimeoutError()
        rows, status = scan(NOW)
        self.assertEqual(rows, [])
        self.assertEqual(status["status"], "source_unavailable")
