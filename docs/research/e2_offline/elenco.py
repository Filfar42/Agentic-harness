# Per ogni turno: il modulo prima della revisione, subito dopo, e alla consegna. Sola lettura.
import json, hashlib, sys
from pathlib import Path
sys.path.insert(0, r'C:\Progetti_f.farina\e1-prova\scripts\compiti_difficili')
from controlla import MODULI
V = Path(r'C:\Users\f.farina\AppData\Local\Temp\claude\s\724762418212\scratchpad')
RADICI = {'e1': Path(r'C:\Progetti_f.farina\e1-esiti'), 'dif': V/'dif', 'base': V/'dif_base', 'mod': V/'dif_mod'}

def impronta(d, m):
    p = d/m
    return hashlib.md5(p.read_bytes()).hexdigest()[:8] if p.exists() else None

def turni():
    for r, base in RADICI.items():
        for d in sorted(base.glob('[0-9]_*')):
            t = d.name.split('_')[1]
            if not (d/'giudizio.json').exists() or not (d/'eventi.jsonl').exists():
                continue
            ev = [json.loads(l) for l in (d/'eventi.jsonl').open(encoding='utf-8')]
            g = json.loads((d/'giudizio.json').read_text(encoding='utf-8'))
            i = next((k for k, e in enumerate(ev) if e.get('nome') == 'revisore' and e['tipo'] == 'tool'), None)
            prima = dopo = None
            if i is not None:
                R = ev[i]['passo']
                tocca = 'ATTENZIONE: durante' in str(ev[i]['risultato'])
                n = [(int(p.name.split('passo')[1]), p) for p in sorted((d/'copie').iterdir())]
                prima = [p for k, p in n if k < R or (k == R and not tocca)][-1]
                dopo = ([p for k, p in n if k == R] or [prima])[-1] if tocca else prima
            yield dict(tocca='ATTENZIONE: durante' in str(ev[i]['risultato']) if i is not None else False, gruppo=r, turno=d.name, compito=t, modulo=MODULI[t], dir=d, prima=prima, dopo=dopo,
                       fine=d/'consegna', ok=sum(x['ok'] for x in g), tot=len(g), giudizio=g, eventi=ev, i=i)

if __name__ == '__main__':
    for x in turni():
        h = [impronta(p, x['modulo']) if p else None for p in (x['prima'], x['dopo'], x['fine'])]
        print(x['gruppo'], x['turno'], f"{x['ok']}/{x['tot']}", h, 'TOCCATO' if h[0] != h[1] else '', 'CORRETTO DOPO' if h[1] != h[2] else '')
