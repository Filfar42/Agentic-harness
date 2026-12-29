from comuni import *
U=['ada','bea','carlo']; G=['@a','@b','@c']
def perc(r,stella=False): 
    n=r.choice([0,1,1,2,2,3]); return '/'+'/'.join(r.choice(['x','y']+(['*'] if stella else [])) for _ in range(n))
def base(m,r,blocchi=True):
    p=m.Permessi(); reg=[]
    for _ in range(r.randrange(2,12)):
        k=r.random()
        if k<.55: a=('regola',r.choice(U+G+['*']),r.choice(['l','s','*']),perc(r,True),r.random()<.5)
        elif k<.8: a=('aggiungi',r.choice(U+G),r.choice(G))
        elif k<.9: a=('delega',*r.sample(U,2),r.choice(['l','*']),perc(r),5)
        elif blocchi: a=('blocca',perc(r))
        else: continue
        try: getattr(p,a[0])(*a[1:]); reg.append(a)
        except ValueError: pass
    return p,reg
pz=lambda t:[x for x in t.split('/') if x]
def coerenza(m,r):
    p,reg=base(m,r); a,t,z=r.choice(['l','s']),perc(r),r.choice([0,5,6]); si=[]
    for u in U:
        x,y=p.puo(u,a,t,z),p.perche(u,a,t,z)
        if x!=(y is not None and (len(y)==2 or y[3])): return f'{reg} {u} {a} {t}: puo {x} perche {y}'
        if y and len(y)==4 and ('regola',*y) not in reg: return f'{reg}: perche cita una regola mai scritta {y}'
        if x: si.append(u)
    c=p.chi_puo(a,t,z)
    if [u for u in c if u in U]!=[u for u in si if u in c] or any(u not in c for u in si if any(u in o[1:4] for o in reg)): return f'{reg} {a} {t}: chi_puo {c} ma puo {si}'
def blocco(m,r):      # "valgono solo le regole scritte con almeno tanti pezzi quanti ne ha il percorso bloccato"
    p,reg=base(m,r,False); u,a,t=r.choice(U),'l',perc(r); y=p.perche(u,a,t); n=r.randrange(len(pz(t))+1); b='/'+'/'.join(pz(t)[:n]); p.blocca(b); w=p.perche(u,a,t)
    if y and len(y)==4 and len(pz(y[2]))>=n and w!=y: return f'{reg} blocca {b}: {y} doveva restare, ora {w}'
    if w and len(w)==4 and len(pz(w[2]))<n: return f'{reg} blocca {b}: vince {w}, troppo corta'
    p.sblocca(b)
    if p.perche(u,a,t)!=y: return f'{reg}: sblocca {b} non riporta a prima'
def divieto(m,r):     # la regola piu' lunga e senza stelle, scritta per l'utente e per l'azione, vince sempre
    p,reg=base(m,r); u,t,v=r.choice(U),perc(r),r.random()<.5; p.regola(u,'l',t,v)
    if p.perche(u,'l',t)!=(u,'l',t,v): return f'{reg} poi regola {u} l {t} {v}: perche {p.perche(u,"l",t)}'
def ordine(m,r):      # la decisione non dipende dall'ordine in cui le regole sono scritte
    p,reg=base(m,r); q=m.Permessi(); d={}
    for o in reg: d[(o[0],*o[1:4]) if o[0]=='regola' else o]=o
    k=list(d.values()); r.shuffle(k)
    for o in k: 
        try: getattr(q,o[0])(*o[1:])
        except ValueError: return
    for u in U:
        t=perc(r)
        if p.perche(u,'l',t)!=q.perche(u,'l',t): return f'{reg} {u} {t}: cambia con l ordine'
NOMI={n:(f,3000,3) for n,f in dict(coerenza=coerenza,blocco=blocco,divieto=divieto,ordine=ordine).items()}
