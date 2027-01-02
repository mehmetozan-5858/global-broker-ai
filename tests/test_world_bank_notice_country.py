import json
import unittest
from unittest.mock import patch

from api.opportunities import _country_code
from src import document_parser
from src.public_opportunity_projection import project_public_opportunity


class WorldBankCountryTests(unittest.TestCase):
    def load(self, header, *, revision="1", changes=None):
        row = {"id":"OP00470001", "source":"WORLD_BANK", "notice_status":"Published",
               "notice_version_no":"1", "submission_deadline_date":"2027-02-11T00:00:00Z",
               "buyer-country":"", "world_bank_project_region":"Eastern and Southern Africa"}
        row.update(changes or {})
        body = "<p>" + header + "</p><p>Technical equipment, quantity and delivery terms are described in the procurement documentation. Contact office: private@example.invalid.</p>"
        payload = {"procnotices":[{**row, "notice_version_no":revision, "notice_text":body}]}
        with patch.object(document_parser, "_download", return_value=(
                json.dumps(payload).encode(), "application/json",
                "https://search.worldbank.org/api/v2/procnotices?qterm=OP00470001")) as fetch:
            self.assertTrue(document_parser._world_bank_notice(row, [], []))
            fetch.assert_called_once()
        return row

    def test_official_procurement_header_is_used_in_country_filter_and_stays_masked(self):
        for header, code in [("País: Moçambique Nome do Projecto: Programa", "MZ"),
                             ("Country: Malawi Name of Project: Fixture", "MW"),
                             ("Pays: Sénégal Nom du projet: Fixture", "SN")]:
            row = self.load(header)
            self.assertEqual(_country_code(row), code)
            public = project_public_opportunity(row)
            self.assertTrue(public["buyer_masked"])
            self.assertEqual(public["country_code"], code)
            self.assertNotIn("private@example", json.dumps(public))

    def test_multicountry_conflict_contact_only_stale_and_known_country(self):
        for header in ("Contacts: Country: Mozambique Office: Fixture",
                       "Country: Eastern and Southern Africa Project Name: Fixture",
                       "Country: Malawi / Mozambique Project Name: Fixture",
                       "Country: Malawi Project Name: A. País: Moçambique Nome do Projecto: B"):
            self.assertEqual(_country_code(self.load(header)), "")
        self.assertEqual(_country_code(self.load("Country: Malawi Project Name: A", revision="2")), "")
        self.assertEqual(_country_code(self.load("Country: Malawi Project Name: A", changes={"buyer-country":"MZ"})), "MZ")
