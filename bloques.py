"""Sensitivity of incumbent seats to one-candidacy vote additions, not a forecast."""
from collections import Counter
from decimal import Decimal
from electoral import PROVINCES, allocate
from fuentes import norm

RIGHT='PP + Vox + UPN'
LEFT='PSOE + izquierda + nacionalistas (sin Junts)'
JUNTS='Junts'
OTHER='Otros / sin clasificar'
BLOCKS=(RIGHT,LEFT,JUNTS,OTHER)
COLORS={RIGHT:'#2474C6',LEFT:'#D83A43',JUNTS:'#209F9D',OTHER:'#777777'}
PARTY_COLORS={'pp':'#2474C6','vox':'#63A52E','upn':'#294D86','uniondelpueblonavarro':'#294D86','psoe':'#E23740','psc':'#E23740','sumar':'#A23783','fa':'#A23783','frenteamplio':'#A23783','frenteampliofronteampla':'#A23783','podemos':'#693B96','erc':'#E3A525','bng':'#26A4D3','ehbildu':'#94AA38','eajpnv':'#168848','pnv':'#168848','junts':'#29A9A7','juntspercatalunya':'#29A9A7','cc':'#E5C333','a':'#2474C6','b':'#E23740','c':'#63A52E','d':'#A23783','e':'#29A9A7','f':'#777777'}
ALIASES={RIGHT:{'pp','partidopopular','vox','ppforo','upn','upnpp','uniondelpueblonavarro'},LEFT:{'pseeepsoe','1ocancca','cca1ocan','compromiseupvpodemerpv','arameseums','chaiumsfrenteamplio','comunsfrontampli','frenteampliofrontezabala','1canca','1cancca','cca1can','psoe','partidosocialistaobreroespanol','psoepsc','pscpsoe','psc','psdegpsoe','psepsoe','pseee','psneepsoe','psnpsoe','psibpsoe','psmepsoe','sumar','movimientosumar','encomupodem','sumarcompromis','compromissumar','sumareuia','sumarecp','sumargalicia','sumarmovimentosumar','sumarib','sumarmes','podemos','fa','frenteamplio','fronteampla','frenteampliofronteampla','frontampli','frenteamplioporandalucia','frenteampliopodemos','chuntaaragonesistafrenteamplioaragon','chafrenteamplio','aramesfrontampli','aramesfa','unidaddelpueblocanario','upc','compromisfrontvalencia','ercpodemos','esquerrarepublicanapodemos','erc','esquerrarepublicana','esquerrarepublicanadecatalunya','ercsobiranistes','ehbildu','bildu','bng','bloquenacionalistagalego','eajpnv','pnv','partidonacionalistavasco','coalicioncanaria','cc','cca','ccpnc'},JUNTS:{'junts','juntspercatalunya','juntscat','jxcat','juntsxcat'}}

def default_block(p,demonstration=False):
    n=norm(p)
    if demonstration: return {'a':RIGHT,'c':RIGHT,'b':LEFT,'d':LEFT,'e':JUNTS}.get(n,OTHER)
    for b,names in ALIASES.items():
        if n in names: return b
    return OTHER

def relative_limit(valid, percent):
    """Integer maximum additional votes, never exceeding the selected percentage."""
    return int(Decimal(str(percent))*valid/100)

def margin_class(votes, valid):
    if votes*200 <= valid: return 'Muy ajustada'
    if votes*100 <= valid: return 'Alta'
    if votes*50 <= valid: return 'Moderada'
    return 'Amplia'

def seat_radar(provinces, groups, limit=2000, minimum_pct=90, relative_pct=None):
    fixed=Counter(); current=Counter(); unknown=0; missing=350; disputes=[]; coverage=[]
    for p in provinces:
        code=p['code']; n=p['seats']; missing-=n
        local_limit=limit if relative_pct is None else relative_limit(p['valid'],relative_pct)
        a,w,tie=allocate(p['votes'],n,p['blank'])
        reported={k:v for k,v in p['official'].items() if v}
        shown=reported if sum(reported.values())==n else a
        current.update(shown)
        reason=None
        if p['pct'] is None or p['pct']<minimum_pct: reason='Escrutinio insuficiente o desconocido'
        if tie or (reported and reported!=a) or sum(a.values())!=n: reason='Reparto no verificable o empate'
        if reason:
            unknown+=n; coverage.append((code,reason,n)); continue
        # Each seat is represented by its incumbent and ordinal. Different challengers
        # can threaten the same slot; count that slot once, even across blocs.
        threatened={}
        for challenger in p['votes']:
            changed={**p['votes'],challenger:p['votes'][challenger]+local_limit}
            new,_,_=allocate(changed,n,p['blank'])
            if new.get(challenger,0)<=a.get(challenger,0): continue
            for incumbent,count in a.items():
                loss=count-new.get(incumbent,0)
                if loss<=0: continue
                for ordinal in range(count-loss+1,count+1):
                    # Minimum extra votes for this incumbent to lose this ordinal,
                    # while the challenger gains. Exact ties remain provisional.
                    lo,hi=0,local_limit
                    while lo+1<hi:
                        mid=(lo+hi)//2
                        alt,_,_=allocate({**p['votes'],challenger:p['votes'][challenger]+mid},n,p['blank'])
                        if alt.get(incumbent,0)<ordinal and alt.get(challenger,0)>a.get(challenger,0): hi=mid
                        else: lo=mid
                    threatened.setdefault((incumbent,ordinal),{})[challenger]=hi
        for incumbent,count in a.items():
            fixed[incumbent]+=count-sum(1 for (party,_) in threatened if party==incumbent)
        for (incumbent,ordinal),challengers in threatened.items():
            contenders=sorted(challengers,key=lambda c:(challengers[c],c))
            holder=groups.get(incumbent,OTHER)
            targets={groups.get(c,OTHER) for c in contenders}
            disputes.append({'code':code,'province':PROVINCES[code][0],'incumbent':incumbent,'ordinal':ordinal,'holder':holder,'targets':targets,'challengers':challengers,'min_votes':min(challengers.values()),'relative_pct':100*min(challengers.values())/p['valid'],'severity':margin_class(min(challengers.values()),p['valid']),'limit':local_limit,'pct':p['pct']})
    return {'fixed':fixed,'current':current,'unknown':unknown,'missing':missing,'disputes':sorted(disputes,key=lambda r:(r['relative_pct'],r['code'],r['incumbent'],r['ordinal'])),'coverage':coverage}

def block_summary(radar,groups):
    result={}
    for b in BLOCKS:
        held=sum(r['holder']==b for r in radar['disputes'])
        gain=sum(r['holder']!=b and b in r['targets'] for r in radar['disputes'])
        loss=sum(r['holder']==b and bool(r['targets']-{b}) for r in radar['disputes'])
        result[b]={'fixed':sum(n for p,n in radar['fixed'].items() if groups.get(p,OTHER)==b), 'current':sum(n for p,n in radar['current'].items() if groups.get(p,OTHER)==b),'held':held,'gain':gain,'loss':loss,'in_play':gain+loss}
    return result
