import unittest
from src.procurement_brief import build_procurement_brief
from src.broker import demand_summary_tr
from src.ted_source_snapshot import NOTICES


class ProcurementBriefTests(unittest.TestCase):
    def test_reviewed_exact_notice_has_33_source_matched_lots(self):
        row = {"source":"TED","publication-number":"828220-2026","form-type":"competition","title_tr":"Makine / ekipman alımı"}
        out = build_procurement_brief(row)
        self.assertIn("Weilheim", out["title"])
        self.assertEqual(len(out["lots"]), 33)
        self.assertIn("MIG/MAG", out["lots"][15]["product"])
        self.assertEqual(out["lots"][15]["id"], "LOT-0016")
        self.assertNotIn("quantity", out["lots"][15])
        self.assertIn("23:59", out["deadline"])
        self.assertNotIn("budget", build_procurement_brief({**row, "form-type":"result"}))
        self.assertNotIn("budget", build_procurement_brief({**row, "publication-number":"828221-2026"}))
        self.assertNotIn("procurement_brief", row)

    def test_public_xml_snapshot_is_bound_to_notice_type_and_does_not_change_gates(self):
        number, fact = next((n,f) for n,f in NOTICES.items() if f["form_type"]=="result")
        row = {"source":"TED","publication-number":number,"form-type":"result","notice_context":{"research_only":True}}
        brief = build_procurement_brief(row)
        self.assertEqual(brief["source_url"], f"https://ted.europa.eu/en/notice/{number}/xml")
        self.assertTrue(brief["lots"])
        self.assertTrue(row["notice_context"]["research_only"])
        self.assertNotIn("source_url", build_procurement_brief({**row,"form-type":"competition"}))
        self.assertNotIn("source_url", build_procurement_brief({**row,"source":"WORLD_BANK"}))

    def test_cpv_only_text_does_not_hide_the_original_source(self):
        row = {"title_tr":"Makine / ekipman alımı","title_original":"Workshop benches for training","demand_summary_tr":"Makine / ekipman alımı. Kategori / ürün grubu: "+"43800000 "*30,"classification-cpv":[43800000]*30,"description-lot":{"deu":["Weiche Spannbacken","Montagewerkbank"]}}
        out = build_procurement_brief(row)
        self.assertEqual(out["title"], "Workshop benches for training")
        self.assertEqual(out["source_details"], ["Weiche Spannbacken","Montagewerkbank"])
        self.assertNotIn("43800000", str(out))
        self.assertNotIn("43800000", demand_summary_tr(row))

    def test_lot_facts_remain_attached_to_their_own_lot(self):
        row = {"ted_lots":[{"lot_id":"LOT-1","fields":{"product":{"value":"lathe"},"quantity":{"value":"2","unit":"EA"}}},{"lot_id":"LOT-2","fields":{"product":{"value":"press"}}}]}
        out = build_procurement_brief(row)
        self.assertEqual(out["lots"][0]["quantity"], "2 EA")
        self.assertNotIn("quantity", out["lots"][1])
