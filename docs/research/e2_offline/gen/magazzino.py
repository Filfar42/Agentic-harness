from comuni import *
def sequenza(m,r):
    x=m.Magazzino(); P=['p','q']; ordini={}; reg=[]; oggi=0; caricati=0; usciti=0
    def liberi(): return {p:x.disponibile(p) for p in P}
    def foto(): return ({p:x.giacenza(p) for p in P},liberi(),{o:x.stato(o) for o in ordini})
    for i in range(r.randrange(3,16)):
        k=r.random(); f=foto(); op=None
        try:
            if k<.35: op=('carica',r.choice(P),r.choice('ab c'),r.randrange(0,6),r.choice([None,oggi+r.randrange(-1,5)])); x.carica(*op[1:]); prova=True
            elif k<.65: op=('ordina',f'o{r.randrange(8)}',{p:r.randrange(0,6) for p in r.sample(P,r.randrange(0,3))},r.randrange(3)); x.ordina(*op[1:]); ordini[op[1]]=op[2]; prova=False
            elif k<.75: op=('spedisci',f'o{r.randrange(8)}'); y=x.spedisci(op[1]); prova=False
            elif k<.85: op=('annulla',f'o{r.randrange(8)}'); x.annulla(op[1]); prova=True
            else: op=('avanza',r.randrange(0,4)); x.avanza(op[1]); oggi+=op[1]; prova=True
        except (ValueError,KeyError):
            reg.append((op,'errore'))
            if foto()!=f: return f'{reg}: un errore ha cambiato lo stato'
            continue
        reg.append(op); g,l,s=foto()
        if op[0]=='spedisci':
            q={}
            for p,_,n in y: q[p]=q.get(p,0)+n
            if q!=ordini[op[1]]: return f'{reg}: spedito {y}, ordinato {ordini[op[1]]}'
        for p in P:
            if sum(a for a,_ in g[p].values())!=l[p]: return f'{reg}: disponibile {p} diverso dalla giacenza'
            if sum(b for _,b in g[p].values())!=sum(ordini[o].get(p,0) for o in ordini if s[o]=='pronto'): return f'{reg}: prenotati {p} non tornano con gli ordini pronti'
            if any(a+b<1 for a,b in g[p].values()): return f'{reg}: lotto vuoto in giacenza'
        if prova:     # "alla fine si riprovano gli ordini in attesa"
            for o,rr in ordini.items():
                if s[o]=='in attesa' and all(l[p]>=n for p,n in rr.items()): return f'{reg}: {o} resta in attesa ma i pezzi bastano'
NOMI={'sequenza':(sequenza,6000,5)}
