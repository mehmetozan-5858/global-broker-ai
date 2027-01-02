import json
import unittest
from unittest.mock import patch

from src.broker import normalize_world_bank
from src.public_opportunity_projection import project_public_opportunity


def fixture(**change):
    return {
        "id": "OP12345678", "notice_version_no": "3",
        "notice_type": "Invitation for Bids", "notice_status": "Published",
        "project_ctry_name": "Eswatini", "submission_deadline_date": "2027-01-29T00:00:00Z",
        "bid_description": "Supply of school printing paper",
        "bid_estimate_amount": "637331.50", "bid_currency_code": "USD",
        "contact_organization": "Fixture restricted buyer",
        "contact_email": "secret@example.invalid",
        **change,
    }


class WorldBankPublicFactsTest(unittest.TestCase):
    def setUp(self):
        translation = patch("src.broker.auto_translate_tr", return_value=None)
        translation.start()
        self.addCleanup(translation.stop)

    def test_estimate_automatically_uses_provider_fields_for_unknown_notice(self):
        row = normalize_world_bank(fixture())
        self.assertNotIn("bid_estimate_amount", row)
        self.assertNotIn("bid_currency_code", row)
        policy_scrub = {k:v for k,v in row.items() if not k.startswith("contact")}
        out = project_public_opportunity(policy_scrub)
        self.assertEqual(out["estimated_budget"], "637331.50")
        self.assertEqual(out["budget_currency"], "USD")
        self.assertNotIn("world_bank_notice_estimate", out)
        self.assertNotIn("contact_email", out)
        self.assertNotIn("Fixture restricted buyer", json.dumps(out))

    def test_award_cancelled_or_bad_amounts_cannot_become_active_estimates(self):
        for changed in (
            {"notice_type": "Contract Award"}, {"notice_status": "Cancelled"},
            {"notice_version_no": None}, {"id": "OPspoof"}, {"bid_currency_code": "XXX"},
            {"bid_currency_code": "USD<script>"}, {"bid_estimate_amount": "-1"},
            {"bid_estimate_amount": "0"}, {"bid_estimate_amount": "NaN"},
            {"bid_estimate_amount": "Pay 10,000"}, {"bid_estimate_amount": True},
        ):
            with self.subTest(changed=changed):
                self.assertNotIn("estimated_budget", project_public_opportunity(normalize_world_bank(fixture(**changed))))

    def test_mismatched_revision_extra_fields_and_lot_ambiguity_stay_hidden(self):
        row = normalize_world_bank(fixture())
        legacy = {"kind": "notice_estimate", "estimated_budget": "999", "budget_currency": "USD"}
        for modified in (
            {**row, "notice_version_no": "4", "public_source_terms": legacy},
            {**row, "id": "OP11223344", "public_source_terms": legacy},
            {**row, "world_bank_notice_estimate": {**row["world_bank_notice_estimate"], "extra": "secret"}},
            {**row, "source_lot_selection_required": True},
        ):
            self.assertNotIn("estimated_budget", project_public_opportunity(modified))
