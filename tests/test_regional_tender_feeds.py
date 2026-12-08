import csv
import io
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from src.regional_tender_feeds import australia_page, canada_notices, scan

NOW = datetime(2026, 12, 8, 21, tzinfo=timezone.utc)
CANADA_ROW = {
    "referenceNumber-numeroReference": "cb-42-1234",
    "amendmentNumber-numeroModification": "001",
    "title-titre-eng": "Supply of pumps",
    "tenderClosingDate-appelOffresDateCloture": "2026-12-08T16:30:00",
    "tenderStatus-appelOffresStatut-eng": "Open",
    "procurementCategory-categorieApprovisionnement": "*GD",
    "noticeType-avisType-eng": "Request for Proposal",
    "noticeURL-URLavis-eng": "https://canadabuys.canada.ca/en/tender-opportunities/tender-notice/cb-42-1234",
    "contactInfoEmail-informationsContactCourriel": "private@example.com",
}
AU_HTML = """
<p class="lead" role="heading" aria-level="2">Laboratory equipment</p>
<div class="list-desc"><span>ATM ID:</span><div class="list-desc-inner"><a href="/Atm/Show/b3f4a913-b57c-4bd0-b2e7-5b108f0870fe">RFT 100</a></div></div>
<div class="list-desc"><span>Close Date &amp; Time:</span><div class="list-desc-inner">9-Dec-2026 12:00 pm <span>(ACT Local Time)</span></div></div>
<div class="list-desc"><span>Agency:</span><div class="list-desc-inner">Example agency</div></div>
<li class="next"><a href="?Page=2&amp;ItemsPerPage=0" aria-label="Next page">Next</a></li>
"""


def canada_csv(*rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CANADA_ROW)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


class RegionalTenderFeedsTest(unittest.TestCase):
    def test_canada_uses_fixed_offset_and_excludes_contact_fields(self):
        rows = canada_notices(canada_csv(CANADA_ROW), NOW)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["deadline-receipt-tender-date-lot"], "2026-12-08T16:30:00-05:00")
        self.assertNotIn("private@example.com", str(rows))

    def test_cancellation_in_latest_revision_removes_canada_notice(self):
        cancelled = dict(CANADA_ROW, **{
            "amendmentNumber-numeroModification": "002",
            "tenderStatus-appelOffresStatut-eng": "Cancelled",
        })
        self.assertEqual(canada_notices(canada_csv(CANADA_ROW, cancelled), NOW), [])

    def test_australia_uses_local_closing_time_and_official_next_page(self):
        rows, next_page = australia_page(AU_HTML, NOW)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["deadline-receipt-tender-date-lot"], "2026-12-09T12:00:00+11:00")
        self.assertEqual(next_page, "?Page=2&ItemsPerPage=0")
        self.assertEqual(australia_page(AU_HTML.replace("RFT 100", "RFI 100"), NOW)[0], [])
        self.assertEqual(australia_page(AU_HTML, datetime(2026, 12, 9, 2, tzinfo=timezone.utc))[0], [])

    @patch("src.regional_tender_feeds._download")
    def test_failure_in_one_country_does_not_erase_other_results(self, download):
        def source(url, limit):
            if "canadabuys" in url:
                return canada_csv(CANADA_ROW)
            raise TimeoutError()
        download.side_effect = source
        results = scan(NOW)
        self.assertEqual(results["AUSTENDER"], ([], "source_unavailable"))
        self.assertEqual(len(results["CANADABUYS"][0]), 1)
