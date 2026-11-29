import unittest
from bloques import *
from fuentes import make_province, demo

def province(votes,pct=99,code='52',official=None):
    return make_province(code,[{'party':p,'votes':v,'seats':(official or {}).get(p)} for p,v in votes.items()],0,sum(votes.values()),pct)

class BlockTests(unittest.TestCase):
    def test_one_seat_multiple_challengers(self):
        p=province({'PP':100,'PSOE':95,'VOX':94})
        g={k:default_block(k) for k in p['votes']}
        r=seat_radar([p],g,10,90); s=block_summary(r,g)
        self.assertEqual(len(r['disputes']),1)
        self.assertEqual(r['disputes'][0]['challengers'],{'PSOE':6,'VOX':7})
        self.assertEqual(s[RIGHT]['in_play'],1); self.assertEqual(s[LEFT]['in_play'],1)
        self.assertEqual(s[RIGHT]['loss'],1); self.assertEqual(s[LEFT]['gain'],1)
        self.assertEqual(s[RIGHT]['gain'],0)
    def test_same_block_no_cross_loss(self):
        p=province({'PP':100,'VOX':95}); g={k:default_block(k) for k in p['votes']}
        r=seat_radar([p],g,10,90); s=block_summary(r,g)
        self.assertEqual(len(r['disputes']),1); self.assertEqual(s[RIGHT]['loss'],0)
        self.assertEqual(s[RIGHT]['gain'],0); self.assertEqual(s[RIGHT]['in_play'],0)
    def test_missing_and_unknown(self):
        p=province({'PP':100,'PSOE':95},30)
        r=seat_radar([p],{},10,90)
        self.assertEqual((r['unknown'],r['missing'],len(r['disputes'])),(1,349,0))
    def test_fixed(self):
        p=province({'PP':100,'PSOE':50}); r=seat_radar([p],{},10,90)
        self.assertEqual(r['fixed']['PP'],1); self.assertEqual(len(r['disputes']),0)
    def test_multiple_ordinals(self):
        p=province({'PP':1000,'PSOE':100},99,'36'); r=seat_radar([p],{},1000,90)
        self.assertGreater(len(r['disputes']),1)
        self.assertEqual(sum(r['fixed'].values())+len(r['disputes']),7)
    def test_exact_tie_unknown(self):
        p=province({'PP':100,'PSOE':100}); r=seat_radar([p],{},10,90)
        self.assertEqual(r['unknown'],1); self.assertFalse(r['disputes'])
    def test_all_350_accounted(self):
        g={p:default_block(p,True) for p in 'ABCDEF'}
        r=seat_radar(demo(),g,2000,90)
        self.assertEqual(sum(r['fixed'].values())+len(r['disputes'])+r['unknown']+r['missing'],350)
        self.assertEqual(sum(r['current'].values()),350)
    def test_relative_limit_exact(self):
        self.assertEqual(relative_limit(12345,2),246)
        self.assertEqual(relative_limit(333,0.5),1)
    def test_relative_radar_scales(self):
        small=province({'PP':100,'PSOE':95})
        large=province({'PP':100000,'PSOE':95000})
        self.assertFalse(seat_radar([small],{},relative_pct=2)['disputes'])
        self.assertFalse(seat_radar([large],{},relative_pct=2)['disputes'])
        self.assertEqual(len(seat_radar([small],{},relative_pct=4)['disputes']),1)
        self.assertEqual(len(seat_radar([large],{},relative_pct=4)['disputes']),1)
    def test_margin_class_edges(self):
        self.assertEqual(margin_class(5,1000),'Muy ajustada')
        self.assertEqual(margin_class(6,1000),'Alta')
        self.assertEqual(margin_class(20,1000),'Moderada')
        self.assertEqual(margin_class(21,1000),'Amplia')
    def test_relative_radar_all_350(self):
        r=seat_radar(demo(),{},relative_pct=2)
        self.assertEqual(sum(r['fixed'].values())+len(r['disputes'])+r['unknown']+r['missing'],350)
        self.assertTrue(all(x['min_votes']<=x['limit'] for x in r['disputes']))
    def test_closed_grouping(self):
        for p in ('PSOE','Frente Amplio','FA','Frente Amplio-Fronte Ampla','Podemos','Sumar','ERC','EH Bildu','EAJ-PNV','BNG','CC','Unidad del Pueblo Canario','Compromís-Front Valencià','Ara Més-Front Ampli'):
            self.assertEqual(default_block(p),LEFT,p)
        for p in ('SALF','FO','Coalición Existe','Adelante Andalucía','Drago','Partido nuevo'):
            self.assertEqual(default_block(p),OTHER,p)
        self.assertEqual(default_block('Junts'),JUNTS)
    def test_defaults(self):
        self.assertEqual(default_block('Junts per Catalunya'),JUNTS)
        self.assertEqual(default_block('EAJ-PNV'),LEFT)
        self.assertEqual(default_block('CC'),LEFT)
        self.assertEqual(default_block('UPN'),RIGHT)
        self.assertEqual(default_block('Unión del Pueblo Navarro'),RIGHT)
        self.assertEqual(default_block('Vox'),RIGHT)
if __name__=='__main__': unittest.main()
