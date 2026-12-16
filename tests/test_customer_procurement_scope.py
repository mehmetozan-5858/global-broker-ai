import json
import unittest

from src.customer_procurement_scope import _REPROJECTED_IDS, quantity_fact
from src.public_opportunity_projection import project_public_opportunity
from src.ted_source_snapshot import NOTICES


class CustomerProcurementScopeTests(unittest.TestCase):
    def test_eight_verified_scopes_without_buyer_identity_or_links(self):
        total = 0
        for opp_id, number in _REPROJECTED_IDS.items():
            row = {
                "opportunity_id": opp_id, "source": "TED", "form-type": NOTICES[number]["form_type"],
                "publication-number": number, "goods_status": "goods_candidate",
                "buyer_name": "PRIVATE-NAME", "url": "https://example.invalid/private",
                "document_extracted_text": "PRIVATE-TEXT", "public_product_detail": "PRIVATE-TITLE",
                "customer_scope": {"secret": "PRIVATE-INJECTED"},
            }
            view = project_public_opportunity(row)
            text = json.dumps(view, ensure_ascii=False)
            self.assertNotIn("PRIVATE-", text)
            self.assertNotIn(number, text)
            self.assertNotIn("https://", text)
            self.assertEqual(view["customer_scope"], project_public_opportunity(view)["customer_scope"])
            self.assertEqual(view["notice_context"]["research_only"], NOTICES[number]["form_type"] != "competition")
            self.assertTrue(view["buyer_masked"])
            total += len(view["customer_scope"]["items"])
        self.assertEqual(total, 78)

    def test_ostrov_lots_preserve_identity_and_never_emit_buyer_data(self):
        row = {"source": "TED", "opportunity_id": "gb_48d76f699c8d07f7da6add929ed1710b",
               "publication-number": "828133-2026", "form-type": "competition",
               "competition-termination-proc": False, "buyer_name": "PRIVATE-BUYER",
               "url": "https://example.invalid/private",
               "identifier-lot": ["LOT-0001", "LOT-0003", "LOT-0002"],
               "deadline-receipt-tender-date-lot": ["2026-12-29+01:00"] * 3}
        projected = project_public_opportunity(row)
        scope = projected["customer_scope"]
        self.assertEqual(scope, project_public_opportunity(projected)["customer_scope"])
        self.assertEqual([item["lot"] for item in scope["items"]], [1,1,1,2,3,3,3,3,3,3,3])
        self.assertEqual([item["quantity"] for item in scope["items"]][:4], ["1 adet","1 adet","10 adet","2 adet"])
        self.assertIn("3.850.000 CZK", scope["total_estimate"])
        self.assertIn("Lot 2: 480.000 CZK; Lot 3: 2.630.000 CZK", scope["review_note"])
        self.assertIn("10.00", scope["deadline"])
        self.assertNotIn("PRIVATE-BUYER", json.dumps(projected))
        for override in ({"form-type": "result"}, {"competition-termination-proc": True},
                         {"publication-number": "900000-2026"}, {"identifier-lot": ["LOT-0001"]},
                         {"deadline-receipt-tender-date-lot": ["2026-12-31+01:00"] * 3}):
            self.assertNotIn("customer_scope", project_public_opportunity({**row, **override}))

    def test_unverified_and_wrong_form_do_not_inherit_scope(self):
        raw = {"source":"TED","publication-number":"828220-2026","form-type":"result","customer_scope":{"title":"INJECTED"}}
        self.assertNotIn("customer_scope", project_public_opportunity(raw))
        self.assertNotIn("customer_scope", project_public_opportunity({**raw,"source":"WORLD_BANK"}))
        self.assertNotIn("customer_scope", project_public_opportunity({**raw,"publication-number":"0000-2026"}))

    def test_world_bank_scope_uses_reviewed_schedule_without_adding_buyer_information(self):
        row={"source":"WORLD_BANK","opportunity_id":"OP00485428","buyer_name":"PRIVATE-BUYER","url":"https://example.invalid"}
        scope=project_public_opportunity(row)["customer_scope"]
        self.assertEqual(scope["item_kind"],"scope_groups")
        self.assertEqual(len(scope["items"]),12)
        self.assertEqual({item["lot"] for item in scope["items"]}, {1, 2, 3, 4, 5})
        self.assertEqual(sum(len(item["delivery_lines"]) for item in scope["items"]), 81)
        conflicts = [item for item in scope["items"] if "conflict" in item]
        self.assertEqual(len(conflicts), 3)
        self.assertTrue(all("quantity" not in item for item in conflicts))
        self.assertIn("92.015", conflicts[0]["conflict"])
        self.assertIn("63.215", conflicts[0]["conflict"])
        self.assertIn("14.260.000 USD", scope["total_estimate"])
        self.assertEqual(project_public_opportunity(project_public_opportunity(row))["customer_scope"],scope)
        self.assertEqual(scope["deadline"],"27 Ocak 2027, 14.00 (Maputo, UTC+2)")
        self.assertTrue(any("75 kVA" in x["product"] for x in scope["items"]))
        self.assertNotIn("PRIVATE-BUYER",json.dumps(scope))
        self.assertNotIn("customer_scope",project_public_opportunity({**row,"source":"TED"}))

    def test_same_reference_world_bank_award_prevents_stale_call_from_looking_open(self):
        row={"source":"WORLD_BANK","opportunity_id":"OP00452338","submission_deadline_date":"2027-04-30T00:00:00Z",
             "buyer_name":"PRIVATE-BUYER","status":"active","url":"https://example.invalid"}
        view=project_public_opportunity(row)
        self.assertEqual(view["status"],"closed")
        self.assertTrue(view["notice_context"]["research_only"])
        self.assertNotIn("deadline",view)
        self.assertEqual(view["customer_scope"]["basis"],"reviewed_award")
        self.assertEqual(view,project_public_opportunity(view))
        self.assertNotIn("PRIVATE-BUYER",json.dumps(view))
        self.assertNotIn("notice_context",project_public_opportunity({**row,"opportunity_id":"another-record"}))

    def test_quantity_requires_explicit_number_and_recognized_units(self):
        for value in ["one", "2 for a buyer", "-1", "0", "3@domain", "1234567891234567"]:
            self.assertIsNone(quantity_fact(value))
        self.assertEqual(quantity_fact("2 EA"), "2 adet")
        self.assertEqual(quantity_fact("1.5", "KGM"), "1.5 kg")


class ClosedNoticeActionTests(unittest.TestCase):
    def test_matched_award_does_not_call_introduction_rpc(self):
        from io import BytesIO
        from unittest.mock import patch
        from api import introduction

        action = object.__new__(introduction.handler)
        raw = b'{"opportunity_id":"OP00452338"}'
        action.rfile = BytesIO(raw)
        action.headers = {"Authorization": "Bearer isolated-fixture", "Content-Length": str(len(raw))}
        with patch.object(action, "_json") as response, patch.object(introduction, "_rpc") as rpc:
            action.do_POST()
            response.assert_called_once_with(409, {"status": "OPPORTUNITY_CLOSED"})
            rpc.assert_not_called()

    def test_malawi_public_notice_keeps_known_quantities_and_missing_conditions_separate(self):
        row = {"source": "WORLD_BANK", "opportunity_id": "OP00484178",
               "notice_status": "Published", "notice_version_no": "1",
               "submission_deadline_date": "2027-01-18T00:00:00Z",
               "buyer_name": "PRIVATE-NAME", "url": "https://example.invalid",
               "notice_text": "PRIVATE-RAW"}
        view = project_public_opportunity(row)
        scope = view["customer_scope"]
        self.assertEqual(scope["basis"], "reviewed_notice_table")
        self.assertEqual(len(scope["items"]), 17)
        self.assertEqual([item["lot"] for item in scope["items"]], [1]*4+[2]*13)
        self.assertEqual(scope["items"][15]["quantity"], "27.500 adet")
        self.assertNotIn("delivery_window", scope["items"][0])
        self.assertEqual(scope["items"][1]["delivery_window"], "10–12 hafta")
        self.assertIn("1.000.000 USD", scope["total_estimate"])
        self.assertNotIn("https://", json.dumps(view))
        self.assertNotIn("PRIVATE-", json.dumps(view))
        self.assertEqual(scope, project_public_opportunity(view)["customer_scope"])
        for changed in ({"notice_version_no": "2"}, {"notice_status": "Canceled"},
                        {"submission_deadline_date": "2027-01-20T00:00:00Z"}):
            stale = project_public_opportunity({**row, **changed})
            self.assertNotIn("customer_scope", stale)
            self.assertNotIn("customer_scope", project_public_opportunity(stale))

    def test_eswatini_reading_sets_do_not_invent_quantity_or_leak_raw_notice(self):
        row = {"source": "WORLD_BANK", "opportunity_id": "OP00487381",
               "notice_status": "Published", "notice_version_no": "1",
               "submission_deadline_date": "2027-01-29T00:00:00Z",
               "notice_text": "PRIVATE PAYMENT DETAILS", "contact_email": "private@example.invalid"}
        view = project_public_opportunity(row)
        scope = view["customer_scope"]
        self.assertEqual(scope["basis"], "reviewed_notice")
        self.assertIn("553.155 USD", scope["total_estimate"])
        self.assertIn("09.00", scope["deadline"])
        self.assertIn("200.000 SZL", scope["submission"])
        self.assertNotIn("quantity", scope["items"][0])
        self.assertNotIn("lot", scope["items"][0])
        self.assertNotIn("PRIVATE PAYMENT DETAILS", json.dumps(view))
        self.assertNotIn("private@example", json.dumps(view))
        self.assertEqual(project_public_opportunity(view)["customer_scope"], scope)
        for changed in ({"notice_version_no": "2"}, {"notice_status": "Canceled"},
                        {"submission_deadline_date": "2027-01-30T00:00:00Z"}):
            self.assertNotIn("customer_scope", project_public_opportunity({**row, **changed}))

    def test_slovenia_scope_accepts_only_reviewed_current_lots_without_guessing(self):
        row = {"source": "TED", "opportunity_id": "gb_c477aeda79d702cd03a9c724c40441a7",
               "publication-number": "868439-2026", "form-type": "competition",
               "procedure-identifier": "946b803a-91eb-4bed-8d9b-92a45263fe26",
               "competition-termination-proc": False, "buyer_name": "PRIVATE-BUYER",
               "identifier-lot": [f"LOT-{i:04d}" for i in range(1, 9)],
               "deadline-receipt-tender-date-lot": ["2027-01-06+01:00"] * 8}
        view = project_public_opportunity(row)
        scope = view["customer_scope"]
        self.assertEqual(scope, project_public_opportunity(view)["customer_scope"])
        self.assertEqual([x["lot"] for x in scope["items"]], list(range(1, 9)))
        self.assertFalse(any("quantity" in x or "estimate" in x for x in scope["items"]))
        self.assertNotIn("PRIVATE-BUYER", json.dumps(view))
        for changed in ({"publication-number": "831939-2026"}, {"competition-termination-proc": True},
                        {"procedure-identifier": "unrelated"}, {"identifier-lot": ["LOT-0001"]},
                        {"deadline-receipt-tender-date-lot": ["2027-01-07+01:00"] * 8}):
            self.assertNotIn("customer_scope", project_public_opportunity({**row, **changed}))
