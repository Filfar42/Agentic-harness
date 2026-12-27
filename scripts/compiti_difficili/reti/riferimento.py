import functools
import ipaddress
from ipaddress import ip_address, ip_network


def _errori(f):
    @functools.wraps(f)
    def g(*args, **k):
        try:
            return f(*args, **k)
        except TypeError as e:
            raise ValueError(str(e)) from None
    return g


@_errori
def indirizzo(testo):
    a = ip_address(testo)
    return a.version, int(a), str(a)


@_errori
def rete(testo, stretta=True):
    n = ip_network(testo, strict=stretta)
    return str(n), n.num_addresses, str(n.netmask), str(n.hostmask), str(n.broadcast_address)


@_errori
def riassumi(reti):
    return [str(n) for n in ipaddress.collapse_addresses(map(ip_network, reti))]


@_errori
def intervallo(primo, ultimo):
    return [str(n) for n in ipaddress.summarize_address_range(ip_address(primo), ip_address(ultimo))]


@_errori
def togli(grande, piccola):
    return [str(n) for n in ip_network(grande).address_exclude(ip_network(piccola))]


@_errori
def sottoreti(testo, prefisso):
    return [str(n) for n in ip_network(testo).subnets(new_prefix=prefisso)]


@_errori
def soprarete(testo, prefisso):
    return str(ip_network(testo).supernet(new_prefix=prefisso))
