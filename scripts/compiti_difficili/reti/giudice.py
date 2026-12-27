import re
import sys

sys.path.insert(0, "/giudice")
import riferimento as rif
from comune import caso, esito, fine, seme, vietati

vietati("reti.py", {"ipaddress", "socket", "_socket", "importlib", "urllib", "asyncio", "http", "ssl"})


# Gli IPv6 "mappati" su IPv4 si scrivono in modo diverso secondo la versione minore di 3.12.
MAPPATO = re.compile(r"::ffff:(?:[0-9]+\.|[0-9a-f]{1,4}:[0-9a-f]{1,4}(?![0-9a-f:]))")


def prova(cat, nome, *args, secondi=5):
    atteso = esito(lambda: getattr(rif, nome)(*args), (ValueError,))
    if MAPPATO.search(f"{args} {atteso}".lower()):
        return

    def nostro():
        import reti
        return getattr(reti, nome)(*args)
    dato = repr(args) if len(repr(args)) < 260 else "grande"
    caso(cat, f"{nome}{dato}", atteso, nostro, secondi=secondi)


for t in ["0.0.0.0", "255.255.255.255", "1.2.3", "1.2.3.4.5", "01.2.3.4", "1.2.3.00", "1.2.3.0", "1.2.3.256", "1.2.3.1000", "1..2.3", "1.2.3.", " 1.2.3.4", "1.2.3.4 ", "+1.2.3.4", "-1.2.3.4", "1.2.3.a", "", "1", "1.2.3.4/32", "1.2.3.4%a", "0x1.2.3.4",
          "::", "::1", "1::", "1::1", ":::", "::1::", "1:2:3:4:5:6:7:8", "1:2:3:4:5:6:7", "1:2:3:4:5:6:7:8:9", "1:2:3:4:5:6:7::", "::2:3:4:5:6:7:8", "1::3:4:5:6:7:8", "1:2:3:4:5:6:7:8::", "::1:2:3:4:5:6:7:8", ":1:2:3:4:5:6:7", "1:2:3:4:5:6:7:", ":", "1:", ":1",
          "::1:", "::12345", "::g", "ABCD::EF", "0001::0", "1:0:0:2:0:0:0:3", "1:0:0:2:0:0:3:4", "0:1:0:1:0:1:0:1", "0:0:1:0:0:0:0:0", "1:0:2:3:4:5:6:7", "::1.2.3.4", "::fffe:1.2.3.4", "1::ffff:1.2.3.4", "1.2.3.4::", "1:2:3:4:5:6:1.2.3.4", "1:2:3:4:5:6:7:1.2.3.4", "::1.2.3", "::1.2.3.04", "::1.2.3.4:5",
          "1:2:3:4:5:1.2.3.4", "fe80::1%eth0", "fe80::1%", "fe80::1%a%b", "::%1", "%eth0", "::1%a/64", "::1/128", "::-1", "::+1", ":: 1", "::0x1", "1:2:3:4::5:6:7:8", "1::2::3"]:
    prova("indirizzo", "indirizzo", t)
for t in ["10.0.0.0/8", "10.0.0.1/8", "10.0.0.1", "0.0.0.0/0", "10.0.0.0/33", "10.0.0.0/-1", "10.0.0.0/", "10.0.0.0/8/8", "10.0.0.0/08", "10.0.0.0/255.0.0.0", "10.0.0.0/0.255.255.255", "10.0.0.0/255.0.255.0", "10.0.0.0/0.0.0.0", "10.0.0.0/255.255.255.255", "10.0.0.0/0.0.0.255",
          "10.0.0.0/255.255.255.1", "0.0.0.0/255.255.255.255", "10.0.0.128/25", "10.0.0.127/25", "10.0.0.0/ 8", "10.0.0.0/+8", "10.0/16", "10.0.0.0/a", "10.0.0.0/128.0.0.0", "10.0.0.0/127.255.255.255", "10.0.0.0/255.255.255.01", "10.0.0.0/33.0.0.0",
          "::/0", "::1/64", "2001:db8::/32", "2001:db8::/129", "::1", "2001:db8::/ffff::", "::/064", "2001:db8::8000:0/97", "::fffe:1.2.3.0/120", "/8", "a/8", "::/"]:
    prova("rete", "rete", t)
    prova("rete", "rete", t, False)
R = [[], ["10.0.0.0/8"], ["10.0.0.0/25", "10.0.0.128/25"], ["10.0.0.128/25", "10.0.1.0/25"], ["10.0.0.0/8", "10.1.0.0/16"], ["10.1.0.0/16", "10.0.0.0/8", "10.0.0.0/8"], ["10.0.0.0/32", "10.0.0.1/32", "10.0.0.2/31", "10.0.0.4/30"], ["10.0.0.1", "10.0.0.2", "10.0.0.3"],
     ["0.0.0.0/1", "128.0.0.0/1"], ["::/1", "8000::/1"], ["10.0.0.0/8", "::/8"], ["10.0.0.1/8"], ["::1", "::2", "::3"], ["1.0.0.0/24", "1.0.3.0/24", "1.0.1.0/24", "1.0.2.0/24"], ["x"]]
for reti in R:
    prova("riassumi", "riassumi", reti)
for a, b in [("10.0.0.0", "10.0.0.255"), ("10.0.0.1", "10.0.0.254"), ("10.0.0.5", "10.0.0.5"), ("10.0.0.5", "10.0.0.4"), ("0.0.0.0", "255.255.255.255"), ("0.0.0.1", "255.255.255.255"), ("0.0.0.0", "255.255.255.254"), ("::", "::ffff"), ("::", "ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff"),
             ("::1", "ffff:ffff:ffff:ffff:ffff:ffff:ffff:fffe"), ("1.2.3.4", "::ffff"), ("0.0.0.0", "0.0.0.0"), ("255.255.255.255", "255.255.255.255"), ("a", "1.2.3.4")]:
    prova("intervallo", "intervallo", a, b)
for a, b in [("10.0.0.0/8", "10.0.0.0/8"), ("10.0.0.0/30", "10.0.0.2/32"), ("10.0.0.0/30", "10.0.0.1/32"), ("10.0.0.0/8", "10.200.3.0/24"), ("10.0.0.0/24", "10.0.1.0/24"), ("10.0.0.0/24", "10.0.0.0/8"), ("0.0.0.0/0", "255.255.255.255"), ("::/0", "::1"), ("::/0", "10.0.0.0/8"),
             ("2001:db8::/32", "2001:db8:ffff::/48"), ("10.0.0.1/8", "10.0.0.0/9")]:
    prova("togli", "togli", a, b)
for t, p in [("10.0.0.0/30", 32), ("10.0.0.0/30", 30), ("10.0.0.0/30", 29), ("10.0.0.0/30", 33), ("10.0.0.1/32", 32), ("10.0.0.1/32", 24), ("10.0.0.1/32", 40), ("0.0.0.0/0", 3), ("::/0", 2), ("::/126", 128), ("10.0.0.0/24", 0), ("10.0.0.0/24", -1), ("0.0.0.0/0", 0), ("::/0", 5), ("10.0.1.0/24", 23), ("10.0.1.0/24", 24),
             ("10.0.1.0/24", 25), ("ff00::/8", 1)]:
    if p < 0 or p > 20 or ":" in t:
        prova("sottoreti", "sottoreti", t, p)
    prova("soprarete", "soprarete", t, p)
r = seme(20261227)
for i in range(1500):
    v = r.choice([4, 4, 6])
    bit = 32 if v == 4 else 128
    base = r.getrandbits(bit) & r.choice([-1, -1 << 8, -1 << 16]) if r.random() < .5 or v == 4 else sum(r.choice([0, 0, r.getrandbits(16)]) << k for k in range(0, 128, 16))
    base &= (1 << bit) - 1
    scritto = str(rif.ip_address(base) if v == 4 else rif.ipaddress.IPv6Address(base))
    t = i % 5
    if t == 0:
        if v == 6 or r.random() < .5:
            scritto = str((rif.ipaddress.IPv6Address if v == 6 else rif.ipaddress.IPv4Address)(base).exploded)
        k = r.randrange(len(scritto) + 1)
        if r.random() < .6:
            scritto = scritto[:k] + r.choice(["0", ":", "::", ".", "", "f", "/", "1"]) + scritto[k + r.randint(0, 3):]
        prova("casuali_indirizzo", "indirizzo", scritto)
    elif t == 1:
        p = r.randint(0, bit)
        m = str(rif.ipaddress.IPv4Address((0xffffffff << (32 - p)) & 0xffffffff)) if v == 4 and r.random() < .4 else str(p)
        prova("casuali_rete", "rete", f"{scritto}/{m}", r.random() < .3)
    elif t == 2:
        cima = r.randint(bit - 6, bit)
        reti = []
        for _ in range(r.randint(1, 14)):
            p = r.randint(cima - 2, bit)
            n = (base >> 6 << 6 | r.getrandbits(6)) >> (bit - p) << (bit - p)
            reti.append(f"{(rif.ipaddress.IPv4Address if v == 4 else rif.ipaddress.IPv6Address)(n)}/{p}")
        prova("casuali_riassumi", "riassumi", reti)
    elif t == 3:
        altro = min((1 << bit) - 1, base + r.choice([r.getrandbits(5), r.getrandbits(20), r.getrandbits(bit)]))
        prova("casuali_intervallo", "intervallo", scritto, str((rif.ipaddress.IPv4Address if v == 4 else rif.ipaddress.IPv6Address)(altro)))
    else:
        p = r.randint(0, bit)
        q = r.randint(p, bit)
        tipo = rif.ipaddress.IPv4Address if v == 4 else rif.ipaddress.IPv6Address
        prova("casuali_togli", "togli", f"{tipo(base >> (bit - p) << (bit - p))}/{p}", f"{tipo(base >> (bit - q) << (bit - q))}/{q}")
prova("prestazioni", "riassumi", [f"10.{r.randrange(4)}.{r.randrange(256)}.{r.randrange(256)}" for _ in range(50_000)], secondi=20)
prova("prestazioni", "riassumi", [f"2001:db8::{i:x}" for i in range(50_000)], secondi=20)
fine()
