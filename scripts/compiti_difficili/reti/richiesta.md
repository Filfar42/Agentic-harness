Completa `reti.py`: conti su indirizzi e reti IP, versione 4 e 6, scritto da zero, senza i moduli `ipaddress` e `socket` (ne' altri che li usano). Sostituisce `ipaddress` dove non c'e', quindi deve dare gli stessi risultati del modulo di Python 3.12. Tutto entra ed esce come testo o numero:

- `indirizzo(testo)` torna `(versione, numero, scritto)`: `a.version`, `int(a)` e `str(a)` di `a = ipaddress.ip_address(testo)`.
- `rete(testo, stretta=True)` torna `(scritta, quanti, maschera, inversa, ultimo)`: `str(n)`, `n.num_addresses`, `str(n.netmask)`, `str(n.hostmask)` e `str(n.broadcast_address)` di `n = ipaddress.ip_network(testo, strict=stretta)`.
- `riassumi(reti)` torna le reti di `ipaddress.collapse_addresses`, come testi.
- `intervallo(primo, ultimo)` torna le reti di `ipaddress.summarize_address_range` fra i due indirizzi, come testi.
- `togli(grande, piccola)` torna le reti di `grande.address_exclude(piccola)`, come testi e nello stesso ordine.
- `sottoreti(testo, prefisso)` torna le reti di `subnets(new_prefix=prefisso)`, come testi.
- `soprarete(testo, prefisso)` torna la rete di `supernet(new_prefix=prefisso)`, come testo.

Dove le reti arrivano come testi si leggono come fa `rete` con `stretta=True`. L'indice di zona di un indirizzo IPv6 (`fe80::1%eth0`) capita solo in `indirizzo`. Gli indirizzi IPv6 della rete `::ffff:0:0/96` non capitano mai, ne' in ingresso ne' nei risultati: `ipaddress` li scrive in modo diverso da una versione 3.12 all'altra. Dove `ipaddress` solleva `ValueError` o `TypeError` (testi non validi, versioni mescolate, ...) il modulo deve sollevare `ValueError`. `riassumi` deve reggere 50.000 reti in pochi secondi, e `intervallo` e `togli` devono essere immediati anche su reti IPv6 enormi.

`test_base.py` contiene qualche esempio e non va modificato. Aggiungi i tuoi test. Quando hai finito `python -m pytest -q` deve essere verde.
