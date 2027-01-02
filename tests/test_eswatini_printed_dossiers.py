import json
import unittest


from src.customer_procurement_scope import customer_scope

ROWS = json.loads("[{\"id\":\"OP00487927\",\"opportunity_id\":\"OP00487927\",\"source\":\"WORLD_BANK\",\"notice_status\":\"Published\",\"notice_type\":\"Invitation for Bids\",\"project_id\":\"P173151\",\"noticedate\":\"16-Dec-2026\",\"submission_deadline_date\":\"2027-01-29T00:00:00Z\",\"country_code\":\"\",\"buyer-country\":\"Eswatini\",\"market_region\":\"Afrika\",\"title_original\":\"Supply and Delivery of Printed Siswati Sets Support Materials for Early Grade Reading - Grade 1\"},{\"id\":\"OP00487922\",\"opportunity_id\":\"OP00487922\",\"source\":\"WORLD_BANK\",\"notice_status\":\"Published\",\"notice_type\":\"Invitation for Bids\",\"project_id\":\"P173151\",\"noticedate\":\"16-Dec-2026\",\"submission_deadline_date\":\"2027-01-29T00:00:00Z\",\"country_code\":\"\",\"buyer-country\":\"Eswatini\",\"market_region\":\"Afrika\",\"title_original\":\"Supply and Delivery of Printed Mathematics Sets Support Materials for Early Grade Reading - Grade 1\"}]")


class EswatiniPrintedDossierTest(unittest.TestCase):
    def test_latest_masked_rows_show_distinct_reviewed_terms(self):
        expected = {
            "OP00487922": ("matematik", "1.500", "200.000", "637.331"),
            "OP00487927": ("siSwati", "1.000", "150.000", "444.929"),
        }
        for row in ROWS:
            with self.subTest(id=row["id"]):
                term, fee, guarantee, estimate = expected[row["id"]]
                scope = customer_scope(row, row["id"], {})
                self.assertIn(term, scope["title"])
                self.assertIn(f"{fee} SZL", scope["review_note"])
                self.assertIn(f"{guarantee} SZL", scope["submission"])
                self.assertIn(f"{estimate} USD", scope["total_estimate"])
                self.assertIn("09.00", scope["deadline"])
                self.assertNotIn("quantity", scope["items"][0])
                self.assertNotIn("delivery_city", scope)
                self.assertNotRegex(str(scope), r"https?://|@|SZ-MOET")

    def test_changed_source_records_cannot_inherit_reviewed_facts(self):
        changes = {
            "notice_version_no": "2", "notice_status": "Cancelled",
            "notice_type": "Contract Award", "project_id": "POTHER",
            "submission_deadline_date": "2027-02-01T00:00:00Z",
            "bid_reference_no": "OTHER-RFB", "reviewed_scope_stale": True,
            "country_code": "ZA", "title_original": "Computers",
            "noticedate": "17-Dec-2026",
        }
        for row in ROWS:
            for key, value in changes.items():
                with self.subTest(notice=row["id"], key=key):
                    self.assertIsNone(customer_scope({**row, key: value}, row["id"], {}))


    def test_exact_masked_identity_through_customer_api(self):
        rows = [{**row, "sector_id": "other", "buyer_masked": True,
                 "export_goods_review": {"status": "goods_candidate"},
                 "contact_email": "private@example.invalid"} for row in ROWS]
        from test_customer_feed_api_roundtrip import CustomerFeedAPIRoundtripTests
        runner = CustomerFeedAPIRoundtripTests()
        status, payload = runner.request(rows, ["other"], ["SZ"])
        self.assertEqual((status, payload["count"]), (200, 2))
        self.assertEqual({row["country_code"] for row in payload["opportunities"]}, {"SZ"})
        self.assertTrue(all(row["buyer_masked"] for row in payload["opportunities"]))
        self.assertTrue(all(row.get("customer_scope") for row in payload["opportunities"]))
        self.assertNotIn("private@example", json.dumps(payload))
        self.assertEqual(runner.request(rows, ["other"], ["ZA"])[1]["count"], 0)
        self.assertEqual(runner.request(rows, ["other"], ["SZ"], token=False)[0], 401)
