import struct
from comuni import *
INT = {'b':8,'B':8,'h':16,'H':16,'i':32,'I':32,'l':64,'L':64,'q':64,'Q':64,'n':64,'N':64,'P':64}
def valore(c, r):
    if c in INT:
        n = INT[c]
        v = r.choice([0,1,-1,2**(n-1)-1,2**(n-1),-2**(n-1),-2**(n-1)-1,2**n-1,2**n,r.randrange(-2**(n-1),2**n)])
        if c == 'P': v = abs(v)
        return v if r.random() < .93 else r.choice([True, 1.5, None, 'a', b'a'])
    if c in 'efd':
        return r.choice([0.0,-0.0,1.5,float('inf'),float('-inf'),float('nan'),65504.0,65519.99,65520.0,3.4028235e38,3.5e38,1e-45,5e-324,2.0**-24,2.0**-25,r.uniform(-1e5,1e5),r.random()*10**r.randrange(-50,50),r.randrange(-10**6,10**6),10**400,True,None,'x'])
    if c == '?': return r.choice([True,False,0,1,2,None,'',b'x',0.0])
    if c == 'c': return r.choice([b'a',b'\x00',b'',b'ab','a',1])
    return r.choice([b'',b'a',b'ciao',b'x'*300,'ciao',None,3])
def formato(r):
    out, val = r.choice(['','','@','=','<','>','!']), []
    pre = out
    for _ in range(r.randrange(0,5)):
        c = r.choice('xcbB?hHiIlLqQnNefdspP')
        n = r.choice(['','','','0','1','2','3','7']) 
        if c == 'p' and n == '0': n = '2'
        if c in 'sp' and r.random()<.1: n = '260'
        out += r.choice(['','',' ']) + n + c
        k = 1 if n == '' else int(n)
        if c == 'x': continue
        val += [valore(c, r) for _ in range(1 if c in 'sp' else k)]
    if r.random() < .05: out += r.choice(['3','z',' ','<'])
    if r.random() < .05 and val: val.pop()
    return out, val
def vero(f, *a):
    try: return ('v', f(*a))
    except (struct.error, OverflowError): return ('e',)
def pack(m, r):
    f, v = formato(r)
    try: a = vero(struct.pack, f, *v)
    except TypeError: return
    b = esito(m.impacchetta, f, *v)
    if a != b: return f'impacchetta({f!r}, {v!r}) atteso {a} avuto {b}'
def unpack(m, r):
    f, _ = formato(r); a = vero(struct.calcsize, f); b = esito(m.dimensione, f)
    if a != b: return f'dimensione({f!r}) atteso {a} avuto {b}'
    if a[0] == 'v':
        n = max(0, a[1] + r.choice([0]*9+[1,-1])); d = bytes(r.choice([0,1,127,128,255,r.randrange(256)]) for _ in range(n))
        a = vero(struct.unpack, f, d); b = esito(m.spacchetta, f, d)
        if norma(a) != norma(b): return f'spacchetta({f!r}, {d!r}) atteso {a} avuto {b}'
NOMI = {'impacchetta': (pack, 6000, 5), 'spacchetta': (unpack, 6000, 5)}
