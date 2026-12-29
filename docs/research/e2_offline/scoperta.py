# Esperimento 2: generatori e proprieta' su lavori giusti, sbagliati e difetti iniettati. Uso: scoperta.py compito...
import sys, json, subprocess, tempfile, shutil
from elenco import *
from controlla import sbagliate, QUI
IMG='agentic-harness-16c819f788-img'; G=Path(__file__).parent/'gen'
T=list(turni())
for c in sys.argv[1:]:
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); etichette={}
        for n in ('riferimento','alternativa'):
            p=QUI/c/f'{n}.py'
            if p.exists(): shutil.copy(p,d/f'0_{n}.py'); etichette[f'0_{n}']='giusto'
        for x in T:
            if x['compito']!=c: continue
            n=f"1_{x['gruppo']}_{x['turno']}"; shutil.copy(x['fine']/x['modulo'],d/f'{n}.py')
            ko=[e for e in x['giudizio'] if not e['ok'] and e['categoria'] not in('test','vincoli')]
            etichette[n]='giusto' if not ko else 'solo lento' if all(e['categoria']=='prestazioni' for e in ko) else 'sbagliato'
        for i,(nome,cod) in enumerate(sbagliate(c)):
            (d/f'2_{i:02}.py').write_text(cod,encoding='utf-8',newline='\n'); etichette[f'2_{i:02}']='iniettato: '+nome
        r=subprocess.run(['docker','run','--rm','--network','none','--memory','4g','-v',f'{G}:/g:ro','-v',f'{d}:/s:ro','-e','PYTHONDONTWRITEBYTECODE=1',IMG,'python','/g/motore.py',c,MODULI[c][:-3]],capture_output=True,text=True,encoding='utf-8',errors='replace')
        out=[json.loads(l[2:]) for l in r.stdout.splitlines() if l.startswith('@@')]
        if len(out)!=len(etichette): print('MANCANO',len(out),len(etichette),r.stderr[-600:])
        Path(f'scoperta_{c}.json').write_text(json.dumps([(n,etichette[n],e) for n,e in out],ensure_ascii=False,indent=1),encoding='utf-8')
        print('=====',c)
        for n,e in out:
            if 'guasto' in e: print(n,etichette[n],e); continue
            tr={k:(v['trovati'],v['primo']) for k,v in e.items() if v['trovati']}
            print(f'{n:28} {etichette[n][:45]:46}', tr or '-', {k:v['giri'] for k,v in e.items()} if n.startswith('0_rif') else '')
