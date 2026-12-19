import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from api import opportunities
from src.public_opportunity_projection import project_public_feed


class CustomerFeedAPIRoundtripTests(unittest.TestCase):
    def rows(self):
        return [{'id':'fixture-one','product_name':'Industrial pump','country_code':'DE','country_name':'Germany',
                 'source':'WORLD_BANK','quantity':'25 units','buyer_name':'Private Fixture Buyer',
                 'export_goods_review':{'status':'goods_candidate'},'sector_id':'machinery',
                 'source_lot_selection_required':True,
                 'data_completion':{'missing_fields':['lot_selection','quantity_or_budget']},
                 'document_extracted_text':'Private document and fixture@example.invalid',
                 'document_extraction':{'parsed_count':1,'attempts':[{'status':'parsed','format':'world_bank_notice_json'}]}},
                {'id':'fixture-two','product_name':'Auto parts','country_code':'FR','country_name':'France',
                 'source':'Official portal','sector_id':'automotive','export_goods_review':{'status':'goods_candidate'}}]

    def request(self, rows, sectors=None, countries=None, all_sectors=False, active=True, token=True):
        captured = []
        handler = object.__new__(opportunities.handler)
        handler.headers = {'Authorization':'Bearer synthetic-fixture'} if token else {}
        handler._json = lambda status, payload: captured.append((status, payload))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'feed.json'; path.write_text(json.dumps({'opportunities':rows}))
            identity = ({'id':'fixture-user'}, {'active':active,'all_sectors':all_sectors,'plan_id':'fixture'},
                        {'selected_sectors':sectors or [],'selected_countries':countries or []})
            with patch.object(opportunities, '_identity_and_access', return_value=identity), patch.object(opportunities, '_data_path', return_value=path):
                handler.do_GET()
        return captured[0]

    def test_masked_snapshot_reaches_authorized_customer_with_scope_and_privacy(self):
        rows = project_public_feed({'opportunities':self.rows()})['opportunities']
        status, body = self.request(rows, ['machinery'], ['DE'])
        self.assertEqual(status, 200); self.assertEqual(body['count'], 1)
        row = body['opportunities'][0]
        self.assertEqual(row['goods_status'], 'goods_candidate')
        self.assertEqual(row['source_text_status'], 'official_notice_read')
        self.assertTrue(row['lot_selection_required'])
        self.assertNotIn('approx_quantity', row)
        self.assertNotIn('Private Fixture Buyer', json.dumps(body))
        self.assertNotIn('fixture@example', json.dumps(body))

    def test_ted_lot_dates_roundtrip_without_associating_parallel_arrays(self):
        field = 'deadline-receipt-tender-date-lot'
        raw = {'id':'ted-fixture', 'source':'TED','form-type':'competition',
               'ted_lot_count':2,'ted_lot_selection_required':True,
               'sector_id':'medical','export_goods_review':{'status':'goods_candidate'},
               'buyer_name':'Private Fixture Buyer','deadline':'2027-02-01'}
        for values, deadline, earliest in (
            (['2027-01-22+01:00','2027-01-21+01:00'],None,'2027-01-21'),
            (['2027-01-22+01:00','2027-01-22+01:00'],'2027-01-22',None),
            (['2027-01-22+01:00'],None,None),
            (['2027-01-22+01:00','2027-02-29+01:00'],None,None),
            (['2027-01-22+01:00','2027-01-22+14:10'],None,None),
            (['2027-01-22+01:00',None],None,None),
            ('2027-01-22+01:00 2027-01-21+01:00',None,None),
        ):
            row = {**raw,field:values}
            projected = project_public_feed({'opportunities':[row]})['opportunities']
            for batch in ([row],projected):
                status, body = self.request(batch, ['medical'])
                self.assertEqual(status,200)
                view = body['opportunities'][0]
                self.assertEqual((view.get('deadline'),view.get('ted_earliest_lot_date')),
                                 (deadline,earliest))
                self.assertTrue(view['buyer_masked'])
                self.assertNotIn(field,view)
                self.assertNotIn('Private Fixture Buyer',json.dumps(view))
        row = {**raw,'form-type':'result',field:['2027-01-22','2027-01-21']}
        view = self.request([row],['medical'])[1]['opportunities'][0]
        self.assertTrue(view['notice_context']['research_only'])
        self.assertNotIn('deadline',view)
        self.assertNotIn('ted_earliest_lot_date',view)

    def test_sector_and_country_restrictions_still_apply_to_masked_snapshot(self):
        rows = project_public_feed({'opportunities':self.rows()})['opportunities']
        for sectors, countries in [(['medical'], []), (['machinery'], ['FR']), ([], [])]:
            self.assertEqual(self.request(rows, sectors, countries)[1]['count'], 0)
        self.assertEqual(self.request(rows, all_sectors=True)[1]['count'], 2)

    def test_auth_and_active_plan_are_still_required(self):
        rows = project_public_feed({'opportunities':self.rows()})['opportunities']
        self.assertEqual(self.request(rows, all_sectors=True, token=False)[0], 401)
        self.assertEqual(self.request(rows, all_sectors=True, active=False)[0], 403)

    def test_raw_goods_are_supported_but_unknown_and_conflicting_service_rows_are_rejected(self):
        raw = self.rows()
        unknown = {'goods_status':'approved','sector_id':'machinery'}
        service = {'goods_status':'goods_candidate','export_goods_review':{'status':'service_candidate'},'sector_id':'machinery'}
        self.assertEqual(self.request(raw + [unknown, service], all_sectors=True)[1]['count'], 2)

    def test_official_source_country_and_sector_examples_do_not_expand_entitlement(self):
        power = {'id':'OP00485428', 'source':'WORLD_BANK', 'buyer-country':'Mozambique',
                 'country_code':'', 'categories':['electrical_electronics'], 'sector_id':'furniture',
                 'export_goods_review':{'status':'goods_candidate'},
                 'field_evidence':{'product':{'value':'Supply of Various Electrical Materials for Distribution Networks: Cables; Wooden Poles',
                                              'status':'source_backed','inferred':False}}}
        med = {'id':'828133-2026', 'source':'TED', 'buyer-country':'CZE',
               'country_code':'', 'categories':['medical'], 'sector_id':'medical',
               'export_goods_review':{'status':'goods_candidate'}}
        self.assertEqual([r['country_code'] for r in self.request([power,med], ['electronics'], ['MZ'])[1]['opportunities']], ['MZ'])
        self.assertEqual([r['country_code'] for r in self.request([power,med], ['medical'], ['CZ'])[1]['opportunities']], ['CZ'])
        self.assertEqual(self.request([power,med], ['furniture'], ['MZ'])[1]['count'], 0)
        self.assertEqual(self.request([power,med], ['electronics'], ['CZ'])[1]['count'], 0)
        self.assertEqual(self.request([power,med], ['electronics'], ['MZ'], active=False)[0], 403)
        self.assertEqual(self.request([{**power,'buyer-country':'unknown'}], ['electronics'], ['MZ'])[1]['count'], 0)
        product = {**power['field_evidence']['product'], 'inferred':True}
        self.assertEqual(self.request([{**power,'field_evidence':{'product':product}}], ['electronics'], ['MZ'])[1]['count'], 0)

    def test_preference_failure_is_not_a_successful_empty_feed(self):
        rows = [
            {'id': 'mz-electronics', 'source': 'WORLD_BANK', 'sector_id': 'electronics',
             'buyer-country': 'Mozambique', 'goods_status': 'goods_candidate'},
            {'id': 'tz-electronics', 'source': 'WORLD_BANK', 'sector_id': 'electronics',
             'buyer-country': 'Tanzania', 'goods_status': 'goods_candidate'},
        ]

        def request(preferences, all_sectors=False):
            handler = object.__new__(opportunities.handler)
            handler.headers = {'Authorization': 'Bearer synthetic-fixture'}
            captured = []
            handler._json = lambda status, payload: captured.append((status, payload))

            def upstream(path, token):
                self.assertEqual(token, 'synthetic-fixture')
                if path == '/auth/v1/user':
                    return {'id': 'fixture-user'}
                if path.startswith('/rest/v1/customer_entitlements?'):
                    return [{'active': True, 'all_sectors': all_sectors}]
                self.assertTrue(path.startswith('/rest/v1/customer_preferences?'))
                return preferences

            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'feed.json'
                path.write_text(json.dumps({'opportunities': rows}))
                with patch.object(opportunities, '_supabase_json', side_effect=upstream), patch.object(opportunities, '_data_path', return_value=path):
                    handler.do_GET()
            return captured[0]

        for unavailable in (None, {'message': 'upstream details must not leak'}, [None],
                            [{}], [{'selected_sectors': ['electronics'], 'selected_countries': 'MZ'}]):
            for all_sectors in (False, True):
                self.assertEqual(request(unavailable, all_sectors),
                                 (503, {'status': 'CUSTOMER_PREFERENCES_UNAVAILABLE'}))
        for pref, count in (([], 0),
                            ([{'selected_sectors': [], 'selected_countries': []}], 0),
                            ([{'selected_sectors': ['electronics'], 'selected_countries': []}], 2),
                            ([{'selected_sectors': ['electronics'], 'selected_countries': ['MZ']}], 1),
                            ([{'selected_sectors': ['electronics'], 'selected_countries': ['US']}], 0)):
            status, body = request(pref)
            self.assertEqual((status, body['count']), (200, count))
        self.assertEqual(request([], all_sectors=True)[1]['count'], 2)


    def test_malawi_source_review_and_electronics_filter_apply_to_exact_masked_row(self):
        row = {"source":"WORLD_BANK","opportunity_id":"OP00484178","buyer-country":"Malawi",
               "notice_status":"Published","sector_id":"other","buyer_masked":True,
               "submission_deadline_date":"2027-01-18T00:00:00Z",
               "field_evidence":{"product":{"value":"Procurement of Meteorological equipment",
                                             "status":"source_backed","inferred":False}},
               "export_goods_review":{"status":"goods_candidate"}}
        view = self.request([row], ["electronics"], ["MW"])[1]["opportunities"]
        self.assertEqual(len(view), 1)
        self.assertEqual(view[0]["sector_id"], "electronics")
        self.assertEqual(len(view[0]["customer_scope"]["items"]), 17)
        self.assertEqual(self.request([row], ["electronics"], ["MZ"])[1]["count"], 0)
        self.assertEqual(self.request([row], ["machinery"], ["MW"])[1]["count"], 0)
        self.assertEqual(self.request([{**row,"notice_version_no":"2"}], ["electronics"], ["MW"])[1]["count"], 0)

    def test_malawi_transformer_table_and_missing_country_reach_customer(self):
        row = {"id": "OP00487869", "source": "WORLD_BANK", "project_id": "P502464",
               "notice_status": "Published", "noticedate": "16-Dec-2026",
               "submission_deadline_date": "2027-01-18T00:00:00Z",
               "buyer-country": "", "country_code": "", "sector_id": "electronics",
               "export_goods_review": {"status": "goods_candidate"}, "buyer_masked": True,
               "contact_email": "private@example.invalid"}
        status, body = self.request([row], ["electronics"], ["MW"])
        self.assertEqual((status, body["count"]), (200, 1))
        projected = body["opportunities"][0]
        self.assertEqual(projected["country_code"], "MW")
        self.assertTrue(projected["buyer_masked"])
        scope = projected["customer_scope"]
        self.assertEqual([item["index"] for item in scope["items"]], [1, 2, 3, 5, 6, 7])
        self.assertEqual([item["quantity"] for item in scope["items"]],
                         ["59 adet", "140 adet", "151 adet", "15 adet", "43 adet", "42 adet"])
        self.assertIn("450 ünite", scope["scope_summary"])
        self.assertIn("10.00", scope["deadline"])
        self.assertTrue(all(item["delivery_window"] == "180 gün" for item in scope["items"]))
        self.assertNotIn("total_estimate", scope)
        self.assertNotIn("private@example", json.dumps(body))
        self.assertEqual(self.request([row], ["electronics"], ["MZ"])[1]["count"], 0)
        self.assertEqual(self.request([row], ["furniture"], ["MW"])[1]["count"], 0)
        for change in ({"notice_status": "Canceled"}, {"project_id": "P000001"},
                       {"noticedate": "17-Dec-2026"}, {"buyer-country": "Mozambique"},
                       {"notice_version_no": "2"}, {"bid_reference_no": "different"},
                       {"submission_deadline_date": "2027-01-19T00:00:00Z"}):
            changed = {**row, **change}
            self.assertEqual(self.request([changed], ["electronics"], ["MW"])[1]["count"], 0)
            unfiltered = self.request([changed], ["electronics"])[1]["opportunities"][0]
            self.assertNotIn("customer_scope", unfiltered)

    def test_eswatini_desktops_enter_electronics_only_with_reviewed_evidence(self):
        row = {'source': 'WORLD_BANK', 'opportunity_id': 'OP00487375',
               'buyer-country': 'Eswatini', 'sector_id': 'furniture',
               'goods_status': 'goods_candidate', 'notice_status': 'Published',
               'notice_version_no': '1', 'submission_deadline_date': '2027-01-29T00:00:00Z',
               'field_evidence': {'product': {'value': 'Supply and Delivery of Desktop Computers',
                                              'status': 'source_backed', 'inferred': False}},
               'contact_email': 'private@example.invalid'}
        status, body = self.request([row], ['electronics'], ['SZ'])
        self.assertEqual((status, body['count']), (200, 1))
        scope = body['opportunities'][0]['customer_scope']
        self.assertEqual(scope['items'][0]['quantity'], '160 adet')
        self.assertIn('29 Ocak 2027, 09.00', scope['deadline'])
        self.assertIn('275.000 USD', scope['total_estimate'])
        self.assertNotIn('private@example', json.dumps(body))
        for revised in ({'notice_version_no': '2'}, {'notice_status': 'Canceled'},
                        {'submission_deadline_date': '2027-01-30T00:00:00Z'}):
            self.assertEqual(self.request([{**row, **revised}], ['electronics'], ['SZ'])[1]['count'], 0)

    def test_india_centers_are_not_computer_quantity(self):
        row = {"source":"WORLD_BANK", "opportunity_id":"OP00487571",
               "buyer-country":"India", "sector_id":"other", "goods_status":"goods_candidate",
               "notice_status":"Published", "notice_version_no":"1",
               "submission_deadline_date":"2027-01-18T00:00:00Z",
               "field_evidence":{"product":{"value":"Purchase of Computers for 36 Sub Division OSC in 15 Districts",
                                            "status":"source_backed","inferred":False}},
               "contact_email":"private@example.invalid"}
        status, body = self.request([row], ["electronics"], ["IN"])
        self.assertEqual((status,body["count"]), (200,1))
        scope = body["opportunities"][0]["customer_scope"]
        self.assertIn("36 hizmet merkezi", scope["scope_summary"])
        self.assertNotIn("quantity", scope["items"][0])
        self.assertIn("18 Ocak 2027, 16.00", scope["deadline"])
        self.assertIn("270.000 USD", scope["total_estimate"])
        self.assertNotIn("private@example", json.dumps(body))
        for change in ({"notice_status":"Canceled"}, {"notice_version_no":"2"},
                       {"submission_deadline_date":"2027-01-20T00:00:00Z"},
                       {"opportunity_id":"OP00487572"}):
            self.assertEqual(self.request([{**row,**change}],["electronics"],["IN"])[1]["count"], 0)

    def test_slovenia_cleaning_products_use_existing_chemicals_entitlement(self):
        row = {"source":"TED", "opportunity_id":"gb_c477aeda79d702cd03a9c724c40441a7",
               "publication-number":"868439-2026", "buyer-country":"SVN", "sector_id":"furniture",
               "goods_status":"goods_candidate", "form-type":"competition",
               "procedure-identifier":"946b803a-91eb-4bed-8d9b-92a45263fe26",
               "competition-termination-proc":False, "classification-cpv":["39830000"]*9,
               "identifier-lot":[f"LOT-{i:04d}" for i in range(1, 9)],
               "deadline-receipt-tender-date-lot":["2027-01-06+01:00"]*8}
        status, payload = self.request([row], ["chemicals"], ["SI"])
        self.assertEqual((status, payload["count"]), (200, 1))
        projected = payload["opportunities"][0]
        self.assertTrue(projected["buyer_masked"])
        self.assertEqual(len(projected["customer_scope"]["items"]), 8)
        self.assertEqual(self.request([row], ["furniture"], ["SI"])[1]["count"], 0)
        for change in ({"classification-cpv":["39100000"]}, {"classification-cpv":["39830000","39100000"]},
                       {"publication-number":"831939-2026"}, {"competition-termination-proc":True},
                       {"procedure-identifier":"wrong"}):
            self.assertEqual(self.request([{**row, **change}], ["chemicals"], ["SI"])[1]["count"], 0)
