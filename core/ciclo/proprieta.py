"""Proprietà metamorfiche derivate da esempi pytest. Nessun import del progetto sull'host."""

from __future__ import annotations

import ast
import copy
import re


def _stringa(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def _coppie(request):
    # Campi esplicitamente sottoposti alla medesima operazione.
    pattern = (
        r"\b(?:stess[ao] \w+|stima \w+|same \w+|same|equivalent|equivalenti)"
        r"\s+(?:per |for )?(\w+) (?:e|and) (\w+)\b"
    )
    for a, b in re.findall(pattern, request.replace("`", ""), re.I):
        if a != b:
            yield a, b
            yield b, a


def _proiezione(helper):
    """Due mappe nella stessa chiamata. Se la seconda codifica più parametri
    insieme, verifica l'ipotesi che basti quella rappresentazione."""
    for call in ast.walk(helper):
        if not isinstance(call, ast.Call):
            continue
        maps = [a for a in call.args if isinstance(a, ast.Dict)]
        if len(maps) != 2:
            continue
        first, second = maps
        common = set(map(_stringa, second.keys)) & set(map(_stringa, first.keys))
        if not common or "" in common:
            continue
        for value in second.values:
            if not isinstance(value, ast.JoinedStr):
                continue
            names = {
                v.value.id
                for v in value.values
                if isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Name)
            }
            if len(names) < 2:
                continue
            remove = [
                i
                for i, item in enumerate(first.values)
                if isinstance(item, ast.Name)
                and item.id in names
                and _stringa(first.keys[i]) not in common
            ]
            if len(remove) == len(names):
                for i in reversed(remove):
                    del first.keys[i], first.values[i]
                return True
    return False


def _chiamate(test):
    # Non trasformare il valore atteso a destra di un confronto o il
    # messaggio diagnostico di un assert.
    queue = list(test.body)
    while queue:
        node = queue.pop()
        if isinstance(node, ast.Call):
            yield node
        if isinstance(node, ast.Assert):
            queue.append(node.test)
        elif isinstance(node, ast.Compare):
            queue.append(node.left)
        else:
            queue.extend(reversed(list(ast.iter_child_nodes(node))))


def _varianti(test, helpers, request):
    # Cambia una sola chiamata. Le precedenti preparano lo stato del test:
    # trasformarle tutte può cambiare anche l'identità delle operazioni.
    variant = copy.deepcopy(test)
    for call in _chiamate(variant):
        if not isinstance(call.func, ast.Name):
            continue
        if call.func.id in helpers:
            helper = copy.deepcopy(helpers[call.func.id])
            if _proiezione(helper):
                helper.name = "_sonda_" + helper.name
                call.func.id = helper.name
                variant.body.insert(0, helper)
                yield "rappresentazioni", variant
                break

    for old, new in _coppie(request):
        variant = copy.deepcopy(test)
        for node in (
            item for call in _chiamate(variant) for arg in call.args for item in ast.walk(arg)
        ):
            if isinstance(node, ast.Dict) and len(node.keys) == 1 and _stringa(node.keys[0]) == old:
                node.keys[0].value = new
                yield "campi", variant
                break

    if re.search(
        r"senza distinguere maiuscole|case[- ]insensitive|ignora le maiuscole", request, re.I
    ):
        variant = copy.deepcopy(test)
        args = (arg for node in _chiamate(variant) for arg in node.args)
        for arg in args:
            text = _stringa(arg)
            if text and text.isascii() and text.swapcase() != text:
                arg.value = text.swapcase()
                yield "maiuscole", variant
                break

    if re.search(r"senza mutazioni|intatt[oa]|unchanged|without mutation", request, re.I):
        for i, stmt in enumerate(test.body[:-1]):
            if (
                isinstance(stmt, ast.With)
                and len(stmt.items) == 1
                and ast.unparse(stmt.items[0].context_expr).startswith("pytest.raises(")
                and isinstance(test.body[i + 1], ast.Assert)
            ):
                variant = copy.deepcopy(test)
                variant.body[i + 2 : i + 2] = copy.deepcopy(test.body[i : i + 2])
                yield "rifiuto", variant
                break


def genera(source: str, request: str) -> dict[str, str]:
    tree = ast.parse(source)
    functions = [
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef) and not n.decorator_list and not n.returns
    ]
    helpers = {n.name: n for n in functions if not n.name.startswith("test_")}
    # Prima una proprietà per esempio, poi le varianti dello stesso test.
    probes, extra = {}, {}
    for test in functions:
        if (
            not test.name.startswith("test_")
            or list(ast.iter_child_nodes(test.args))
            or not any(isinstance(n, ast.Assert) for n in test.body)
        ):
            continue
        for index, (rule, variant) in enumerate(_varianti(test, helpers, request)):
            variant.name = f"test_sonda_{rule}_{test.name[5:]}"
            code = ast.unparse(variant)
            if variant.name not in source and len(code) <= 1800:
                target = extra if index else probes
                target[variant.name] = code
            if len(probes) == 3:
                return probes
    return dict(list({**probes, **extra}.items())[:3])
