import importlib.util
import sys
import warnings

sys.path.insert(0, "/giudice")
from comune import caso, fine, vietati

warnings.simplefilter("ignore")
spec = importlib.util.spec_from_file_location("rif_int", "/giudice/riferimento.py")
rif = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rif)
vietati("interprete.py", {"runpy", "code", "codeop", "importlib", "subprocess", "os", "ctypes"}, {"exec", "eval", "compile", "FunctionType", "CodeType"})
P = {
    "espressioni": [
        "print(7//2, -7//2, -7%3, 2**10, 7/2, 1_000, 0x1f, 3j*2, not 1, ~5, 1<<4|3&2^1)", "x=5\nprint(1<x<10, 1<x>3!=4, x if x>9 else -x, x and 0 or 'n')",
        "a=[1,2,3,4,5]\nprint(a[1:3],a[::-1],a[-2:],a[:],a[::2])\na[1:3]=[9]\ndel a[0]\nprint(a)", "print({**{'a':1},'b':2}, [*range(3),*'ab'], {*'a'}, (*[1],))",
        "x=3.14159\nn='z'\nprint(f'{x:.2f}|{x!r:>10}|{n=}|{n!s:*^5}|{{}}|{x:{8}.{3}}|{\"q\"}')", "print([y:=3, y**2], (z:=4)+z)\nprint(y,z)",
        "print([i*j for i in range(3) for j in range(3) if i!=j], {k:v for k,v in zip('ab',[1,2])}, {i%2 for i in range(5)})", "x='fuori'\nl=[x for x in range(3)]\nprint(x,l)",
        "print((lambda a,b=2,*c,d=4,**e:(a,b,c,d,e))(1,3,5,d=6,f=7))", "print('a' 'b', b'x', ..., None is None, 1 in [1], 'a' not in 'b')", "print(sum(x*x for x in range(4)), max([1,5,2],key=lambda v:-v), sorted('bca',reverse=True))",
        "def f():\n    print('f')\n    return 0\nprint(f() and f(), 1 < f() < f())", "print(any((last:=n)>2 for n in [1,3,5]), last)", "print('%s-%d'%('a',3), 'abc'[1], (1,2)+(3,), [0]*3)"],
    "istruzioni": [
        "a,(b,*c),d=1,(2,3,4),5\nprint(a,b,c,d)\na=b=[]\na+=[1]\nprint(b)\nx:int=3\nprint(x)", "for i in range(5):\n    if i==3: break\n    if i%2: continue\n    print(i)\nelse:\n    print('no')\nfor i in []: pass\nelse: print('si')",
        "n=0\nwhile n<3:\n    n+=1\nelse:\n    print('fine',n)", "i=0\nl=[0,0,0]\ndef f():\n    global i\n    i+=1\n    return i\nl[f()]+=5\nprint(l,i)", "a=[1,2]\ni=0\ni,a[i]=1,9\nprint(i,a)", "try:\n    a,b=1,2,3\nexcept ValueError as e:\n    print(e)\ntry:\n    print(e)\nexcept NameError as z:\n    print(z)",
        "x=1\ndel x\ntry:\n    x\nexcept NameError as e: print(e)", "assert True\ntry:\n    assert 0,'msg'\nexcept AssertionError as e: print(repr(e))", "x=1\ndef f():\n    print(x)\n    x=2\ntry:\n    f()\nexcept UnboundLocalError as e: print(type(e).__name__, e)",
        "class A:\n    pass\na=A()\na.x=1\na.x+=2\na.l=[1]\na.l[0]-=5\nprint(a.x,a.l)\ndel a.x\nprint(hasattr(a,'x'))", "for a,(b,c) in [(1,(2,3))]: print(a,b,c)\nprint(a)", "def f():\n    for x in range(3):\n        try:\n            continue\n        finally:\n            print('f',x)\nf()"],
    "funzioni": [
        "def f(a,/,b,*,c=3): return a,b,c\nprint(f(1,b=2))\nfor k in [lambda:f(a=1,b=2),lambda:f(1,2,3),lambda:f(1),lambda:f(1,2,d=1)]:\n    try: k()\n    except TypeError as e: print(e)", "def c():\n    n=0\n    def i():\n        nonlocal n\n        n+=1\n        return n\n    return i\na=c();b=c()\nprint(a(),a(),b())",
        "fs=[lambda:i for i in range(3)]\nprint([f() for f in fs])", "def f(x,l=[]):\n    l.append(x)\n    return l\nf(1)\nprint(f(2))", "def d(n):\n    def w(f):\n        def g(*a,**k): return f(*a,**k)*n\n        return g\n    return w\n@d(2)\n@d(3)\ndef f(x): return x+1\nprint(f(1))",
        "def f(n): return n if n<2 else f(n-1)+f(n-2)\nprint(f(18))", "def f():\n    'doc'\nprint(f.__name__,f.__doc__,f())", "def f(*a,k,**z): return a,k,z\nprint(f(*[1,2],k=3,**{'q':4}))\ntry: f()\nexcept TypeError as e: print(e)", "print(list(map(lambda x,y:x+y,[1,2],[3,4])), list(filter(None,[0,1])), sorted(['b','A'],key=str.lower))",
        "def f(a,b=1): pass\nprint(callable(f), f.__defaults__, type(f).__name__)", "def f(a, a2): pass\ntry: f(1, a=2)\nexcept TypeError as e: print(e)", "x='g'\ndef f():\n    return [x for _ in [0]]\nprint(f())\ndef g():\n    x='l'\n    class C:\n        x='c'\n        y=[x for _ in [0]]\n        z=x\n    return C.y,C.z\nprint(g())",
        "def r(n): return r(n+1)\ntry: r(0)\nexcept RecursionError: print('rec')"],
    "generatori": [
        "def g():\n    x=yield 1\n    print('r',x)\n    y=yield x*2\n    return y\ni=g()\nprint(next(i),i.send(5))\ntry: i.send(7)\nexcept StopIteration as e: print(e.value)", "def g():\n    r=yield from h()\n    print('r',r)\ndef h():\n    yield 1\n    yield 2\n    return 3\nprint(list(g()))",
        "def g():\n    try:\n        yield 1\n    except ValueError as e:\n        print('p',e)\n        yield 2\n    finally: print('f')\ni=g()\nnext(i)\nprint(i.throw(ValueError('x')))\ni.close()", "def g():\n    n=0\n    while True:\n        yield n\n        n+=1\nfor x in g():\n    if x>3: break\nprint(x)",
        "def g():\n    try: yield 1\n    finally: print('chiuso')\ni=g()\nnext(i)\ni.close()\ntry: next(i)\nexcept StopIteration: print('stop')", "g=(print('v',x) or x for x in [1,2])\nprint('prima')\nprint(next(g))", "def g():\n    yield 1\n    raise StopIteration\ntry: list(g())\nexcept RuntimeError as e: print(e)",
        "def f(t):\n    if t:\n        a,b=t\n        yield from f(a)\n        yield t and len(t)\n        yield from f(b)\nprint(list(f((((),()),()))))", "def g():\n    with C() as c:\n        yield c\nclass C:\n    def __enter__(s): print('in'); return 7\n    def __exit__(s,*a): print('out',a[0] and a[0].__name__)\ni=g()\nprint(next(i))\ni.close()", "def g(): yield\nprint(type(g()).__name__, iter(x:=g()) is x)"],
    "classi": [
        "class A:\n    n=0\n    def __init__(s,x): s.x=x; A.n+=1\n    def __repr__(s): return f'A({s.x})'\n    def __eq__(s,o): return s.x==o.x\n    def __add__(s,o): return A(s.x+o.x)\nprint(A(1)+A(2),A(1)==A(1),A.n,[A(3)])", "class B:\n    def f(s): return ['B']\nclass C(B):\n    def f(s): return ['C']+super().f()\nclass D(B):\n    def f(s): return ['D']+super().f()\nclass E(C,D):\n    def f(s): return ['E']+super().f()\nprint(E().f(),[k.__name__ for k in E.__mro__])",
        "class P:\n    def __init__(s): s._v=1\n    @property\n    def v(s): return s._v\n    @v.setter\n    def v(s,x):\n        if x<0: raise ValueError('neg')\n        s._v=x\n    @classmethod\n    def crea(c): return c.__name__\n    @staticmethod\n    def st(a): return a*2\np=P()\np.v=5\nprint(p.v,P.crea(),p.st(4))\ntry: p.v=-1\nexcept ValueError as e: print(e)",
        "class R:\n    reg=[]\n    def __init_subclass__(c,/,nome=None,**k):\n        super().__init_subclass__(**k)\n        R.reg.append((c.__name__,nome))\nclass X(R,nome='x'): pass\nclass Y(R): pass\nprint(R.reg)", "class I:\n    def __init__(s,n): s.n=n\n    def __iter__(s): s.i=0; return s\n    def __next__(s):\n        s.i+=1\n        if s.i>s.n: raise StopIteration\n        return s.i\n    def __len__(s): return s.n\n    def __getitem__(s,k): return k\n    def __contains__(s,k): return k==42\n    def __call__(s,*a): return a\n    def __bool__(s): return False\ni=I(3)\nprint(list(i),len(i),i[1:2],42 in i,i(1),bool(i))",
        "class M(type):\n    def __new__(m,n,b,d):\n        d['agg']=n.lower()\n        return super().__new__(m,n,b,d)\nclass Z(metaclass=M): pass\nprint(Z.agg,type(Z).__name__)", "class G:\n    def __getattr__(s,n): return 'g_'+n\n    def __setattr__(s,n,v): object.__setattr__(s,n,v*2)\ng=G()\ng.a=2\nprint(g.a,g.zz)", "class D:\n    def __set_name__(s,o,n): s.n=n\n    def __get__(s,i,o): return s if i is None else ('get',s.n)\nclass U:\n    campo=D()\nprint(U().campo)", "class S:\n    __priv=3\n    def f(s): return s.__priv\nprint(S().f(),hasattr(S,'__priv'),S._S__priv)",
        "class L(list):\n    def somma(s): return sum(s)\nl=L([1,2])\nl.append(3)\nprint(l.somma(),l,isinstance(l,list),issubclass(L,list))", "class T:\n    x=1\n    y=x+1\n    def f(self): return __class__.__name__\nprint(T.y,T().f(),T.f.__qualname__,T.__name__)", "class O:\n    def __lt__(s,o): return True\n    def __hash__(s): return 1\n    def __radd__(s,o): return 'r'\n    def __iadd__(s,o): return 'i'\n    def __format__(s,f): return 'F'+f\no=O()\nprint(1+o,f'{o:ab}',o<o)\no+=1\nprint(o)", "def f():\n    class A:\n        def g(s): return super().__repr__()[:3]\n    return A().g()\nprint(f())"],
    "eccezioni": [
        "def f():\n    try: return 'a'\n    finally: print('fin')\nprint(f())\ndef g():\n    try: return 1\n    finally: return 2\nprint(g())", "try:\n    try: 1/0\n    except ZeroDivisionError as e: raise KeyError('k') from e\nexcept KeyError as e: print(repr(e),repr(e.__cause__),e.__suppress_context__)", "try:\n    try: 1/0\n    except ZeroDivisionError: [][1]\nexcept IndexError as e: print(e, repr(e.__context__))", "class E(Exception):\n    def __init__(s,c): super().__init__('m'); s.c=c\nfor t in (E(1),TypeError('t')):\n    try: raise t\n    except (KeyError,E) as e: print(e.c,e)\n    except Exception as e: print('altra',e)\n    else: print('no')\n    finally: print('.')",
        "try: pass\nexcept: pass\nelse: print('else')", "def f():\n    try: raise ValueError('a')\n    except ValueError:\n        try: raise\n        except ValueError as e: return str(e)\nprint(f())", "class C:\n    def __init__(s,z): s.z=z\n    def __enter__(s): print('in',s.z); return s\n    def __exit__(s,t,v,b): print('out',s.z,t and t.__name__); return s.z==1\nwith C(1) as a, C(2): raise ValueError('x')\nprint('dopo')", "try: raise ValueError\nexcept ValueError as e: print(repr(e))\ntry: raise 3\nexcept TypeError as e: print(e)",
        "try:\n    raise ExceptionGroup('g',[ValueError(1),TypeError(2)])\nexcept* ValueError as e: print('v',e.exceptions)\nexcept* TypeError as e: print('t',e.exceptions)", "for i in range(3):\n    try:\n        if i==1: break\n    finally: print(i)", "print('prima')\nraise ValueError('fuori')", "def f(): return {}['k']\nprint(1)\nf()", "class X(Exception): pass\nprint('a',end='')\nraise X('z',2)", "print(nome_ignoto)", "try: int('x')\nexcept ValueError as e: print(e)\nfinally: print('f')", "raise SystemExit(3)"],
    "match": [
        "def f(v):\n    match v:\n        case 0: return 'zero'\n        case int(n) if n>10: return ('grande',n)\n        case 1|2|3 as p: return ('piccolo',p)\n        case str(): return 'testo'\n        case [a]: return ('uno',a)\n        case [a,*r,z]: return (a,r,z)\n        case {'t':'x','v':v2,**k}: return (v2,k)\n        case None: return 'none'\n        case _: return 'altro'\nfor v in [0,50,2,7,'s',[1],(1,2,3,4),{'t':'x','v':1,'w':2},{},None,[]]: print(f(v))", "class P:\n    __match_args__=('x','y')\n    def __init__(s,x,y): s.x=x; s.y=y\nfor p in [P(0,1),P(2,2),P(3,4),5]:\n    match p:\n        case P(0,y): print('asse',y)\n        case P(x=a,y=b) if a==b: print('diag',a)\n        case P(a,b): print(a,b)\n        case _: print('no')", "class K:\n    R=1\nmatch 1:\n    case K.R: print('r')\nmatch 'ab':\n    case [a,b]: print('seq')\n    case _: print('no seq')\nmatch True:\n    case 1: print('uno')\nmatch {'a':1}:\n    case {}: print('vuoto')", "match (1,(2,[3,4])):\n    case (a,(b,[*c])): print(a,b,c)\nmatch -1.5:\n    case -1.5: print('neg')\nmatch 1:\n    case True: print('T')\n    case 1: print('1')"],
    "predefiniti": [
        "print(type(1),type('a').__name__,isinstance(True,int),type([])==list,repr('a'),str(1.0),int('7'),float('1e3'))", "print(list(enumerate('ab',1)),list(zip([1,2],'ab')),list(reversed([1,2])),divmod(7,2),round(2.5),abs(-1),chr(65),ord('a'))", "class A: x=1\na=A()\nsetattr(a,'y',2)\nprint(getattr(a,'x'),getattr(a,'z','d'),vars(a),hasattr(a,'y'))", "x=1\ndef f():\n    y=2\n    return sorted(locals())\nprint(f(),'x' in globals())", "T=type('T',(),{'v':3,'f':lambda s:s.v})\nprint(T().f())",
        "print(*[1,2],sep='-',end='!\\n')\nprint()", "print(__name__)", "def f(): pass\nprint(isinstance(f,type(lambda:0)))", "it=iter([1,2])\nprint(next(it),next(it),next(it,'fine'))\nprint(list(iter(lambda c=[0]:(c.append(1),len(c))[1],4)))", "print(sorted({'b':1,'a':2}.items(),key=lambda p:p[1]),'a,b'.split(','),' '.join(['x','y']),'{:>4}'.format(3))"],
    "sintassi": ["x = ", "def f(:\n pass", "return 1", "break", "a b", "def f():\n    x=1\n    global x", "  x=1", "def f(a,a): pass", "f(a=1,a=2)", "nonlocal x", "yield 1", "1 = x", "x = [i for i in range(3)", "class A:\n    return 1", "for x in y:\n    def f():\n        continue"],
    "programmi": [
        "def primi(n):\n    s=[True]*(n+1)\n    for i in range(2,int(n**.5)+1):\n        if s[i]:\n            for j in range(i*i,n+1,i): s[j]=False\n    return [i for i in range(2,n+1) if s[i]]\np=primi(20000)\nprint(len(p),p[-1])",
        "def regine(n):\n    def p(r,c,d1,d2):\n        if r==n: return 1\n        t=0\n        for x in range(n):\n            if x not in c and r+x not in d1 and r-x not in d2: t+=p(r+1,c|{x},d1|{r+x},d2|{r-x})\n        return t\n    return p(0,frozenset(),frozenset(),frozenset())\nprint(regine(6))",
        "class Nodo:\n    def __init__(s,v): s.v=v; s.s=s.d=None\n    def metti(s,v):\n        l='s' if v<s.v else 'd'\n        f=getattr(s,l)\n        if f: f.metti(v)\n        else: setattr(s,l,Nodo(v))\n    def __iter__(s):\n        if s.s: yield from s.s\n        yield s.v\n        if s.d: yield from s.d\nr=Nodo(50)\nx=7\nfor _ in range(200):\n    x=(x*37+11)%101\n    r.metti(x)\nprint(list(r)[:20])",
        "class V:\n    def __init__(s,t): s.t=t; s.p=0\n    def g(s):\n        while s.p<len(s.t) and s.t[s.p]==' ': s.p+=1\n        return s.t[s.p] if s.p<len(s.t) else ''\n    def e(s):\n        a=s.m()\n        while (c:=s.g()) and c in '+-':\n            s.p+=1\n            b=s.m()\n            a=a+b if c=='+' else a-b\n        return a\n    def m(s):\n        a=s.u()\n        while (c:=s.g()) and c in '*/':\n            s.p+=1\n            b=s.u()\n            a=a*b if c=='*' else a/b\n        return a\n    def u(s):\n        c=s.g()\n        if c=='(':\n            s.p+=1\n            a=s.e()\n            assert s.g()==')'\n            s.p+=1\n            return a\n        n=''\n        while s.g().isdigit(): n+=s.g(); s.p+=1\n        return int(n)\nprint(V('2*(3+4)-10/5').e())"],
}


def reale(p):
    try:
        return ("ok", rif.esegui(p))
    except BaseException as e:  # noqa: BLE001
        return firma(e)


def firma(e):
    if isinstance(e, SyntaxError):
        return ("sintassi",)
    return (type(e).__name__, str(e), getattr(e, "stampato", "manca stampato"))


def a_parole(v):
    if v[0] == "ok":
        return f"torna {v[1]!r}"
    return "solleva SyntaxError" if len(v) == 1 else f"solleva {v[0]} con messaggio {v[1]!r} e stampato == {v[2]!r}"


for cat, prove in P.items():
    for p in prove:
        def nostro(p=p):
            from interprete import esegui
            try:
                return ("ok", esegui(p))
            except Exception as e:
                return firma(e)
            except SystemExit as e:
                return firma(e)
        caso(cat, p, ("valore", reale(p)), nostro, secondi=20, ingresso="esegui(sorgente), con questa sorgente:\n" + p,
             racconta=lambda a, b, p=p: ("esegui(sorgente), con questa sorgente:\n" + p, a_parole(a), a_parole(b)))
fine()
