"""Participation is independent of parliamentary results. No turnout inferred from votes or counted tables."""
import math
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor
from fuentes import get, pick, code_of
from electoral import PROVINCES

def pct(v):
    if isinstance(v,bool) or v is None or isinstance(v,(dict,list)): return None
    try: x=float(str(v).strip().replace(',','.').removesuffix('%'))
    except (ValueError,TypeError): return None
    return x if math.isfinite(x) and 0<=x<=100 else None

def records(scope, data, reference=None):
    if not isinstance(data,dict): return []
    ref=data.get('ref',{})
    if not isinstance(ref,dict): ref={}
    if isinstance(reference,dict): reference=reference.get('election',reference.get('date'))
    ref_year=str(ref.get('election',reference or ''))
    comparable='2023' in ref_year
    out=[]
    for hour,field,aliases in [
        ('14:00','advance_1_pct',('avance_1_pct','avance_14_pct','participacion_14_pct','14:00')),
        ('18:00','advance_2_pct',('avance_2_pct','avance_18_pct','participacion_18_pct','18:00'))]:
        v=pct(pick(data,field,*aliases))
        if v is None: continue
        old=pct(pick(ref,field,*aliases)) if comparable else None
        # If both bases are declared, comparisons require the same basis.
        if data.get('basis') and ref.get('basis') and data['basis']!=ref['basis']: old=None
        out.append({'scope':scope,'hour':hour,'pct':v,'ref':old})
    return out

def api_records(doc,code='00',seq=None):
    if not isinstance(doc,dict) or doc.get('official') is not True: return []
    scope=doc.get('scope',{})
    if scope.get('type')!=('es' if code=='00' else 'prov') or str(scope.get('code','')).zfill(2)!=code: return []
    if seq is not None and doc.get('seq')!=seq: return []
    return records(code,doc.get('turnout'),doc.get('reference'))

def api_turnout(manifest,key):
    if manifest.get('official') is not True or manifest.get('phase') not in ('turnout','results','provisional_final','final'): return [],[]
    base=manifest['base']; u=urlparse(base)
    if u.scheme!='https' or u.netloc!='api.generales29n.com' or u.path!=f'/v1/congreso-2026-11/{manifest["seq"]}/' or u.query or u.fragment: raise ValueError('Ruta de participación inesperada')
    def fetch(code):
        try:
            path='es.json' if code=='00' else f'prov/{code}.json'
            return api_records(get(base+path,key),code,manifest['seq']),None
        except Exception as e: return [],f'{code}: {type(e).__name__}'
    with ThreadPoolExecutor(max_workers=8) as pool:
        items=list(pool.map(fetch,['00',*PROVINCES]))
    return [r for rows,_ in items for r in rows],[err for _,err in items if err]

def public_turnout(raw):
    """Provisional adapter: accept only explicit advance fields, not generic pct."""
    if not isinstance(raw,dict) or raw.get('official') is False or raw.get('simulacro') or raw.get('test'): return []
    root=raw.get('congreso',raw)
    if not isinstance(root,dict): return []
    out={}
    def add(code,scope):
        if not isinstance(scope,dict): return
        if scope.get('official') is False or scope.get('simulacro'): return
        advances=scope.get('avances')
        if isinstance(advances,list):
            for advance in advances:
                if not isinstance(advance,dict): continue
                hour=advance.get('hora')
                v=pct(advance.get('participacion'))
                if hour in ('14:00','18:00') and v is not None:
                    out[(code,hour)]={'scope':code,'hour':hour,'pct':v,'ref':None}
        data=pick(scope,'turnout','participacion','participación')
        if not isinstance(data,dict): data=scope
        for r in records(code,data,scope.get('reference')):
            out[(code,r['hour'])]=r
    for obj in (raw,root):
        add('00',obj)
        for k in ('espana','españa','nacional','national','es'):
            add('00',obj.get(k))
        entries=pick(obj,'circunscripciones','provincias','provinces')
        if isinstance(entries,(dict,list)):
            for k,p in (entries.items() if isinstance(entries,dict) else [(None,x) for x in entries]):
                if not isinstance(p,dict): continue
                code=code_of(pick(p,'codigo','codigo_ine','code','id','nombre','provincia','name')) or code_of(k)
                if code: add(code,p)
    return list(out.values())
