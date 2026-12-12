import unittest
from unittest.mock import patch

from src.global_market_radar import _query, rank_markets


REPORTERS = {276: ("DE", "Germany"), 528: ("NL", "Netherlands")}


class GlobalMarketRadarTests(unittest.TestCase):
    @patch("src.global_market_radar._query")
    def test_rank_and_keep_missing_partner_value_unknown(self, query):
        query.side_effect = [
            ({276: 100, 528: 200}, {}),
            ({276: 80, 528: 0}, {}),
            ({528: 10}, {}),
        ]
        markets = rank_markets("0805", 2024, "M", REPORTERS)["markets"]
        self.assertEqual([r["country_code"] for r in markets], ["NL", "DE"])
        self.assertEqual(markets[0]["turkiye_share_pct"], 5)
        self.assertIsNone(markets[0]["annual_change_pct"])
        self.assertEqual(markets[1]["annual_change_pct"], 25)
        self.assertIsNone(markets[1]["turkiye_trade_usd"])

    @patch("src.global_market_radar._query")
    def test_failed_comparison_retains_world_totals(self, query):
        query.side_effect = [({276: 100}, {}), TimeoutError(), ValueError()]
        product = rank_markets("0805", 2024, "M", REPORTERS)
        self.assertEqual(product["markets"][0]["trade_usd"], 100)
        self.assertEqual(product["evidence"]["previous_year"]["status"], "unavailable")
        self.assertIsNone(product["markets"][0]["turkiye_share_pct"])

    @patch("src.global_market_radar._json")
    def test_excludes_inconsistent_records_and_unmapped_aggregates(self, read):
        row = {
            "cmdCode": "0805", "period": "2024", "flowCode": "M",
            "partnerCode": 0, "partner2Code": 0, "customsCode": "C00", "motCode": 0,
            "reporterCode": 276, "primaryValue": 100,
        }
        read.return_value = {"count": 5, "data": [
            row, dict(row, primaryValue=101), dict(row, reporterCode=528, primaryValue=200),
            dict(row, reporterCode=0), dict(row, reporterCode=528, partnerCode=792),
        ]}
        values, meta = _query("0805", 2024, "M", 0, REPORTERS)
        self.assertEqual(values, {528: 200})
        self.assertEqual(meta["conflicting_economies"], 1)
