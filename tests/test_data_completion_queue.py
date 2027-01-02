import unittest
from datetime import date

from src.data_completion_queue import build


class DataCompletionQueueTests(unittest.TestCase):
    def test_each_row_carries_recomputed_core_gate(self):
        row = {"data_completion": {"core_complete": True}, "ted_lot_selection_required": True}
        build({"opportunities": [row]})
        self.assertFalse(row["data_completion"]["core_complete"])
        self.assertIn("lot_selection", row["data_completion"]["missing_fields"])
        self.assertTrue(row["data_completion"]["source_backed_only"])

    def test_feed_aliases_do_not_create_false_missing_fields(self):
        row = {"borrower": "Public Buyer", "title": "Industrial pumps", "qty": 12,
               "responseDeadLine": "2026-12-31", "project_ctry_code": "DE",
               "notice_url": "https://example.org/notice/123"}
        self.assertEqual(build({"opportunities": [row]})["core_complete"], 1)

    def test_missing_ids_stay_addressable_across_reordering(self):
        a = {"title_original": "Pumps", "source": "official A"}
        b = {"title_original": "Valves", "source": "official B"}
        def ids(rows):
            return {x["product"]: x["opportunity_id"] for x in build({"opportunities": rows})["queue"]}
        first = ids([a,b])
        self.assertEqual(first, ids([b,a]))
        self.assertTrue(all(first.values()))
        self.assertEqual(len(set(first.values())), 2)

    def test_unknown_and_invalid_values_cannot_complete_a_record(self):
        row = {"buyer_name": "Buyer", "product_name": "Pump", "quantity": False,
               "deadline": "TBD", "country": "DE", "source_url": "https://"}
        result = build({"opportunities": [row]})
        self.assertEqual(result["core_complete"], 0)
        self.assertEqual(set(result["queue"][0]["missing_core_fields"]),
                         {"quantity_or_budget", "deadline", "official_source"})
        for quantity in [0, -1, "0", {}]:
            row["quantity"] = quantity
            self.assertIn("quantity_or_budget", build({"opportunities": [row]})["queue"][0]["missing_core_fields"])

    def test_project_title_is_not_buyer_identity(self):
        row = {"project_name": "Bridge Project", "title": "Pumps"}
        self.assertIn("buyer_identity", build({"opportunities": [row]})["queue"][0]["missing_core_fields"])

    def test_complete_and_incomplete_rows_are_counted(self):
        payload = {
            "opportunities": [
                {
                    "opportunity_id": "A",
                    "buyer_name": "Buyer A",
                    "product_name": "Pump",
                    "quantity": "10 units",
                    "deadline": "2026-12-31",
                    "country": "DE",
                    "source_url": "https://example.org/a",
                },
                {
                    "opportunity_id": "B",
                    "product_name": "Valve",
                    "country": "FR",
                },
            ]
        }

        result = build(payload)

        self.assertEqual(result["opportunities_reviewed"], 2)
        self.assertEqual(result["core_complete"], 1)
        self.assertEqual(result["core_incomplete"], 1)
        self.assertEqual(result["queue_count"], 1)
        self.assertIn("buyer_identity", result["queue"][0]["missing_core_fields"])
        self.assertEqual(result["queue"][0]["next_agent"], "source_research_agent")

    def test_world_bank_fallback_only_uses_verified_current_notice_total(self):
        deadline = "2027-01-29T00:00:00Z"
        fact = {"notice_id":"OP00487922", "notice_version":"1", "deadline":deadline,
                "estimated_budget":"637331", "budget_currency":"USD"}
        wb = {"source":"WORLD_BANK", "id":"OP00487922", "notice_type":"Invitation for Bids",
              "notice_status":"Published", "notice_version_no":"1", "submission_deadline_date":deadline,
              "title":"Textbooks", "country":"SZ", "source_url":"https://worldbank.org/notice",
              "world_bank_notice_estimate":fact}
        day = date(2026,12,20)
        base = build({"opportunities":[{**wb,"world_bank_notice_estimate":None}]}, today=day)["queue"][0]
        row = {**wb}
        actual = build({"opportunities":[row]}, today=day)["queue"][0]
        self.assertEqual(set(base["missing_core_fields"]) - set(actual["missing_core_fields"]), {"quantity_or_budget"})
        self.assertTrue(actual["research_only"] and actual["human_approval_required"])
        self.assertNotIn("quantity", row)
        self.assertNotIn("bid_price", row)
        for invalid, now in (
            ({"notice_version_no":"2"}, day),
            ({"id":"OP00487927"}, day),
            ({"notice_status":"Canceled"}, day),
            ({"notice_type":"Contract Award"}, day),
            ({"opportunity_status":"closed"}, day),
            ({"source_lot_selection_required":True}, day),
            ({"source":"TED"}, day),
            ({"world_bank_notice_estimate":{**fact,"estimated_budget":"NaN"}}, day),
            ({"world_bank_notice_estimate":{**fact,"budget_currency":"XXX"}}, day),
            ({"submission_deadline_date":"2027-02-30T00:00:00Z",
              "world_bank_notice_estimate":{**fact,"deadline":"2027-02-30T00:00:00Z"}}, day),
            ({"world_bank_notice_estimate":None,"public_source_terms":fact}, day),
            ({},date(2027,1,30)),
            ({"id":"OP00452338", "world_bank_notice_estimate":{**fact,"notice_id":"OP00452338"}}, day),
        ):
            with self.subTest(invalid=invalid, now=now):
                verdict = build({"opportunities":[{**wb,**invalid}]}, today=now)["queue"][0]
                self.assertIn("quantity_or_budget", verdict["missing_core_fields"])

    def test_near_complete_official_source_gets_priority(self):
        payload = {
            "opportunities": [
                {
                    "opportunity_id": "near",
                    "buyer_name": "Buyer",
                    "product_name": "Machine",
                    "quantity": "1",
                    "country": "IT",
                    "source_url": "https://example.org/near",
                },
                {
                    "opportunity_id": "far",
                    "product_name": "Machine 2",
                },
            ]
        }

        result = build(payload)

        self.assertEqual(result["queue"][0]["opportunity_id"], "near")
        self.assertEqual(result["queue"][0]["missing_core_fields"], ["deadline"])
        self.assertEqual(result["queue"][0]["next_agent"], "source_terms_agent")


if __name__ == "__main__":
    unittest.main()
