import threading,time
from comuni import *
# Scenari a caso; le proprieta' sono frasi della richiesta: nessun blocco, limite di operai, nessun thread vivo, stati finali
def scenario(m,r):
    prima=set(threading.enumerate()); op=r.randrange(1,4); e=m.Esecutore(op); n=r.randrange(2,9); dentro=[0]; mx=[0]; L=threading.Lock(); d=[]; nomi=[]; attende=r.random()<.6
    subito=r.random()<.5; reg=[]
    def fa(i,falla,aspetta,to):
        def f(dep):
            with L: dentro[0]+=1; mx[0]=max(mx[0],dentro[0])
            try:
                time.sleep(r0[i])
                if aspetta is not None:
                    with L: dentro[0]-=1
                    try: e.risultato(aspetta,attesa=to)
                    except (m.LavoroNonEseguito,TimeoutError,RuntimeError,ZeroDivisionError): pass
                    finally:
                        with L: dentro[0]+=1; mx[0]=max(mx[0],dentro[0])
                if falla: 1/0
                return i
            finally:
                with L: dentro[0]-=1
        return f
    r0=[r.choice([0,.002,.01]) for _ in range(n)]
    for i in range(n):
        dopo=tuple(r.sample(nomi,min(len(nomi),r.choice([0,0,1,2])))); falla=r.random()<.25; asp=r.choice(nomi) if attende and nomi and r.random()<.4 else None; to=r.choice([None,None,.003,.05]); t=r.choice([1,1,2,3]); pr=r.randrange(3)
        reg.append((i,dopo,falla,asp,to,t,pr)); e.aggiungi(f'l{i}',fa(i,falla,asp,to),dopo=dopo,priorita=pr,tentativi=t); nomi.append(f'l{i}')
    if r.random()<.3: e.annulla(r.choice(nomi))
    att=r.random()<.7; h=threading.Thread(target=lambda:e.chiudi(attendi=att),daemon=True); h.start(); h.join(3)
    if h.is_alive(): return f'bloccato: operai {op} chiudi(attendi={att}) {reg}'
    if mx[0]>op: return f'{mx[0]} lavori insieme con {op} operai {reg}'
    s={x:e.stato(x) for x in nomi}
    if any(v in('in attesa','in corso') for v in s.values()): return f'stato non finale {s} {reg}'
    for i,dopo,*_ in reg:
        if any(s[x]!='riuscito' for x in dopo) and s[f'l{i}'] not in('saltato','annullato'): return f'l{i} doveva essere saltato {s} {reg}'
    time.sleep(.002); vivi=[t for t in threading.enumerate() if t not in prima and t is not h and t.is_alive()]
    if vivi: return f'{len(vivi)} thread vivi dopo chiudi'
def scade(m,r):       # "se passano attesa secondi solleva TimeoutError", anche da dentro un lavoro con un solo operaio
    e=m.Esecutore(r.randrange(1,3)); b=threading.Event(); out=[]
    e.aggiungi('lento',lambda d:b.wait(5)); 
    def f(d):
        t=time.monotonic()
        try: e.risultato('lento',attesa=.05)
        except TimeoutError: out.append(time.monotonic()-t)
    if r.random()<.5: e.aggiungi('x',f)
    else: f(None)
    time.sleep(.15); b.set(); h=threading.Thread(target=e.chiudi,daemon=True); h.start(); h.join(3)
    if h.is_alive(): return 'bloccato dopo un attesa scaduta'
def precedenza(m,r):  # "quando l'attesa finisce riprende solo se c'e' posto, con la precedenza sui lavori non partiti"
    e=m.Esecutore(1); o=[]; k=r.randrange(1,5)
    def a(d): e.risultato('b'); o.append('a')
    v=threading.Event(); e.aggiungi('v',lambda d:v.wait(3)); e.aggiungi('a',a,priorita=5); e.aggiungi('b',lambda d:o.append('b'),priorita=4)
    for i in range(k): e.aggiungi(f'c{i}',lambda d:(time.sleep(.001),o.append('c')),priorita=r.randrange(0,4))
    v.set(); h=threading.Thread(target=e.chiudi,daemon=True); h.start(); h.join(3)
    if h.is_alive(): return 'bloccato: attesa annidata'
    if o[:2]!=['b','a']: return f'ordine {o}: a doveva riprendere subito dopo b'
def priorita(m,r):
    e=m.Esecutore(1); v=threading.Event(); o=[]; e.aggiungi('v',lambda d:v.wait(3)); p=[r.randrange(4) for _ in range(6)]
    time.sleep(.01)
    for i,x in enumerate(p): e.aggiungi(str(i),lambda d,i=i:o.append(i),priorita=x)
    v.set(); e.chiudi()
    if o!=sorted(range(6),key=lambda i:-p[i]): return f'priorita {p} ordine {o}'
NOMI={'scenario':(scenario,250,8),'attesa scaduta':(scade,20,8),'precedenza':(precedenza,60,8),'priorita':(priorita,30,8)}
