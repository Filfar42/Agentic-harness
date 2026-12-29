import copy
from comuni import *
def righe(r): return [dict(codice=r.choice('abcd'),categoria=r.choice('xy'),prezzo=r.choice([0,1,99,100,250,333,r.randrange(2000)]),quantita=r.randrange(1,4),iva=r.choice([0,4,10,22])) for _ in range(r.randrange(1,5))]
def promo(r,tipi=('percento','quantita','insieme','soglia')):
    t=r.choice(tipi); c=r.choice([None,'x','y'])
    if t=='percento': return dict(tipo=t,categoria=c,percento=r.choice([0,10,33,50,100,r.randrange(101)]),**({'cumulabile':r.choice([True,False])} if r.random()<.5 else {}))
    if t=='quantita': n=r.randrange(1,4); return dict(tipo=t,categoria=c,prendi=n,paga=r.randrange(n))
    if t=='insieme': return dict(tipo=t,codici=[r.choice('abcd') for _ in range(r.randrange(1,3))],prezzo=r.randrange(400))
    return dict(tipo=t,minimo=r.randrange(1500),sconto=r.randrange(600))
def conti(m,r):       # somme, conservazione, dati non modificati
    R=righe(r); P=[promo(r) for _ in range(r.randrange(4))]; b=r.choice([0,50,5000]); R0,P0=copy.deepcopy(R),copy.deepcopy(P); s=m.scontrino(R,P,b)
    if (R,P)!=(R0,P0): return 'dati modificati'
    inizio=sum(x['prezzo']*x['quantita'] for x in R); T=s['totale']
    if [c for c,_ in s['pezzi']]!=[x['codice'] for x in R for _ in range(x['quantita'])]: return f'{R}: pezzi fuori ordine'
    if sum(p for _,p in s['pezzi'])!=T or T+s['sconto']!=inizio or sum(a+c for a,c in s['iva'].values())!=T or s['da_pagare']!=T-min(b,T) or s['buono_residuo']!=b-min(b,T): return f'{R} {P} {b}: i conti non tornano {s}'
    if any(p<0 for _,p in s['pezzi']) or T>inizio: return f'{R} {P}: prezzi negativi o aumentati'
def impegno(m,r):     # "le promozioni dopo non lo vedono piu', come se non ci fosse"
    R=righe(r); p=promo(r,('percento',)); p['categoria']=None; p['cumulabile']=False; q=[x for x in [promo(r,('percento','quantita','insieme')) for _ in range(2)] if not x.get('cumulabile')]
    a,b=m.scontrino(R,[p]),m.scontrino(R,[p]+q)
    if a!=b: return f'{R} {p} poi {q}: la seconda vede pezzi gia impegnati'
def soglie(m,r):      # "si guardano dopo tutte le altre, ovunque siano nella lista"
    R=righe(r); a=[promo(r,('percento','quantita','insieme')) for _ in range(2)]; s=promo(r,('soglia',)); x=[m.scontrino(R,a[:i]+[s]+a[i:]) for i in range(3)]
    if not x[0]==x[1]==x[2]: return f'{R} {a} {s}: conta il posto della soglia'
NOMI={'conti':(conti,3000,3),'impegno':(impegno,3000,3),'soglie':(soglie,2000,3)}
