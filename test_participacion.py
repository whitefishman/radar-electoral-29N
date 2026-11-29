import unittest
from participacion import records, public_turnout, api_records, pct

class TurnoutTests(unittest.TestCase):
    def test_api_during_embargo(self):
        doc={'official':True,'seq':8,'scope':{'type':'es','code':'00'},'results':[],'turnout':{'advance_1_pct':42.35,'advance_2_pct':None,'ref':{'election':'congreso-2023-07','advance_1_pct':40.47}}}
        self.assertEqual(api_records(doc,'00',8),[{'scope':'00','hour':'14:00','pct':42.35,'ref':40.47}])
        self.assertFalse(api_records(doc,'00',9))
    def test_public_no_results_required(self):
        raw={'disponible':False,'embargo':True,'participacion':{'advance_1_pct':40},'provincias':{'36':{'participacion':{'advance_1_pct':44}}}}
        self.assertEqual({x['scope'] for x in public_turnout(raw)},{'00','36'})
    def test_no_invented_comparison(self):
        self.assertIsNone(records('00',{'advance_1_pct':40,'ref':{'advance_1_pct':30}})[0]['ref'])
        self.assertIsNone(records('00',{'advance_1_pct':40,'basis':'resident','ref':{'election':'2023','advance_1_pct':30,'basis':'census'}})[0]['ref'])
    def test_no_scrutiny_or_test_data(self):
        self.assertFalse(public_turnout({'counted':{'pct':20},'pct':20}))
        self.assertFalse(public_turnout({'official':False,'turnout':{'advance_1_pct':40}}))
        self.assertFalse(public_turnout({'disponible':False}))
    def test_public_avances_observed_schema(self):
        raw={'disponible':True,'tipo':'provisional','avances':[{'hora':'14:00','participacion':45.73},{'hora':'18:00','participacion':68.15},{'hora':'21:00','participacion':90}]}
        self.assertEqual(public_turnout(raw),[{'scope':'00','hour':'14:00','pct':45.73,'ref':None},{'scope':'00','hour':'18:00','pct':68.15,'ref':None}])
    def test_percent_validation(self):
        for v in (None,True,-1,101,'nan','inf',{}): self.assertIsNone(pct(v))
        self.assertEqual(pct('42,35 %'),42.35)
if __name__=='__main__': unittest.main()
