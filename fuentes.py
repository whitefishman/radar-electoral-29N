import requests, os, re, unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, urljoin
from electoral import PROVINCES
LIVE='https://datos.29nresponde.es/resultados-29n.json'
HIST='https://29nresponde.es/datos/circunscripciones.json'
API='https://api.generales29n.com/v1/'

def get(url,key=None):
    r=requests.get(url,headers={'X-Api-Key':key} if key else {},timeout=(5,12)); r.raise_for_status(); return r.json()

def norm(s): return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',str(s).lower()).encode('ascii','ignore').decode())
ALIASES={'araba':'01','arabaalava':'01','alavaaraba':'01','alicantealacant':'03','alacant':'03','illesbalears':'07','balearsilles':'07','baleares':'07','castelloncastello':'12','castello':'12','lacoruna':'15','coruna':'15','corunaa':'15','gerona':'17','guipuzcoa':'20','lerida':'25','riojala':'26','rioja':'26','orense':'32','palmaslas':'35','palmas':'35','valenciavalencia':'46','vizcaya':'48'}
ALIASES.update({norm(n):c for c,(n,_) in PROVINCES.items()})
def code_of(value):
    s=str(value).strip(); return s.zfill(2) if s.isdigit() and s.zfill(2) in PROVINCES else ALIASES.get(norm(s))

def integer(v):
    if isinstance(v,bool) or v is None: raise ValueError('Recuento ausente')
    n=int(v)
    if n<0 or (isinstance(v,float) and n!=v): raise ValueError('Recuento inválido')
    return n

def make_province(code,rows,blank,valid,pct=None,source_seats=None):
    votes={}; official={}; colors={}
    for p in rows:
        name=str(p['party']).strip(); v=integer(p['votes'])
        if not name or name in votes: raise ValueError('Candidaturas duplicadas o sin nombre')
        votes[name]=v
        if p.get('seats') is not None: official[name]=integer(p['seats'])
        if p.get('color'): colors[name]=p['color']
    blank=integer(blank); valid=integer(valid)
    if sum(votes.values())+blank!=valid: raise ValueError(f'{PROVINCES[code][0]}: votos válidos no cuadran; no se calcula el reparto')
    if not valid or not sum(votes.values()): return None
    if pct is not None:
        pct=float(pct)
        if not 0<=pct<=100: raise ValueError('Escrutinio inválido')
    return {'code':code,'votes':votes,'blank':blank,'valid':valid,'pct':pct,'official':official,'colors':colors,'seats':source_seats or PROVINCES[code][1]}

def api_province(p,code,historical=False):
    if not p.get('results'): return None
    if str(p.get('scope',{}).get('code','')).zfill(2)!=code: raise ValueError('Ámbito incorrecto')
    rows=[{'party':r['acronym'],'votes':r['votes'],'seats':r.get('seats'),'color':r.get('color')} for r in p['results']]
    seats=PROVINCES[code][1]
    if historical: seats=37 if code=='28' else 9 if code=='11' else seats
    return make_province(code,rows,p['totals']['blank'],p['totals']['valid'],p.get('counted',{}).get('pct'),seats)

def manifest(key):
    m=get(API+'congreso-2026-11/manifest.json',key)
    if m.get('embargo') or m.get('phase') not in ('results','provisional_final','final') or m.get('official') is not True: return m,None
    base=m['base']; expected=f'/v1/congreso-2026-11/{m["seq"]}/'
    u=urlparse(base)
    if u.scheme!='https' or u.netloc!='api.generales29n.com' or u.path!=expected: raise ValueError('Ruta de publicación inesperada')
    return m,base

def api_snapshot(base,key,historical=False):
    def fetch(c):
        try: return c,api_province(get(base+f'prov/{c}.json',key),c,historical),None
        except Exception as e: return c,None,f'{PROVINCES[c][0]}: {type(e).__name__} {getattr(getattr(e,"response",None),"status_code","")}'
    with ThreadPoolExecutor(max_workers=8) as pool: records=list(pool.map(fetch,PROVINCES))
    return [p for _,p,_ in records if p], [e for _,_,e in records if e]

# Public 29N Responde feed: validated against publication 56, 29N 21:13 CET.
# Parse only explicit provincial records and reconcile exact valid vote totals.
def pick(d,*keys):
    for k in keys:
        if k in d and d[k] is not None: return d[k]
    return None

def public_snapshot(raw):
    if raw.get('disponible') is False: return [],[],None
    if raw.get('official') is False or raw.get('simulacro') or raw.get('embargo'): return [],['Fuente marcada como prueba o embargo'],None
    root=raw.get('congreso',raw)
    if not isinstance(root,dict): raise ValueError('Esquema de Congreso no reconocido')
    entries=pick(root,'circunscripciones','provincias','provinces')
    if not isinstance(entries,(dict,list)): raise ValueError('Formato público sin listado provincial reconocido; usar API documentada o importar JSON normalizado')
    items=entries.items() if isinstance(entries,dict) else [(None,x) for x in entries]
    output=[]; errors=[]; seen=set()
    for k,p in items:
        if not isinstance(p,dict): continue
        code=code_of(pick(p,'codigo','codigo_ine','code','id','nombre','provincia','name')) or code_of(k)
        if not code: errors.append('Circunscripción no reconocida'); continue
        try:
            if code in seen: raise ValueError('Provincia duplicada')
            seen.add(code)
            candidates=pick(p,'candidaturas','partidos','results','resultados','votes','votos')
            if isinstance(candidates,dict):
                candidates=[{'siglas':n,**(v if isinstance(v,dict) else {'votos':v})} for n,v in candidates.items()]
            if not isinstance(candidates,list) or not candidates: continue
            rows=[{'party':pick(r,'siglas','acronym','partido','party','nombre'),'votes':pick(r,'votos','votes'),'seats':pick(r,'escanos','seats'),'color':r.get('color')} for r in candidates]
            if any(r['party'] is None for r in rows): raise ValueError('Siglas ausentes')
            totals=p.get('totals',p)
            blank=pick(totals,'votos_blancos','votos_en_blanco','blancos','blank','blanco')
            valid=pick(totals,'votos_validos','validos','valid')
            # 29N Responde publishes voters and invalid ballots, not valid ballots.
            if valid is None and totals.get('votantes') is not None and totals.get('nulos') is not None:
                valid=integer(totals['votantes'])-integer(totals['nulos'])
            if p.get('escanos') is not None and integer(p['escanos'])!=PROVINCES[code][1]:
                raise ValueError('Número de escaños provincial inesperado')
            if valid==0 and all(r['votes'] in (None,0) for r in rows): continue
            pct=pick(p,'escrutado','porcentaje_escrutado','pct_escrutado','escrutinio_pct','pct')
            if isinstance(p.get('counted'),dict): pct=p['counted'].get('pct')
            if isinstance(pct,dict): pct=pick(pct,'pct','porcentaje')
            a=make_province(code,rows,blank,valid,pct)
            if a: output.append(a)
        except Exception as e: errors.append(f'{PROVINCES[code][0]}: {e}')
    return output,errors,pick(raw,'actualizado','updated_at','generated_at','fecha','timestamp')

def demo():
    # Deliberately fictitious labels, values, and coverage.
    import random
    rng=random.Random(29); out=[]
    for c,(name,s) in PROVINCES.items():
        total=s*10000; votes={p:int(total*factor*rng.uniform(.85,1.15)) for p,factor in [('A',.35),('B',.32),('C',.17),('D',.10),('E',.035),('F',.015)]}
        blank=total//100
        out.append(make_province(c,[{'party':p,'votes':v} for p,v in votes.items()],blank,sum(votes.values())+blank,round(rng.uniform(88,100),2)))
    return out
