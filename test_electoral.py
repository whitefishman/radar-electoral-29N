import unittest
from electoral import allocate,margins,PROVINCES
from fuentes import public_snapshot,api_province,demo
class Tests(unittest.TestCase):
    def test_seats(self): self.assertEqual(sum(s for _,s in PROVINCES.values()),350)
    def test_dhondt(self): self.assertEqual(allocate({'A':40000,'B':35000,'C':19000,'D':5000},7,1000)[0],{'A':3,'B':3,'C':1})
    def test_blank_threshold(self): self.assertNotIn('B',allocate({'A':970,'B':30},38,1)[0])
    def test_tie(self): self.assertTrue(allocate({'A':10,'B':10},1)[2]); self.assertEqual(allocate({'A':20,'B':10},2)[0],{'A':2})
    def test_margin(self):
        v={'A':40000,'B':35000,'C':19000,'D':5000}; base=allocate(v,7,1000)[0]
        for r in margins(v,7,1000):
            p=r['aspira']; x=r['votos']; a=allocate({**v,p:v[p]+x},7,1000)[0]
            self.assertGreater(a.get(p,0),base.get(p,0)); a,t,tie=allocate({**v,p:v[p]+x-1},7,1000)
            self.assertTrue(a.get(p,0)<=base.get(p,0) or tie)
    def test_public(self):
        import json
        with open('ejemplo.json') as f: r,e,_=public_snapshot(json.load(f))
        self.assertEqual(len(r),1); self.assertFalse(e)
        self.assertEqual(public_snapshot({'disponible':False})[0],[])
    def test_api(self):
        r=api_province({'scope':{'code':'36'},'results':[{'acronym':'A','votes':60},{'acronym':'B','votes':40}],'totals':{'blank':0,'valid':100},'counted':{'pct':50}},'36'); self.assertEqual(r['seats'],7)
    def test_demo(self): self.assertEqual(len(demo()),52)
if __name__=='__main__': unittest.main()
