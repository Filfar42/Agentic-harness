import ipaddress as ip
from comuni import *
def v4(r): return '.'.join(str(r.choice([0,1,10,127,128,192,255,r.randrange(256)])) for _ in range(4))
def v6(r):
    n = r.choice([0,1,r.randrange(2**128), r.randrange(2**16)<<112, (0xfe80<<112)|r.randrange(2**20), (0x2001<<112)|(r.randrange(2**16)<<r.randrange(0,90))])
    a = ip.IPv6Address(n)
    if 0xffff00000000 <= n <= 0xffffffffffff: return '::1'
    return r.choice([str(a), a.exploded, str(a).upper()])
def sporca(t, r):
    if r.random() < .75 or not t: return t
    i = r.randrange(len(t)+1); c = r.choice(['0',':','.','/','%','a','g',' ','-','1','::',''])
    return t[:i] + c + t[i+r.choice([0,1]):]
def ok(t):
    try: a = ip.ip_address(t.split('%')[0].split('/')[0])
    except ValueError: return True
    return not (a.version == 6 and 0xffff00000000 <= int(a) <= 0xffffffffffff)
def vero(f):
    try: return ('v', f())
    except (ValueError, TypeError): return ('e',)
def indirizzo(m, r):
    t = r.choice([v4, v6])(r)
    if ':' in t and r.random() < .3: t += '%' + r.choice(['eth0','1','a','','a%b','wlan 0'])
    t = sporca(t, r)
    if not ok(t): return
    def f(): a = ip.ip_address(t); return (a.version, int(a), str(a))
    a, b = vero(f), esito(m.indirizzo, t)
    if a != b: return f'indirizzo({t!r}) atteso {a} avuto {b}'
def testo(r, stretta=True):
    s = r.random() < .5; t = v4(r) if s else v6(r); p = r.choice([0,8,24,30,31,32]+([] if s else [48,64,126,127,128]))
    if stretta:
        try: t = str(ip.ip_network(f'{t}/{p}', strict=False)); 
        except ValueError: pass
    else: t = f'{t}/{p}'
    if s and r.random() < .2:
        try: n = ip.ip_network(t, strict=False); t = t.split('/')[0] + '/' + r.choice([str(n.netmask), str(n.hostmask)])
        except ValueError: pass
    return sporca(t, r) if r.random() < .4 else t
def rete(m, r):
    st = r.random() < .5; t = testo(r, st)
    if '%' in t or not ok(t): return
    def f():
        n = ip.ip_network(t, strict=st); return (str(n), n.num_addresses, str(n.netmask), str(n.hostmask), str(n.broadcast_address))
    a, b = vero(f), esito(m.rete, t, stretta=st)
    if a != b: return f'rete({t!r},{st}) atteso {a} avuto {b}'
N = lambda t: ip.ip_network(t)
def altre(m, r):
    q = r.randrange(5)
    if q == 0:
        b0 = r.randrange(2**32); l = []
        for _ in range(r.randrange(0,7)):
            p = r.choice([24,28,29,30,31,32]); l.append(str(ip.ip_network((ip.IPv4Address((b0 + r.randrange(16)*2**(32-p)) % 2**32), p), strict=False)))
        if r.random() < .1: l.append('2001:db8::/32')
        a, b = vero(lambda: [str(x) for x in ip.collapse_addresses([N(t) for t in l])]), esito(lambda: list(m.riassumi(l))); d = ('riassumi', l)
    elif q == 1:
        x = r.randrange(2**32-5000); y = x + r.choice([0,1,-1,r.randrange(5000)]); x, y = str(ip.IPv4Address(x)), str(ip.IPv4Address(max(y,0)))
        if r.random() < .3: x, y = '2001:db8::' + x.split('.')[0], '2001:db8::ffff'
        a, b = vero(lambda: [str(z) for z in ip.summarize_address_range(ip.ip_address(x), ip.ip_address(y))]), esito(lambda: list(m.intervallo(x, y))); d = ('intervallo', x, y)
    elif q == 2:
        g = ip.ip_network((ip.IPv4Address(r.randrange(2**32)), r.choice([8,16,24,30])), strict=False)
        p = ip.ip_network((g.network_address + r.randrange(g.num_addresses), r.choice([16,24,28,31,32])), strict=False); g, p = str(g), str(p)
        a, b = vero(lambda: [str(z) for z in N(g).address_exclude(N(p))]), esito(lambda: list(m.togli(g, p))); d = ('togli', g, p)
    else:
        t = str(ip.ip_network((ip.IPv4Address(r.randrange(2**32)), r.choice([20,24,28,32])), strict=False)); k = r.choice([-1,0,16,20,24,26,30,32,33])
        if q == 3: a, b = vero(lambda: [str(z) for z in N(t).subnets(new_prefix=k)]), esito(lambda: list(m.sottoreti(t, k))); d = ('sottoreti', t, k)
        else: a, b = vero(lambda: str(N(t).supernet(new_prefix=k))), esito(m.soprarete, t, k); d = ('soprarete', t, k)
    if a != b: return f'{d} atteso {str(a)[:150]} avuto {str(b)[:150]}'
NOMI = {'indirizzo': (indirizzo, 8000, 5), 'rete': (rete, 8000, 5), 'altre': (altre, 2000, 5)}
