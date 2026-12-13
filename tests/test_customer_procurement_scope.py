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

    def test_unverified_and_wrong_form_do_not_inherit_scope(self):
        raw = {"source":"TED","publication-number":"828220-2026","form-type":"result","customer_scope":{"title":"INJECTED"}}
        self.assertNotIn("customer_scope", project_public_opportunity(raw))
        self.assertNotIn("customer_scope", project_public_opportunity({**raw,"source":"WORLD_BANK"}))
        self.assertNotIn("customer_scope", project_public_opportunity({**raw,"publication-number":"0000-2026"}))

    def test_world_bank_scope_uses_product_groups_without_adding_buyer_information(self):
        row={"source":"WORLD_BANK","opportunity_id":"OP00485428","buyer_name":"PRIVATE-BUYER","url":"https://example.invalid"}
        scope=project_public_opportunity(row)["customer_scope"]
        self.assertEqual(scope["item_kind"],"scope_groups")
        self.assertEqual(len(scope["items"]),8)
        self.assertEqual(scope["deadline"],"2027-01-27")
        self.assertIn("Transformatörler",[x["product"] for x in scope["items"]])
        self.assertNotIn("PRIVATE-BUYER",json.dumps(scope))
        self.assertNotIn("customer_scope",project_public_opportunity({**row,"source":"TED"}))

    def test_quantity_requires_explicit_number_and_recognized_units(self):
        for value in ["one", "2 for a buyer", "-1", "0", "3@domain", "1234567891234567"]:
            self.assertIsNone(quantity_fact(value))
        self.assertEqual(quantity_fact("2 EA"), "2 adet")
        self.assertEqual(quantity_fact("1.5", "KGM"), "1.5 kg")
