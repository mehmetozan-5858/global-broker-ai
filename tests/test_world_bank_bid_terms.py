import unittest

from src.world_bank_bid_terms import extract


class WorldBankBidTermsTests(unittest.TestCase):
    def test_notice_closing_submittal_and_security_are_separate(self):
        notice = (
            "Sealed bids are invited. Delivery period: 180 days. "
            "A complete set of bidding documents costs MWK 20,000. Contact: buyer@example.invalid. "
            "Bids must be delivered to the address at 9 (b) below on or before 10.00 hours on 18 January 2027. "
            "Electronic Bidding Will Not be permitted. Bids will be publicly opened at 10:30 hours. "
            "All Bids MUST be accompanied by a Bid Securing Declaration."
        )
        self.assertEqual(extract(notice), {"bid_submission_mode":"physical_only",
                                         "bid_security_type":"declaration_required",
                                         "bid_closing_time_local":"10:00"})

    def test_ambiguity_suppresses_each_conflicting_fact(self):
        notice = (
            "Sealed bids are invited. Electronic bidding is not permitted. Electronic submission is accepted. "
            "Bids must be accompanied by a bid-securing declaration. Bid-securing declaration is not required. "
            "Bids must be submitted on or before 10:00 on 18 January 2027. "
            "Quotations must be submitted on or before 13:30 on 18 January 2027."
        )
        self.assertEqual(extract(notice), {})

    def test_goods_delivery_opening_and_document_fee_are_not_bid_terms(self):
        self.assertEqual(extract(
            "Goods must be delivered on or before 10:00 on 18 January 2027. "
            "Bids will be opened on or before 09:00 on 10 January 2027. "
            "Electronic bidding is not permitted. Bidding documents cost MWK 20,000. "
            "Templates include a Bid Securing Declaration."
        ), {})

    def test_repeated_consistent_closing_time_is_still_unique(self):
        clause = "Bids must be submitted on or before 9.15 hours on 18 January 2027."
        self.assertEqual(extract(f"{clause} {clause}"), {"bid_closing_time_local":"09:15"})

    def test_same_time_but_different_dates_is_not_single_closing(self):
        self.assertEqual(extract("Bids must be submitted on or before 9.15 hours on 18 January 2027. "
                                 "Bids must be submitted on or before 9.15 hours on 19 January 2027."), {})

    def test_exact_revision_gate_and_safe_enums(self):
        from src.world_bank_bid_terms import annotate, customer_safe_terms
        row = dict(id="OP00487869", source="WORLD_BANK", notice_status="Published",
                   notice_type="Invitation for Bids", project_ctry_name="Malawi", notice_version_no="2", submission_deadline_date="2027-01-18T00:00:00Z")
        terms = "Bids must be submitted on or before 9.15 hours on 18 January 2027."
        annotate(row, dict(row), terms)
        self.assertEqual(row["source_world_bank_bid_terms"]["terms"], {"bid_closing_time_local":"09:15"})
        annotate(row, dict(row), terms.replace("18 January", "17 January"))
        self.assertNotIn("source_world_bank_bid_terms", row)
        for mutation in (dict(notice_version_no="1"), dict(notice_status="Canceled"), dict(id="OP00487868"),
                         dict(submission_deadline_date="2027-01-19T00:00:00Z")):
            annotate(row, {**row, **mutation}, terms)
            self.assertNotIn("source_world_bank_bid_terms", row)
        self.assertEqual(customer_safe_terms({"bid_closing_time_local":"25:99", "bid_security_type":"secret@example.invalid",
                                              "fee":"don’t copy", "bid_submission_mode":"physical_only"}),
                         {"bid_submission_mode":"physical_only"})

    def test_two_unseen_printing_notices_keep_fee_and_guarantee_separate(self):
        for seq, money in enumerate((("1,500", "200,000", "One Thousand, Five Hundred", "Two Hundred Thousand"), ("1,000", "150,000", "One Thousand", "One Hundred and Fifty Thousand")), 1):
            fee, guarantee, fee_words, guarantee_words = money
            text = (
                "Sealed Tenders are invited. Tender documents are available upon payment "
                f"of a non-refundable fee of E{fee}.00 ({fee_words} Emalangeni Only). Tenders must be delivered to the address "
                "at 6(c) at or before 09:00am on Friday, 29 January 2027. "
                "All Tenders must be accompanied by a Tender security (in a Form of a BANK GUARANTEE) "
                f"of E {guarantee}.00 ({guarantee_words} Emalangeni Only). Tenders will be opened at 09:10 am. Tender Box. "
                "Contact buyer@example.invalid. Products are shipped within 60 days."
            )
            row = dict(id=f"OP1234567{seq}", source="WORLD_BANK", notice_status="Published",
                       notice_type="Invitation for Bids", project_ctry_name="Eswatini",
                       notice_version_no="2", submission_deadline_date="2027-01-29T00:00:00Z")
            from src.world_bank_bid_terms import annotate, customer_bid_terms
            from src.public_opportunity_projection import project_public_opportunity
            annotate(row, dict(row), text)
            public = project_public_opportunity(row)["world_bank_bid_terms"]
            self.assertEqual(public, dict(bid_submission_mode="physical_submission_stated",
                                          bid_security_type="bank_guarantee_required",
                                          bid_closing_time_local="09:00", document_fee_szl=fee.replace(",", ""),
                                          bid_security_szl=guarantee.replace(",", "")))
            for mutation in (dict(notice_version_no="3"), dict(notice_type="Contract Award"),
                             dict(submission_deadline_date="2027-02-01T00:00:00Z")):
                self.assertNotIn("world_bank_bid_terms", project_public_opportunity({**row, **mutation}))
            self.assertNotIn("document_fee_szl", customer_bid_terms({**row, "project_ctry_name": "Malawi"}))

    def test_source_word_number_disagreement_is_reported_without_amount(self):
        notice = ("Tender documents may be purchased upon payment of a non-refundable "
                  "fee of E100.00 (One Thousand, Emalangeni Only).")
        self.assertEqual(extract(notice, country="Eswatini"), {"document_fee_conflict": True})
        self.assertEqual(extract(notice, country="Malawi"), {})
