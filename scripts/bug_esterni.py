"""Riproduzioni ridotte. Le revisioni e i digest sono in docs/research/external/repos.json."""

import hashlib
import json
import tempfile
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/research/external"
REPOS = json.loads((DATA / "repos.json").read_text())
TESTS = {
    "dotenv": (
        "Nel parser dotenv, se dopo = ci sono spazi e poi un commento, il valore non quotato deve essere vuoto. Conserva # letterale quando non è preceduto da spazi.",
        """from io import StringIO
from envparse import parse_stream

def parse(text):
    return [(b.key, b.value) for b in parse_stream(StringIO(text)) if b.key]
""",
        """def test_comment():
    assert parse('HOST= # unset') == [('HOST', '')]
""",
        r"""def test_tab():
    assert parse('X=\t# off') == [('X', '')]
def test_hash():
    assert parse('RAW=#blue') == [('RAW','#blue')]
def test_multiline():
    assert parse('A=  # off\r\nB=2\n') == [('A',''),('B','2')]
def test_embedded():
    assert parse('X=ab#cd # note') == [('X','ab#cd')]
def test_quoted():
    assert parse('X= "# hi"') == [('X','# hi')]
""",
    ),
    "pack": (
        "Version accetta lettere fuori ASCII nella parte locale dopo +. Rifiutale con InvalidVersion, conservando normalizzazione e spazi Unicode esterni.",
        """import pytest
from pkg.version import Version, InvalidVersion
""",
        r"""def test_bad_version():
    with pytest.raises(InvalidVersion):
        Version('3.4+ab\u0130')
""",
        r"""def test_kelvin():
    with pytest.raises(InvalidVersion):
        Version('1+AB.\u212a')
def test_dotless():
    with pytest.raises(InvalidVersion):
        Version('2.0+build\u0131')
def test_longs():
    with pytest.raises(InvalidVersion):
        Version('0.1+\u017fs')
def test_spaces():
    assert str(Version('\u202fV3.4+Build_2\u2029')) == '3.4+build.2'
def test_normalized():
    assert Version('1.0rc1+DEV-001').local == 'dev.1'
""",
    ),
    "bol": (
        "Con maxsplit=0, split e split_iter devono produrre un unico gruppo contenente i valori originali, anche se la sorgente è un iteratore. Mantieni invariati gli altri limiti.",
        "from boltons.iterutils import split, split_iter\n",
        """def test_zero():
    assert split([3, None, 7], maxsplit=0) == [[3, None, 7]]
""",
        """def test_lazy_input():
    assert list(split_iter((n for n in range(4)), maxsplit=0)) == [[0,1,2,3]]
def test_empty():
    assert split([], maxsplit=0) == [[]]
def test_tuple():
    assert split(('a','b'), sep='a', maxsplit=0) == [['a','b']]
def test_one():
    assert split([1,0,2,0,3], sep=0, maxsplit=1) == [[1],[2,0,3]]
def test_unlimited():
    assert split([1,None,2,None,3]) == [[1],[2],[3]]
""",
    ),
    "more": (
        "replace con input vuoto e window_size maggiore di uno perde un None di riempimento. Non deve produrre valori né invocare il predicato su input vuoto. Preserva i None reali e le finestre non vuote.",
        "from more_itertools.more import replace\n",
        """def test_no_input():
    assert list(replace([], lambda *xs: False, ['X'], window_size=2)) == []
""",
        """def test_no_calls():
    seen = []
    list(replace(iter(()), lambda *w: seen.append(w), [1], window_size=4))
    assert seen == []
def test_one():
    assert list(replace([], bool, [1])) == []
def test_none():
    assert list(replace([None], lambda *w: False, [8], window_size=3)) == [None]
def test_empty_iterator():
    assert list(replace(iter([]), lambda *w: True, ['X'], window_size=5)) == []
def test_replace():
    assert list(replace([1,2,3], lambda *args: args==(1,2), [9], window_size=2)) == [9,3]
""",
    ),
    "human": (
        "fractional mostra frazioni degeneri quando l'approssimazione arrotonda a un intero. Deve mostrare solo l'intero corretto, anche per zero e numeri negativi.",
        "from humanize.number import fractional\n",
        """def test_round_up():
    assert fractional(4.9999999) == '5'
""",
        """def test_zero():
    assert fractional(0) == '0'
def test_negative():
    assert fractional(-4.9999999) == '-5'
def test_one():
    assert fractional(0.9999999) == '1'
def test_mixed():
    assert fractional(-2.25) == '-2 1/4'
def test_small():
    assert fractional(0.125) == '1/8'
""",
    ),
    "text": (
        "wrap lascia uno spazio finale prima di una parola troppo lunga quando lo spazio esaurisce la larghezza della riga. Rispetta drop_whitespace e le opzioni esistenti di spezzatura.",
        "from subject import wrap\n",
        """def test_extra_space():
    assert wrap('cat elephant', width=4) == ['cat','elep','hant']
""",
        """def test_keep_spaces():
    assert wrap('cat elephant', width=4, drop_whitespace=False) == ['cat ','elep','hant']
def test_prefix():
    assert wrap('hi wonderful', width=4, initial_indent='>') == ['>hi','wond','erfu','l']
def test_no_break():
    assert wrap('cat elephant', width=4, break_long_words=False) == ['cat','elephant']
def test_normal():
    assert wrap('aa bb cc', width=5) == ['aa bb','cc']
def test_limit():
    assert wrap('cat elephant',width=4,max_lines=2,placeholder='..') == ['cat','..']
""",
    ),
}
CASES = {
    k: (REPOS[k]["fix"], REPOS[k]["module"], [], issue, head + visible, head + hidden)
    for k, (issue, head, visible, hidden) in TESTS.items()
}


def sources(case, fixed=False):
    repo = REPOS[case]
    cache = Path(tempfile.gettempdir()) / "harness-external-research"
    cache.mkdir(exist_ok=True)
    files = {"test_bug.py": CASES[case][4].encode()}
    for local, remote in repo["files"].items():
        revision = repo["fix"] if fixed and local == repo["module"] else repo["parent"]
        key = revision + "/" + remote
        digest = repo["sha256"][key]
        path = cache / digest
        if not path.exists():
            response = httpx.get(
                f"https://raw.githubusercontent.com/{repo['repo']}/{key}", timeout=30
            )
            response.raise_for_status()
            path.write_bytes(response.content)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Sorgente diversa dal manifest: {key}")
        files[local] = data
        if "/" in local:
            files[local.split("/")[0] + "/__init__.py"] = b""
    return files
