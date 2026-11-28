from fractions import Fraction
from collections import Counter

# INE provincial codes; seats per RD 806/2026, annex.
PROVINCES = dict(zip([f'{i:02}' for i in range(1,53)], [
('Álava',4),('Albacete',4),('Alicante',12),('Almería',6),('Ávila',3),('Badajoz',5),('Illes Balears',8),('Barcelona',32),('Burgos',4),('Cáceres',4),('Cádiz',8),('Castellón',5),('Ciudad Real',5),('Córdoba',6),('A Coruña',8),('Cuenca',3),('Girona',6),('Granada',7),('Guadalajara',3),('Gipuzkoa',6),('Huelva',5),('Huesca',3),('Jaén',5),('León',4),('Lleida',4),('La Rioja',4),('Lugo',4),('Madrid',38),('Málaga',11),('Murcia',10),('Navarra',5),('Ourense',4),('Asturias',7),('Palencia',3),('Las Palmas',8),('Pontevedra',7),('Salamanca',4),('Santa Cruz de Tenerife',7),('Cantabria',5),('Segovia',3),('Sevilla',12),('Soria',2),('Tarragona',6),('Teruel',3),('Toledo',6),('Valencia',16),('Valladolid',5),('Bizkaia',8),('Zamora',3),('Zaragoza',7),('Ceuta',1),('Melilla',1)]))
assert sum(s for _,s in PROVINCES.values())==350
REGIONS = {'Galicia':['15','27','32','36'],'Andalucía':['04','11','14','18','21','23','29','41'],'Aragón':['22','44','50'],'Asturias':['33'],'Illes Balears':['07'],'Canarias':['35','38'],'Cantabria':['39'],'Castilla-La Mancha':['02','13','16','19','45'],'Castilla y León':['05','09','24','34','37','40','42','47','49'],'Cataluña':['08','17','25','43'],'Comunitat Valenciana':['03','12','46'],'Extremadura':['06','10'],'La Rioja':['26'],'Madrid':['28'],'Murcia':['30'],'Navarra':['31'],'País Vasco':['01','20','48'],'Ceuta':['51'],'Melilla':['52']}

def allocate(votes, seats, blank=0):
    """Returns allocations, ordered winning quotients and unresolved exact ties.
    Exact quotient tie: higher total wins; equal total needs official draw/alternation.
    Deterministic party ID order solely for provisional display; flag ambiguity.
    Ceuta/Melilla plurality (single seat), no threshold.
    """
    if seats < 1 or blank < 0 or any(v<0 for v in votes.values()): raise ValueError('Datos negativos o escaños inválidos')
    valid=sum(votes.values())+blank
    eligible={p:v for p,v in votes.items() if v>0 and (seats==1 or 100*v>=3*valid)}
    qs=sorted([(Fraction(v,d),v,p,d) for p,v in eligible.items() for d in range(1,seats+1)], key=lambda x:(-x[0],-x[1],x[2]))
    win=qs[:seats]; out=Counter(p for _,_,p,_ in win)
    tie=bool(len(qs)>seats and win and qs[seats][:2]==win[-1][:2])
    return dict(out),win,tie

def margins(votes,seats,blank=0):
    """Minimum extra votes for a party to win its next seat, all others fixed.
    Includes moving 3% threshold; exact full allocation on each trial.
    Conservative: equal-vote ties are not counted as certain gains.
    """
    base,win,tie=allocate(votes,seats,blank)
    if not win or tie: return []
    output=[]
    for p,v in votes.items():
        n=base.get(p,0)
        if n>=seats: continue
        def trial(x):
            new={**votes,p:v+x}; a,w,t=allocate(new,seats,blank)
            return a.get(p,0)>n and not t, a
        lo,hi=0,1
        while not trial(hi)[0]:
            hi*=2
            if hi>2**40: break
        if hi>2**40: continue
        while lo+1<hi:
            mid=(lo+hi)//2
            if trial(mid)[0]: hi=mid
            else: lo=mid
        # An unrelated exact tie can make the predicate locally nonmonotone;
        # verify the returned boundary and show a conservative margin.
        ok,a=trial(hi)
        if not ok: continue
        losers=[q for q in base if a.get(q,0)<base[q]]
        output.append({'aspira':p,'defiende':', '.join(losers) or '—','votos':hi,'actual':n,'nuevo':a.get(p,0)})
    return sorted(output,key=lambda r:(r['votos'],r['aspira']))
