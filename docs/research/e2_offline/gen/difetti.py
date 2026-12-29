from datetime import date,datetime,timedelta as td
from comuni import *
D=lambda r: date(2026,1,1)+td(r.randrange(-400,800))
def opz(r):
    o={}
    if r.random()<.5: o['sabato']=r.choice([True,False])
    if r.random()<.4: o['patrono']=(r.randrange(1,13),r.randrange(1,29))
    return o
def rovescio(m,r):   # "se a viene prima di da il risultato e' lo stesso con il segno meno"
    a,b,o=D(r),None,opz(r); b=a+td(r.randrange(0,40))
    if a!=b and m.conta_lavorativi(a,b,**o)!=-m.conta_lavorativi(b,a,**o): return f'conta_lavorativi {a} {b} {o}: non e opposto a rovescio'
def conta(m,r):      # "quanti giorni lavorativi, compresi tutti e due"
    a,o=D(r),opz(r); n=r.randrange(0,40); k=sum(m.lavorativo(a+td(i),**o) for i in range(n+1))
    if m.conta_lavorativi(a,a+td(n),**o)!=k: return f'conta_lavorativi {a}+{n} {o}: atteso {k}'
def aggiungi(m,r):   # n giorni lavorativi dopo: e' lavorativo, e in mezzo ce ne sono n
    a,o,n=D(r),opz(r),r.randrange(-15,16); g=m.aggiungi_lavorativi(a,n,**o)
    if not m.lavorativo(g,**o): return f'aggiungi_lavorativi {a} {n} {o} cade in un non lavorativo {g}'
    if n: 
        k=sum(m.lavorativo(a+td(i if n>0 else -i),**o) for i in range(1,abs((g-a).days)+1))
        if k!=abs(n): return f'aggiungi_lavorativi {a} {n} {o}: {g}, in mezzo {k}'
def durata(m,r):     # leggi e scrivi sono una l'inverso dell'altra
    d=td(minutes=r.randrange(-3000,3000)); t=m.scrivi_durata(d)
    if m.leggi_durata(t)!=d: return f'{d} scritta {t} riletta diversa'
I=lambda r: (lambda a: (a,a+td(minutes=30*r.randrange(-1,60))))(datetime(2026,5,4)+td(minutes=30*r.randrange(0,200)))
def punti(l): return {a+td(minutes=30*i) for a,b in l for i in range(int((b-a)/td(minutes=30)))}
def intervalli(m,r):
    x=[I(r) for _ in range(r.randrange(0,5))]; y=[I(r) for _ in range(r.randrange(0,5))]; u=m.unisci(x)
    if punti(u)!=punti(x) or any(p[1]>=q[0] for p,q in zip(u,u[1:])): return f'unisci {x}'
    if punti(m.sottrai(x,y))!=punti(x)-punti(y): return f'sottrai {x} {y}'
    a=datetime(2026,5,4); b=a+td(days=5); l=m.liberi(a,b,y)
    if punti(l)!=punti([(a,b)])-punti(y): return f'liberi {y}'
def giorni(m,r):
    a,b=I(r)
    if b<=a: return
    p=m.dividi_per_giorno(a,b)
    if abs(sum(h for _,h in p)-(b-a)/td(hours=1))>1e-6 or any(h<=0 or h>24 for _,h in p): return f'dividi_per_giorno {a} {b}: {p}'
def finestra(m,r):   # allargare la finestra non cambia cio' che cade in quella stretta
    g={'inizio':D(r),'ogni':r.choice(['giorno','settimana','mese','anno'])}
    if r.random()<.6: g['passo']=r.randrange(1,4)
    if g['ogni']=='settimana' and r.random()<.6: g['giorni']=r.sample(range(7),r.randrange(1,4))
    if r.random()<.4: g['volte']=r.randrange(1,12)
    if r.random()<.4: g['fino']=g['inizio']+td(r.randrange(0,300))
    if r.random()<.6: g['se_festivo']=r.choice(['tieni','togli','dopo','prima'])
    a=g['inizio']+td(r.randrange(-20,200)); b=a+td(r.randrange(0,90)); x=m.espandi(g,a,b); y=m.espandi(g,a-td(400),b+td(400))
    if x!=sorted(set(x)) or x!=[d for d in y if a<=d<=b]: return f'espandi {g} {a} {b}: la finestra larga da altro'
    if g.get('se_festivo') in('togli','dopo','prima') and not all(m.lavorativo(d) for d in x): return f'espandi {g}: resta un non lavorativo'
NOMI={n:(f,1500,3) for n,f in dict(rovescio=rovescio,conta=conta,aggiungi=aggiungi,durata=durata,intervalli=intervalli,giorni=giorni,finestra=finestra).items()}
