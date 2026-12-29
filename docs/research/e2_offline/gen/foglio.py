from comuni import *
COL='ABCD'
def ref(r): return r.choice(['','','$'])+r.choice(COL)+r.choice(['','','$'])+str(r.randrange(1,6))
def espr(r,p=0):
    k=r.random()
    if p>2 or k<.4: return ref(r)
    if k<.55: return r.choice(['1','2','0','0.5','"a"','""','VERO','FALSO','3'])
    if k<.75: return espr(r,p+1)+r.choice(['+','-','*','/','^','&','=','<','>=','<>'])+espr(r,p+1)
    if k<.8: return '-'+espr(r,p+1)
    if k<.92: return r.choice(['SOMMA','MEDIA','CONTA','MIN','MAX'])+'('+';'.join(r.choice([lambda: ref(r)+':'+ref(r), lambda: espr(r,p+1)])() for _ in range(r.randrange(1,3)))+')'
    return r.choice([lambda: f'SE({espr(r,p+1)};{espr(r,p+1)};{espr(r,p+1)})', lambda: f'SEERRORE({espr(r,p+1)};{espr(r,p+1)})', lambda: f'LUNGHEZZA({espr(r,p+1)})', lambda: f'NON({espr(r,p+1)})'])()
def testo(r): return r.choice([lambda:'='+espr(r)]*4+[lambda:str(r.randrange(-3,9)),lambda:'x',lambda:'2.5',lambda:''])()
CELLE=[c+str(i) for c in COL for i in range(1,8)]
def foto(f): return {c:(f.contenuto(c),norma(f.valore(c))) for c in CELLE}
def riempi(f,r,n=8):
    for _ in range(n):
        try: f.metti(r.choice(CELLE), testo(r))
        except ValueError: pass
# "valore" dipende da che cosa c'e' nelle celle: scriverle in un altro ordine non cambia niente
def ordine(m,r):
    a=m.Foglio(); riempi(a,r); d={c:a.contenuto(c) for c in CELLE if a.contenuto(c)}; b=m.Foglio(); k=list(d); r.shuffle(k)
    for c in k: b.metti(c,d[c])
    x,y=foto(a),foto(b)
    if x!=y: return f'{d}: ordine di scrittura diverso, valori diversi {[(c,x[c],y[c]) for c in CELLE if x[c]!=y[c]][:2]}'
def operazione(f,r):
    k=r.randrange(6)
    if k==0: a=('metti',r.choice(CELLE),testo(r))
    elif k==1: a=('copia',r.choice(CELLE),r.choice(CELLE))
    else: a=(['inserisci_righe','elimina_righe','inserisci_colonne','elimina_colonne'][k-2],r.randrange(1,5),r.randrange(1,3))
    try: getattr(f,a[0])(*a[1:])
    except ValueError: return a,False
    return a,True
# "annullano o ripetono l'ultima operazione che ha cambiato il foglio"; "un'operazione finita in ValueError non conta"
def annulla(m,r):
    f=m.Foglio(); riempi(f,r,6); storia=[foto(f)]; ops=[]
    for _ in range(r.randrange(1,5)):
        a,ok=operazione(f,r); ops.append(a); x=foto(f)
        if not ok and x!=storia[-1]: return f'{a} da ValueError ma cambia il foglio'
        if {c:v[0] for c,v in x.items()}!={c:v[0] for c,v in storia[-1].items()}: storia.append(x)
        elif any(o[0]!='metti' for o in ops[-1:]): return   # puo' aver mosso celle fuori dalla finestra
    for x in storia[-2::-1]:
        if f.annulla() is not True or foto(f)!=x: return f'{ops}: annulla non riporta allo stato di prima'
    for x in storia[1:]:
        if f.ripeti() is not True or foto(f)!=x: return f'{ops}: ripeti non rifa lo stato'
# "i riferimenti seguono le celle": inserire e togliere le stesse righe vuote riporta tutto com'era
def andata(m,r):
    f=m.Foglio(); riempi(f,r); x=foto(f); w=r.choice(['righe','colonne']); p,q=r.randrange(1,6),r.randrange(1,4)
    getattr(f,'inserisci_'+w)(p,q); getattr(f,'elimina_'+w)(p,q); y=foto(f)
    if x!=y: return f'inserisci/elimina {w} {p},{q}: {[(c,x[c],y[c]) for c in CELLE if x[c]!=y[c]][:2]}'
# "catena di 20.000 celle", nei due ordini di scrittura
def catena(m,r):
    f=m.Foglio(); n=20000
    for i in (range(2,n+1) if r.random()<.5 else range(n,1,-1)): f.metti(f'A{i}',f'=A{i-1}+1')
    f.metti('A1','1')
    if f.valore(f'A{n}')!=float(n): return 'catena: valore sbagliato'
# "di celle e intervalli contano solo i numeri": aggiungere un testo o una vuota non cambia l'aggregato
def saltano(m,r):
    f=m.Foglio(); v=[r.randrange(-3,9) for _ in range(3)]
    for i,x in enumerate(v): f.metti(f'A{i+1}',str(x))
    f.metti('A4','x'); f.metti('A5','=VERO'); g=r.choice(['SOMMA','MEDIA','CONTA','MIN','MAX'])
    f.metti('B1',f'={g}(A1:A3)'); f.metti('B2',f'={g}(A1;A2;A3)'); f.metti('B3',f'={g}(A1:A6)'); f.metti('B4',f'={g}(A4;A1;A5;A2;A6;A3)'); f.metti('B5',f'={g}(A6:A1)')
    y=[f.valore(f'B{i}') for i in range(1,6)]
    if len(set(map(repr,y)))>1: return f'{g} {v}: {y}'
NOMI={'ordine di scrittura':(ordine,1500,5),'annulla e ripeti':(annulla,1500,5),'inserisci ed elimina':(andata,1500,5),'catena nei due versi':(catena,4,20),'contano solo i numeri':(saltano,100,5)}
