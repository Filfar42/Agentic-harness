import random
import re
import sys
import warnings

sys.path.insert(0, "/giudice")
from comune import caso, esito, fine, vietati

warnings.simplefilter("ignore")
vietati("motore.py", {"re", "sre_parse", "sre_compile", "sre_constants", "_sre", "fnmatch", "importlib"})


def vero(s, t):
    m = re.search(s, t)
    return m and (m.start(), m.end(), m.groups())


def prova(cat, s, t, secondi=5):
    from motore import cerca
    caso(cat, f"{s!r} su {t[:60]!r}", esito(lambda: vero(s, t), (re.error,)), lambda: cerca(s, t), secondi=secondi)


FISSI = {
    "base": [("a.c", "xxabc"), ("a.c", "a\nc"), (r"\d+\.\d*", "v 12."), ("[^a-c]+", "abcxyz"), ("[]a]+", "x]a]"),
             ("[a-]+", "b-a-"), (r"[\w.-]+", "!a.b-c"), (r"[^\d\s]+", "1 ab2"), ("", "abc"), ("a||b", "b"),
             (r"\[x\]", "a[x]"), (r"[\]\\]+", "a]\\"), ("a{2}", "aaa"), ("a{", "a{"), ("a{1", "a{1"), ("a{,}", "aaa"),
             ("x{,2}y", "xxxy"), ("a{1,2}{2}", "aaaa"), (r"[\n\t]", "a\tb"), ("{", "{"), ("a{x}", "a{x}"), ("]", "]"),
             (r"\x41", "A"), (r"[a\-z]+", "b-z"), ("[a-\\d]", "a")],
    "quantificatori": [("a*?b", "aaab"), ("a+?", "aaa"), ("a??b", "ab"), ("a{2,3}?", "aaaa"), ("(a|ab)(c|bcd)(d*)", "abcd"),
                       ("(a+)+b", "aaab"), ("(?:a|ab)*c", "aababc"), ("a**", "a"), ("a+*", "a"), ("a{3,2}", "aaa"),
                       ("*a", "a"), ("(?:)*", "a"), ("^*", "a"), ("a?" * 12 + "a" * 12, "a" * 12), (".*foo", "foofoo"),
                       (".*?foo", "xfoofoo"), ("(?:a{0,2}b)+", "aabab"), ("a*+b", "aab"), ("a++b", "aab"), ("(?>a*)a", "aa")],
    "gruppi": [("(a)*", "aaa"), ("(a|b)*", "abab"), ("(?:(a)|b)*", "ab"), ("(?:(a)|(b))*", "aba"), ("((a)|b)*", "ab"),
               ("(a*)*", "aa"), ("(a*)+", "aa"), ("(a*?)*b", "aab"), ("(?:(a)?b)*", "abb"), ("(a)?(b)?c", "bc"),
               ("((a)(b)?)+", "aba"), ("(?P<x>a)(?P<y>b)", "ab"), ("(?P<x>a)(?P<x>b)", "ab"), ("(?P<1a>a)", "a"),
               ("()", "a"), ("(|a)+", "aa"), ("(a|)+", "aa"), ("(?:(x)|(y)|z)+", "xyz"), ("(a(b)?)+?c", "abac"),
               ("(?:a(b)?)*", "aba"), ("((a?)*)*", "aa"), ("(a?)*?b", "aab"), ("(?:(a)|b){2}", "ab")],
    "riferimenti": [(r"(a+)\1", "aaaa"), (r"(a)?\1b", "b"), (r"(?P<q>['\"]).*?(?P=q)", "x 'a\"b' c"), (r"\1(a)", "aa"),
                    (r"(a)\2", "aa"), (r"(?:(a)|b)\1", "ba"), (r"(?i)(a)\1", "aA"), (r"(\w)(\w)\2\1", "xabbay"),
                    (r"(a\1)", "aa"), (r"(?P=x)a", "a"), (r"(a*)b\1", "aabaa"), (r"((a)|b)+\2", "aba"), (r"(.)(.)(.)\3\2\1", "abccba")],
    "intorno": [("a(?=b)", "aab"), ("a(?!b)", "abac"), ("(?<=a)b", "bab"), ("(?<!a)b", "abb"), ("(?=(a+))a*b\\1", "baaabac"),
                ("(?!(a))b", "b"), ("(?<=a|bc)x", "bcx"), ("(?<=ab|cd)x", "cdx"), ("(?<=a+)b", "aab"), ("(?<=(a))b", "ab"),
                (r"(?=.*\d)(?=.*[a-z])\w{4}", "!!ab1c"), ("(?<=^)a", "a"), ("(?:(?=(a))a)+", "aa"), (r"(?<!\d)\d{2}(?!\d)", "123 45"),
                ("(?=a)*b", "b"), ("(?<=a{2})b", "aab"), (r"(a)(?<=\1)b", "ab")],
    "ancore": [("^a", "ba"), ("a$", "a\n"), ("a$", "a\n\n"), (r"a\Z", "a\n"), (r"\Aa", "a"), (r"\bab\b", "cab ab"), (r"\B.", "ab"),
               ("(?m)^b$", "a\nb\nc"), ("(?m)$", "a\nb"), ("(?m)^", "\n"), ("(?s)a.b", "a\nb"), ("(?i)AbC", "xabc"),
               ("(?i)[a-c]+", "ABCD"), ("(?i)[^a]", "Ab"), ("(?is)A.B", "a\nb"), ("a(?i)b", "ab"), (r"\b", ""), (r"\B", ""),
               ("$", "a\n"), ("^$", ""), ("(?mi)^B", "a\nb"), (r"(?m)a\Z", "a\nb"), ("^^a", "a")],
    "non_validi": [("(", ""), (")", ""), ("a)", "a"), ("[a", "a"), ("[b-a]", "a"), ("(?P<a", "a"), ("(?z)", "a"), ("+", "a"),
                   ("a|*", "a"), ("\\", "a"), ("(?P<>a)", "a"), ("(?", "a"), (r"\q", "q"), ("[]", "a"), ("(?<a)", "a"),
                   (r"(?P=n)", "a"), ("(?<=a*)b", "b"), ("[\\d-z]", "a"), ("(?i", "a"), ("x{2,1}", "xx"), (r"\8", "8")],
}
for cat, prove in FISSI.items():
    for s, t in prove:
        prova(cat, s, t)
for s, t in [("a*b", "a" * 100_000 + "b"), ("(?:ab|c)+", "abc" * 33_000), ("(a|b)*c", "ab" * 30_000 + "c"), (".*x", "y" * 3_000),
             ("a*?b", "a" * 100_000 + "b"), (r"(\w+\s)+", "ab " * 30_000), ("x", "y" * 100_000 + "x")]:
    prova("lunghi", s, t, secondi=20)

r = random.Random(7)


def atomo(p, n):
    k = r.random()
    if k < .45 or p <= 0:
        return r.choice(["a", "b", "c", ".", "[ab]", "[^a]", r"\w", r"\b", "^", "$"])
    if k < .7:
        n[0] += 1
        return "(" + alternativa(p - 1, n) + ")"
    if k < .82:
        return "(?:" + alternativa(p - 1, n) + ")"
    if k < .92:
        return r.choice(["(?=", "(?!"]) + alternativa(p - 1, n) + ")"
    return "\\" + str(r.randint(1, n[0])) if n[0] else "a"


def alternativa(p, n):
    rami = []
    for _ in range(r.choice([1, 1, 2])):
        pezzi = []
        for _ in range(r.randint(0 if p < 2 else 1, 3)):
            a = atomo(p, n)
            q = r.choice(["", "", "", "*", "+", "?", "{1,2}", "*?", "+?", "??", "{2}"])
            pezzi.append(a + q)
        rami.append("".join(pezzi))
    return "|".join(rami)


for _ in range(1500):
    s = alternativa(3, [0])
    prova("casuali", s, "".join(r.choice("abc\n" if r.random() < .1 else "abc") for _ in range(r.randint(0, 9))), secondi=3)
fine()
