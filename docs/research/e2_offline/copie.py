# Esperimento 1: rigiudica il lavoro prima e dopo la revisione, dove cambia. Uso: copie.py [gruppo...]
import sys, json, concurrent.futures as cf
from elenco import *
from controlla import giudica
IMG='agentic-harness-16c819f788-img'
def uno(a):
    x, fase = a
    g = giudica(x['compito'], x[fase], IMG, 900)
    ko = [c for c in g if not c['ok'] and c['categoria'] != 'test']
    n = len([c for c in g if c['categoria'] != 'test'])
    return dict(gruppo=x['gruppo'], turno=x['turno'], fase=fase, ok=n-len(ko), tot=n, ko=[(c['categoria'], c['nome'][:80]) for c in ko[:4]])
lavori=[]
for x in turni():
    if sys.argv[1:] and x['gruppo'] not in sys.argv[1:] or x['i'] is None: continue
    h=[impronta(x[f], x['modulo']) for f in ('prima','dopo','fine')]
    if h[0]==h[2]==h[1]: continue
    lavori += [(x,'prima')] + ([(x,'dopo')] if h[1]!=h[0] else []) + [(x,'fine')]
print(len(lavori),'giudizi', flush=True)
with cf.ThreadPoolExecutor(4) as ex, open('copie_%s.jsonl' % '_'.join(sys.argv[1:] or ['tutti']),'w',encoding='utf-8') as f:
    for r in ex.map(uno, lavori):
        f.write(json.dumps(r,ensure_ascii=False)+'\n'); f.flush(); print(r['gruppo'],r['turno'],r['fase'],f"{r['ok']}/{r['tot']}",r['ko'][:2],flush=True)
