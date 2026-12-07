"""Misura il comportamento del modello dalle sessioni salvate (chat_sessions/).

Uso: ``python scripts/analisi_taratura.py chat_sessions``

Scritto il 07/12/2026 per ritarare watchdog, tetti e prompt su Qwen4-35B-A3B:
pensiero per passo (traccia ``think`` dei messaggi dell'assistente), per fase,
tipo e tool; interruzioni del watchdog; esiti dei tool; motivi di fine turno;
dalla telemetria velocita', tetti toccati (``done_reason == "length"``) per
scopo della chiamata. Legge e basta.
"""
# ruff: noqa
# Script di misura scritto di getto e lanciato a mano sulle sessioni: le regole
# di stile del progetto valgono per il codice che gira, non per questo. Si
# lascia com'e' perche' il referto della taratura ne cita i numeri.
import json, glob, re, statistics as st, collections, sys, os
D = sys.argv[1] if len(sys.argv) > 1 else "chat_sessions"
def q(xs,p):
    xs=sorted(xs); 
    return xs[min(len(xs)-1,int(p*len(xs)))] if xs else None
rows=[]; tools=[]; turns=[]; calls=[]
for f in sorted(glob.glob(D+'/*.jsonl')):
    sid=os.path.basename(f)[:15]
    msgs=[json.loads(l) for l in open(f)]
    for m in msgs:
        if m.get('role')=='assistant':
            c=m.get('content') or ''
            th=re.findall(r'<think>(.*?)(?:</think>|$)',c,re.S)
            thtxt=''.join(th); ans=re.sub(r'<think>.*?(</think>|$)','',c,flags=re.S)
            t=m.get('think') if isinstance(m.get('think'),dict) else {}
            tc=m.get('tool_calls') or []
            rows.append(dict(sid=sid,think_chars=len(thtxt),ans=len(ans.strip()),thtxt=thtxt,ntc=len(tc),names=[x['function']['name'] for x in tc],forz=m.get('forzato'),**{('t_'+k):v for k,v in t.items()}))
        if m.get('role')=='tool':
            tools.append(dict(sid=sid,name=m.get('name'),ok=m.get('ok'),dur=m.get('duration_s'),hidden=m.get('hidden'),content=(m.get('content') or '')[:300]))
    tf=f[:-6]+'.telemetry.json'
    if os.path.exists(tf):
        for t in json.load(open(tf))['turn_telemetry']:
            turns.append(dict(sid=sid,reason=t.get('turn_reason'),steps=t.get('steps'),wall=t.get('turn_wall_ms'),cr=t.get('cruscotto'),q=t.get('qualita')))
            for c in t['calls']:
                c['sid']=sid; calls.append(c)
print('sessioni',len(set(r['sid'] for r in rows)),'msg assistant',len(rows),'tool results',len(tools),'turni',len(turns),'chiamate',len(calls))
tc=[r['think_chars'] for r in rows if r['think_chars']>0]
print('\n## pensiero (char) per messaggio con pensiero: n',len(tc),'mediana',st.median(tc),'p90',q(tc,.9),'p99',q(tc,.99),'max',max(tc),'tot',sum(tc))
print('messaggi senza pensiero', sum(1 for r in rows if r['think_chars']==0))
print('tot pensato',sum(r['think_chars'] for r in rows),'tot risposto',sum(r['ans'] for r in rows), 'rapporto', round(sum(r['think_chars'] for r in rows)/max(1,sum(r['ans'] for r in rows)),1))
pt=[r.get('t_pensato') for r in rows if r.get('t_pensato') is not None]
print('t_pensato (traccia) n',len(pt),'med',st.median(pt),'p90',q(pt,.9),'max',max(pt))
# per fase
for k in ['t_fase','t_tipo_effettivo','t_motivo_budget','t_usato','t_inviato','t_traduzione_livello']:
    g=collections.defaultdict(list)
    for r in rows:
        if 't_passo' in r: g[r.get(k)].append(r['think_chars'])
    print('\n##',k); 
    for a,v in sorted(g.items(),key=lambda x:-len(x[1])): print(' ',a,'n',len(v),'med',st.median(v),'p90',q(v,.9),'max',max(v))
# per tool chiamato
g=collections.defaultdict(list)
for r in rows:
    for n in set(r['names']) or {'(nessun tool)'}: g[n].append(r['think_chars'])
print('\n## pensiero per tool chiamato nello stesso passo')
for a,v in sorted(g.items(),key=lambda x:-len(x[1])): print(' ',a,'n',len(v),'med',st.median(v),'p90',q(v,.9))
print('\n## watchdog/chiusure')
print(collections.Counter((r.get('t_watchdog'),r.get('t_chiusura'),r.get('t_continuata')) for r in rows if 't_passo' in r))
print('budget vs pensato(token~char/3.6): sopra budget', sum(1 for r in rows if r.get('t_budget') and r['think_chars']/3.6>r['t_budget']), 'su', sum(1 for r in rows if r.get('t_budget')))
print('soglia', collections.Counter(r.get('t_soglia') for r in rows if 't_passo' in r).most_common(10))
print('ripensamenti', 'med', st.median([r.get('t_ripensamenti') or 0 for r in rows if 't_passo' in r]), 'oscillazione', sum(1 for r in rows if r.get('t_oscillazione')))
print('tool per passo', collections.Counter(r['ntc'] for r in rows))
print('lingua del pensiero (blocchi>200 char): ', collections.Counter('it' if len(re.findall(r'\b(il|che|non|della|per|sono)\b',r['thtxt']))>len(re.findall(r'\b(the|that|is|to|and|I)\b',r['thtxt'])) else 'en' for r in rows if r['think_chars']>200))
print('\n## tool')
g=collections.defaultdict(list)
for t in tools: g[t['name']].append(t['ok'])
for a,v in sorted(g.items(),key=lambda x:-len(x[1])): print(' ',a,'n',len(v),'ok',sum(1 for x in v if x),'ko',sum(1 for x in v if x is False))
print('\n## turni', collections.Counter(t['reason'] for t in turns))
print('passi per turno', sorted(t['steps'] or 0 for t in turns))
print('\n## chiamate')
print('outcome', collections.Counter(c.get('outcome') for c in calls), 'purpose', collections.Counter(c.get('purpose') for c in calls))
print('done_reason', collections.Counter((c.get('usage') or {}).get('done_reason') for c in calls))
u=[c['usage'] for c in calls if c.get('usage') and c['usage'].get('eval_ms')]
tps=[x['completion_tokens']/(x['eval_ms']/1000) for x in u if x.get('completion_tokens') and x['eval_ms']>0]
pps=[x['prompt_processed_tokens']/(x['prompt_eval_ms']/1000) for x in u if x.get('prompt_processed_tokens') and x.get('prompt_eval_ms') and x['prompt_processed_tokens']>500]
print('tok/s generazione med',round(st.median(tps),1),'p10',round(q(tps,.1),1),'p90',round(q(tps,.9),1))
print('tok/s prefill med',round(st.median(pps),1), 'n', len(pps))
ct=[x['completion_tokens'] for x in u if x.get('completion_tokens')]
print('completion tokens med',st.median(ct),'p90',q(ct,.9),'max',max(ct), 'a tetto(>=8000)', sum(1 for x in ct if x>=8000))
dr=[x['draft_accepted']/x['draft_n'] for x in u if x.get('draft_n')]
print('draft accept med',round(st.median(dr),2))
fo=[c['first_output_ms'] for c in calls if c.get('first_output_ms')]
print('first_output_ms med',st.median(fo),'p90',q(fo,.9))
wt=[c['wall_time_ms']/1000 for c in calls if c.get('wall_time_ms')]
print('wall s med',round(st.median(wt),1),'p90',round(q(wt,.9),1),'max',round(max(wt),1))
pr=[x['prompt_tokens'] for x in u if x.get('prompt_tokens')]
print('prompt tokens med',st.median(pr),'max',max(pr))
fs=[r.get('t_fattore_stima') for r in rows if r.get('t_fattore_stima')]
print('fattore_stima med',st.median(fs),'max',max(fs))
print('num_ctx usati',collections.Counter(c['config'].get('num_ctx') for c in calls), 'max_tokens',collections.Counter(c['config'].get('max_tokens') for c in calls), 'think', collections.Counter(str(c['config'].get('think')) for c in calls))
print('reasoning payload', collections.Counter(json.dumps(c.get('reasoning_control',{}).get('payload')) for c in calls))
g = collections.defaultdict(list)
for c in calls:
    u = c.get("usage") or {}
    g[c.get("purpose")].append((u.get("completion_tokens"), u.get("done_reason"), c["config"].get("max_tokens")))
print("\n## tetti toccati per scopo (completion, done_reason, max_tokens)")
for k, v in g.items():
    tagliate = [x for x in v if x[1] == "length"]
    print(" ", k, "chiamate", len(v), "tagliate", len(tagliate), tagliate[:5])
