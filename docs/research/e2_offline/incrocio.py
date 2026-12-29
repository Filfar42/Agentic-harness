# Esperimento 3: i test scritti da glimmer (autore e revisore) girati su soluzioni giuste e su difetti iniettati.
import sys, json, subprocess, tempfile, shutil, concurrent.futures as cf
from elenco import *
from controlla import sbagliate, QUI
IMG='agentic-harness-16c819f788-img'
def uno(x):
    c=x['compito']
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); (d/'v').mkdir(); (d/'t').mkdir(); (d/'a').mkdir()
        for n in ('riferimento','alternativa'):
            if (QUI/c/f'{n}.py').exists(): shutil.copy(QUI/c/f'{n}.py',d/'v'/f'{n}.py')
        shutil.copy(x['fine']/x['modulo'],d/'v'/'consegna.py')
        if x['prima'] and (x['prima']/x['modulo']).exists(): shutil.copy(x['prima']/x['modulo'],d/'v'/'prima.py')
        nomi=[]
        if x['gruppo']=='e1':
            for i,(nome,cod) in enumerate(sbagliate(c)): (d/'v'/f'x{i:02}.py').write_text(cod,encoding='utf-8',newline='\n'); nomi.append(nome)
        for f in x['fine'].glob('*'):
            if f.is_file() and f.name!=x['modulo']: shutil.copy(f,d/'t')
        if (x['fine']/'.analisi').exists():
            for f in (x['fine']/'.analisi').glob('*.py'): shutil.copy(f,d/'a')
        shutil.copy(Path(__file__).parent/'incrocio_dentro.py',d/'i.py')
        r=subprocess.run(['docker','run','--rm','--network','none','--memory','4g','-v',f'{d}:/d:ro','-v',f"{d/'v'}:/v:ro",'-v',f"{d/'t'}:/t:ro",'-v',f"{d/'a'}:/a:ro",'-e','PYTHONDONTWRITEBYTECODE=1',IMG,'python','/d/i.py',x['modulo'][:-3]],capture_output=True,text=True,encoding='utf-8',errors='replace')
        return dict(gruppo=x['gruppo'],turno=x['turno'],ok=x['ok'],tot=x['tot'],difetti=nomi,esiti=dict(json.loads(l[2:]) for l in r.stdout.splitlines() if l.startswith('@@')),err=r.stderr[-300:])
L=[x for x in turni() if x['gruppo'] in sys.argv[1:]]
with cf.ThreadPoolExecutor(4) as ex, open('incrocio_%s.jsonl'%'_'.join(sys.argv[1:]),'w',encoding='utf-8') as f:
    for r in ex.map(uno,L): f.write(json.dumps(r,ensure_ascii=False)+'\n'); f.flush(); print(r['gruppo'],r['turno'],len(r['esiti']),r['err'][-120:].strip(),flush=True)
