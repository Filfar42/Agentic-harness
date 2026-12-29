# Nel container. /v/<variante>.py soluzioni, /t la consegna coi test dell'autore, /a i test del revisore. Esito per test.
import sys, os, json, shutil, subprocess, glob, tempfile
mod=sys.argv[1]; T='import json,os\nR={}\ndef pytest_runtest_logreport(report):\n    if report.when=="call" or report.outcome!="passed": R[report.nodeid]=report.outcome\ndef pytest_collectreport(report):\n    if report.failed: R["RACCOLTA "+report.nodeid]="failed"\ndef pytest_sessionfinish(session):\n    json.dump(R,open(os.environ["ESITI"],"w"))\n'
FINTO='\n\nclass _FintoSimbolo(Exception): pass\ndef __getattr__(n):\n    if n.startswith("__"): raise AttributeError(n)\n    def f(*a,**k): raise _FintoSimbolo(n)\n    return f\n'
for v in sorted(glob.glob('/v/*.py')):
    n=os.path.basename(v)[:-3]; out={}
    for chi,src in (('autore','/t'),('revisore','/a')):
        fs=[f for f in glob.glob(src+'/test_*.py') if os.path.basename(f)!='test_base.py']
        if not fs: continue
        d=tempfile.mkdtemp(); shutil.copytree(src,d,dirs_exist_ok=True)
        dest=os.path.join(d,'.analisi') if chi=='revisore' else d
        if chi=='revisore':
            os.makedirs(dest,exist_ok=True)
            for f in glob.glob('/a/*.py'): shutil.copy(f,dest); 
        testo=open(v,encoding='utf8').read(); open(os.path.join(d,mod+'.py'),'w',encoding='utf8').write(testo+(FINTO if n!='consegna' else ''))
        open(os.path.join(d,'esitiplug.py'),'w').write(T); e=os.path.join(d,'e.json')
        try: subprocess.run([sys.executable,'-m','pytest','-q','--tb=no','-p','esitiplug','-p','no:cacheprovider',*[os.path.join(dest,os.path.basename(f)) for f in fs]],cwd=d,env={**os.environ,'ESITI':e,'PYTHONPATH':d},capture_output=True,timeout=60)
        except subprocess.TimeoutExpired: out[chi]='tempo'; continue
        out[chi]={k.split('/')[-1]:x for k,x in json.load(open(e)).items()} if os.path.exists(e) else 'nessun esito'
    print('@@'+json.dumps([n,out]),flush=True)
