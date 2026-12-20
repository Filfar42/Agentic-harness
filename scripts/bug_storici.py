"""Casi estratti dalle revisioni Git. I test sono nuovi, separati dal codice valutato."""

PLAN = """import pytest
from core.plan import Plan, PlanError

def setup_plan():
    p = Plan()
    p.set_steps(["Leggi input", "Scrivi output"])
    p.start(p.steps[0].id)
    return p
"""
MEM = """import pytest
from core.memory import remove_memory

def facts():
    return [dict(id="abc", text="Preferisco Python"), dict(id="def", text="Preferisco Rust")]
"""
READ = """from core.ciclo.avanzamento import Avanzamento, Chiamata

def read(a, n, start, text, file="a.py"):
    end = start + len(text.splitlines()) - 1
    return a.registra_passo(n, [Chiamata("read_file",
        {"filepath": file, "start_line": start, "end_line": end}, True,
        {"filepath": file, "range": f"{start}-{end}", "content": text})])
"""
# commit della correzione, modulo modificabile, dipendenze, consegna, test pubblici, test riservati
CASES = {
    "piano": (
        "8107dcd",
        "core/plan.py",
        [],
        "Quando riscrivo i punti aperti di un piano, a volte sparisce il punto in corso. "
        "Se manca, set_steps deve rifiutare la richiesta con PlanError e lasciare il piano intatto. "
        "Devo poter ancora riordinare i punti mantenendo quello attivo.",
        PLAN
        + """
def test_omission():
    p = setup_plan()
    before = p.to_list()
    with pytest.raises(PlanError):
        p.set_steps(["Scrivi output"])
    assert p.to_list() == before

def test_reorder():
    p = setup_plan()
    old = p.current.id
    p.set_steps(["Scrivi output", "Leggi input"])
    assert p.current.id == old
""",
        PLAN
        + """
def test_replace():
    p = setup_plan()
    before = p.to_list()
    with pytest.raises(PlanError):
        p.set_steps(["Leggi altri dati", "Valida output"])
    assert p.to_list() == before

def test_not_first():
    p = Plan()
    p.set_steps(["uno","due","tre"])
    p.start(p.steps[1].id)
    with pytest.raises(PlanError):
        p.set_steps(["uno","tre"])
    assert p.current.text == "due"

def test_no_active():
    p = Plan()
    p.set_steps(["uno"])
    p.set_steps(["due"])
    assert [s.text for s in p.open_steps] == ["due"]

def test_clean():
    p = setup_plan()
    p.set_steps([" finale ", " Leggi input  ", "Leggi input"])
    assert len(p.open_steps) == 2 and p.current.text == "Leggi input"

def test_closed():
    p = setup_plan()
    p.complete(p.current.id)
    p.set_steps(["Nuovo"])
    assert p.closed_steps[0].text == "Leggi input"
""",
    ),
    "memoria": (
        "8107dcd",
        "core/memory.py",
        ["core/config.py"],
        "remove_memory può cancellare il fatto sbagliato. Conserva id e testo esatto, "
        "ammetti testo abbreviato solo se prefisso univoco senza distinguere maiuscole. "
        "Per un prefisso ambiguo solleva ValueError senza mutazioni. Per una sottostringa interna restituisci False.",
        MEM
        + """
def test_ambiguous():
    f = facts()
    with pytest.raises(ValueError):
        remove_memory(f, "Preferisco")
    assert f == facts()

def test_middle():
    f = facts()
    assert remove_memory(f, "Python") is False
    assert f == facts()

def test_prefix():
    f = facts()
    assert remove_memory(f, "preferisco r")
    assert f == facts()[:1]
""",
        MEM
        + """
def test_id():
    f = facts()
    assert remove_memory(f, " def ") and f == facts()[:1]

def test_exact_first():
    f = facts()
    f.append(dict(id="ghi", text="Preferisco"))
    assert remove_memory(f, "PREFERISCO") and f == facts()

def test_empty():
    f = facts()
    assert remove_memory(f, "  ") is False and f == facts()

def test_ambiguous_other():
    f = [dict(id=str(n), text="Roma " + str(n)) for n in range(3)]
    with pytest.raises(ValueError):
        remove_memory(f, " roM ")
    assert len(f) == 3

def test_partial_id():
    f = facts()
    assert remove_memory(f, "ab") is False and f == facts()
""",
    ),
    "riletture": (
        "7ac3d71",
        "core/ciclo/avanzamento.py",
        ["core/verifiche.py"],
        "Il monitor di avanzamento considera nuove le righe già lette quando cambiano gli intervalli "
        "di read_file. Conta come progresso solo se il file mostra una posizione o un contenuto nuovo. "
        "Se tutte le righe sono già viste, segnala la diagnosi rilettura.",
        READ
        + r"""
def test_subset():
    a = Avanzamento()
    assert read(a, 1, 1, "x\ny")
    assert not read(a, 2, 2, "y")
    assert a.diagnosi.forma == "rilettura"

def test_edit():
    a = Avanzamento()
    assert read(a, 1, 2, "y")
    assert read(a, 2, 2, "z")
""",
        READ
        + r"""
def test_union():
    a = Avanzamento()
    assert read(a, 1, 4, "a\nb")
    assert read(a, 2, 5, "b\nc")
    assert not read(a, 3, 4, "a\nb\nc")

def test_same_text_other_line():
    a = Avanzamento()
    assert read(a, 1, 3, "pass")
    assert read(a, 2, 4, "pass")

def test_other_file():
    a = Avanzamento()
    assert read(a, 1, 1, "same")
    assert read(a, 2, 1, "same", "b.py")

def test_range_without_args():
    a = Avanzamento()
    assert read(a, 1, 7, "abc")
    assert not a.registra_passo(2, [Chiamata("read_file", {"filepath": "a.py"}, True,
        {"filepath":"a.py","range":"7-7","content":"abc"})])

def test_cache():
    a = Avanzamento()
    assert not a.registra_passo(1, [Chiamata("read_file", {"filepath":"a.py"}, True,
        {"filepath":"a.py","status":"invariato"})])
""",
    ),
}
SKILL = """from core.skills import Skill, scegli

def skill(name, n, term="test"):
    return Skill(name, "", [term], "x" * n)
"""
CASES["skill"] = (
    "8107dcd",
    "core/skills.py",
    [],
    "Due problemi nella scelta delle skill. Il termine test scatta anche per testo. "
    "Devono corrispondere parole intere, anche con punteggiatura. Inoltre una skill "
    "troppo lunga fa sparire tutte le successive anche se entrerebbero nel budget. "
    "Mantieni ordine e limiti.",
    SKILL
    + """
def test_term():
    s = skill("a", 5)
    assert not s.combacia("testo")
    assert s.combacia("TEST!")

def test_budget():
    a, b, c = skill("a", 3600), skill("b", 3500), skill("c", 100)
    assert scegli([a,b,c], "test") == [a,c]
""",
    SKILL
    + """
def test_left():
    assert not skill("a", 2).combacia("contesto")

def test_unicode():
    assert not skill("a", 1).combacia("testè")

def test_symbols():
    s = skill("a", 1, "C++")
    assert s.combacia("C++!") and not s.combacia("C++17")

def test_capacity():
    a,b,c = (skill(k, 1) for k in "abc")
    assert scegli([a,b,c], "test") == [a,b]

def test_exact_budget():
    a,b,c = skill("a", 3400), skill("b", 2700), skill("c", 2600)
    assert scegli([a,b,c], "test") == [a,c]
""",
)
COUNT = """from core.textutils import estimate_messages_tokens as count, estimate_tokens as tokens
"""
CASES["stima"] = (
    "8107dcd",
    "core/textutils.py",
    [],
    "Il conteggio della finestra sottostima le conversazioni con allegati e risultati degli strumenti. "
    "In estimate_messages_tokens includi 1000 token per immagine del campo images se è una lista "
    "e usa la stima testuale per name e tool_call_id. Conserva i conteggi esistenti.",
    COUNT
    + """
def test_images():
    assert count([{"images":["aa","bb"]}]) == 2004

def test_id():
    assert count([{"tool_call_id":"abcde"}]) == 4 + tokens("abcde")
""",
    COUNT
    + """
def test_name():
    assert count([{"name":"read_file"}]) == 4 + tokens("read_file")

def test_combination():
    msg = {"images":["1"],"name":"abc","tool_call_id":"abcd","content":"ok"}
    assert count([msg, msg]) == 2*(1004+tokens("abc")+tokens("abcd")+tokens("ok"))

def test_type():
    assert count([{"images":"blob"}]) == 4

def test_calls():
    call = {"function":{"name":"grep","arguments":"{}"}}
    assert count([{"tool_calls":[call]}]) == 12+tokens("grep")+tokens("{}")

def test_segments():
    assert count([{"content":[{"text":"ciao"},{"text":"mondo"}]}]) == 4+tokens("ciao")+tokens("mondo")
""",
)
