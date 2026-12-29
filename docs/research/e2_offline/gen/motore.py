# Gira nel container: /g questa cartella, /s/<nome>.py le soluzioni. Uso: motore.py compito modulo [semi]
import sys, json, importlib.util, random, signal, time, glob, os
sys.path.insert(0, '/g'); sys.setrecursionlimit(3000)
compito, modulo = sys.argv[1], sys.argv[2]
prove = importlib.import_module(compito)     # prove.NOMI: {nome: funzione(mod, rng) -> None o testo del difetto}
class Tempo(BaseException): pass
def suona(*_): raise Tempo
signal.signal(signal.SIGALRM, suona)
def carica(p):
    for k in [k for k in sys.modules if k == modulo]: del sys.modules[k]
    s = importlib.util.spec_from_file_location(modulo, p); m = importlib.util.module_from_spec(s); sys.modules[modulo] = m
    s.loader.exec_module(m); return m
def una(p):
    try: m = carica(p)
    except BaseException as e: return {'guasto': repr(e)[:200]}
    out = {}
    for nome, (f, giri, limite) in prove.NOMI.items():
        rng = random.Random(20261229); trovati = 0; primo = None; es = ''; fine = time.monotonic() + 60; k = 0
        for k in range(1, giri + 1):
            if time.monotonic() > fine: break
            signal.setitimer(signal.ITIMER_REAL, limite)
            try: d = f(m, rng)
            except Tempo: d = f'oltre {limite} s'
            except Exception as e: d = f'crollo {type(e).__name__}: {str(e)[:150]}'
            finally: signal.setitimer(signal.ITIMER_REAL, 0)
            if d:
                trovati += 1
                if primo is None: primo, es = k, str(d)[:500]
                if trovati >= 20: break
        out[nome] = {'giri': k, 'trovati': trovati, 'primo': primo, 'es': es}
    return out
for p in sorted(glob.glob('/s/*.py')):
    # un processo per soluzione: thread e stato non passano dall'una all'altra
    r, w = os.pipe(); pid = os.fork()
    if pid == 0:
        os.close(r); sys.stdout = open(os.devnull, 'w')
        try: d = una(p)
        except BaseException as e: d = {'guasto': repr(e)[:200]}
        with os.fdopen(w, 'w') as f: json.dump(d, f)
        os._exit(0)
    os.close(w)
    with os.fdopen(r) as f: t = f.read()
    os.waitpid(pid, 0)
    print('@@' + json.dumps([os.path.basename(p)[:-3], json.loads(t or '{"guasto":"processo morto"}')]), flush=True)
