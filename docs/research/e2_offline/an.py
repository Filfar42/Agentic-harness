import json,sys
tot={}
R=[json.loads(l) for l in open(sys.argv[1],encoding='utf-8')]
K=('autore','revisore')
S={k:dict(test=0,falsi=0,opere=0,opere_falsi=0) for k in K}
for r in R:
    e=r['esiti']; giuste=[v for v in ('riferimento','alternativa') if v in e]; mut=[v for v in e if v[0]=='x']
    riga=[]
    for k in K:
        o={v:e[v].get(k) for v in e}
        if not isinstance(o.get('riferimento'),dict): riga.append(f'{k}: {o.get("riferimento")}'); continue
        rif=o['riferimento']; falsi=[t for t in rif if all(isinstance(o[g],dict) and o[g].get(t)=='failed' for g in giuste)]
        validi=[t for t in rif if all(isinstance(o[g],dict) and o[g].get(t)=='passed' for g in giuste)]
        # i test validi (verdi sulle soluzioni giuste): quanti mutanti uccidono, e la consegna?
        uccisi=[m for m in mut if (not isinstance(o[m],dict)) or any(o[m].get(t)=='failed' for t in validi)]
        cons=o.get('consegna'); rossi=[t for t in validi if isinstance(cons,dict) and cons.get(t)=='failed']
        rossitutti=[t for t in rif if isinstance(cons,dict) and cons.get(t)=='failed']
        S[k]['test']+=len(rif); S[k]['falsi']+=len(falsi); S[k]['opere']+=1; S[k]['opere_falsi']+=bool(falsi)
        riga.append(f'{k}: {len(rif)} test, {len(falsi)} rossi su tutte le giuste, {len(validi)} validi, difetti presi {len(uccisi)}/{len(mut)}, rossi su consegna {len(rossitutti)} di cui veri {len(rossi)}')
    print(r['gruppo'],r['turno'],'OK' if r['ok']==r['tot'] else f"KO {r['ok']}/{r['tot']}",'|',' | '.join(riga))
print(S)
