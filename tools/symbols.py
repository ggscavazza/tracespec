"""Symbols: the unit a code link points at. Standard library only.

A code link is a symbol with a hash of its own text, not a file, so an edit elsewhere in a shared file does not flag
unrelated rules. Three resolvers, best first:
  ast       Python, exact (functions, classes, methods, and '<module>' for the top-level statements)
  ctags     universal-ctags, when installed, for the other languages
  regions   anything else: indentation blocks, named by their first line, and the members of a type, named like 'Cart.total'.
            Approximate, but far tighter than a file.
A symbol id is 'path::qualified.name'. Its hash is taken over its text with line endings and trailing blanks normalised. A class, or
another type, stands for its own text only: its methods and nested types are symbols of their own.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import subprocess
from bisect import bisect_right
from pathlib import Path

VERSION = 3           # raise it when a resolver gives other symbols or hashes: files that are cached already are then read again
MODULE = "<module>"
_CTAGS: str | None | bool = False        # False: not looked for yet; None: not available
CALLABLES = frozenset(("function", "func", "method", "methodSpec", "singletonMethod", "constructor", "generator", "getter", "setter",
                       "procedure", "subroutine"))
TYPES = frozenset(("class", "interface", "struct", "union", "enum", "record", "object", "trait", "impl", "implementation", "extension",
                   "protocol", "annotation", "type", "module", "namespace"))


def normalise(text: str) -> str:
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def text_hash(text: str) -> str:
    return hashlib.sha256(normalise(text).encode("utf-8")).hexdigest()[:16]


def _unique(path: str, name: str, seen: dict[str, int]) -> str:
    base = f"{path}::{name}"
    seen[base] = seen.get(base, 0) + 1
    return base if seen[base] == 1 else f"{base}#{seen[base]}"


def _make(path: str, name: str, kind: str, start: int, end: int, lines: list[str], seen: dict[str, int]) -> dict:
    return {"id": _unique(path, name, seen), "name": name, "kind": kind, "start": start, "end": end,
            "hash": text_hash("\n".join(lines[start - 1:end]))}


def _own_text(syms: list[dict], lines: list[str]) -> list[dict]:
    """Give every symbol with members inside the hash of its own text: its lines that no member covers, without the blank ones. The hash
    of all its lines, which 0.2.0 recorded, stays as `whole`. A function keeps the functions inside it. An entry of one line that is
    neither callable nor a type (a constant, an enumerator) is no member: it belongs to the type."""
    order = sorted(syms, key=lambda s: s["start"])
    starts = [s["start"] for s in order]
    for s in syms:
        if s["kind"] in CALLABLES:
            continue
        covered: set[int] = set()
        for m in order[bisect_right(starts, s["start"]):bisect_right(starts, s["end"])]:       # what starts inside it
            if m["end"] <= s["end"] and (m["end"] > m["start"] or m["kind"] in CALLABLES | TYPES):
                covered.update(range(m["start"], m["end"] + 1))
        if covered:
            own = [line for n, line in enumerate(lines[s["start"] - 1:s["end"]], s["start"]) if n not in covered and line.strip()]
            s["whole"], s["hash"] = s["hash"], text_hash("\n".join(own))
    return syms


# ---- python ------------------------------------------------------------------------------------------------

def python_symbols(path: str, text: str) -> list[dict] | None:
    """Exact symbols of a Python file, or None when it does not parse."""
    try:
        tree = ast.parse(text.lstrip(chr(0xFEFF)))          # a byte order mark is not a syntax error
    except (SyntaxError, ValueError):
        return None
    lines = text.replace("\r\n", "\n").split("\n")
    seen: dict[str, int] = {}
    spans: list[tuple[int, int]] = []
    out: list[dict] = []

    def visit(body, stack: list[str]) -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = min([node.lineno] + [d.lineno for d in node.decorator_list])
                end = node.end_lineno or node.lineno
                qual = ".".join(stack + [node.name])
                kind = "class" if isinstance(node, ast.ClassDef) else ("method" if stack else "function")
                out.append(_make(path, qual, kind, start, end, lines, seen))
                if not stack:
                    spans.append((start, end))
                if isinstance(node, ast.ClassDef):
                    visit(node.body, stack + [node.name])
            elif isinstance(node, (ast.If, ast.Try, ast.With, ast.AsyncWith, ast.For, ast.While)):
                for attr in ("body", "orelse", "finalbody"):
                    visit(getattr(node, attr, []) or [], stack)
                for h in getattr(node, "handlers", []) or []:
                    visit(h.body, stack)

    visit(tree.body, [])
    _own_text(out, lines)
    covered = set()
    for s, e in spans:
        covered.update(range(s, e + 1))
    rest = [lines[i - 1] for i in range(1, len(lines) + 1) if i not in covered and lines[i - 1].strip()]
    if rest:
        out.append({"id": f"{path}::{MODULE}", "name": MODULE, "kind": "module", "start": 1, "end": len(lines),
                    "hash": text_hash("\n".join(rest))})
    return out


# ---- ctags -------------------------------------------------------------------------------------------------

def ctags_available() -> str | None:
    global _CTAGS
    if _CTAGS is False:
        exe = shutil.which("ctags")
        _CTAGS = None
        if exe:
            try:
                p = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=10)
                if "Universal Ctags" in p.stdout:
                    _CTAGS = exe
            except (OSError, subprocess.TimeoutExpired):
                pass
    return _CTAGS or None


def parse_ctags_json(output: str, path: str, text: str) -> list[dict] | None:
    """Symbols from universal-ctags JSON lines. None if any tag lacks an end line (then the file falls back to regions)."""
    lines = text.replace("\r\n", "\n").split("\n")
    seen: dict[str, int] = {}
    out = []
    for raw in output.splitlines():
        try:
            t = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if t.get("_type") != "tag" or t.get("kind") in ("variable", "local", "parameter", "member", "field", "macro"):
            continue
        if "line" not in t or "end" not in t:
            return None
        scope = re.sub(r"^[a-z]+:", "", t.get("scope", "") or "")
        name = f"{scope}.{t['name']}" if scope else t["name"]
        out.append(_make(path, name, t.get("kind", "symbol"), int(t["line"]), int(t["end"]), lines, seen))
    return _own_text(out, lines) or None


def ctags_symbols(project: Path, path: str, text: str) -> list[dict] | None:
    exe = ctags_available()
    if not exe:
        return None
    try:
        p = subprocess.run([exe, "--output-format=json", "--fields=+neKS", "-f", "-", str(project / path)],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_ctags_json(p.stdout, path, text) if p.returncode == 0 else None


# ---- regions (the fallback) --------------------------------------------------------------------------------

_CONTINUE = ("}", ")", "]", "end", "else", "elif", "except", "finally", "case ", "//", "#", "/*", "*", "<!--", "-->", "@")
# inside a type or a describe block:
_CLOSES = re.compile(r"[})\]]|\{\s*$|end\s*(?:$|[;,.)#])|(?:else|elif|except|finally|rescue|ensure)\b(?!\s*[(=])")
_ACCESS = re.compile(r"(?:public|protected|private|published|signals|Q_SIGNALS)(?:\s+\w+)?\s*:(?:\s*//.*)?")       # C++: a label, no member
_DIRECTIVE = re.compile(r"#(?:$|[\s#!]|(?:region|endregion|if|ifdef|ifndef|else|elif|endif|define|undef|include|pragma|nullable)\b)")
_ATTRIBUTE = re.compile(r"^(?:@[\w.:]+|#?(?=\[))|(?<=\s)@[\w.:]+")
_TICKED = re.compile(r"(\b(?:fun|val|var|class|object|interface)\s[^`\"(=]*)`([^`]+)`")                            # Kotlin: fun `AC1 keeps 100`()
_DECLARES = re.compile(r"(?:[\w-]+(?:\(\w+\))?\s+)*?"
                       r"(?P<word>class|interface|struct|enum|record|object|trait|impl|extension|protocol|module|namespace)\b"
                       r"(?:\s+(?:class|struct)\b)?(?P<rest>.*)")
_TYPE_NAME = re.compile(r"\s+(?:[A-Z][A-Z0-9_]+\s+(?=(?!final\b)\w+\s*(?:final\b|[:{]|$)))?"                       # C++: class SHOP_API Cart
                        r"(?!(?:extends|implements|for|where|with)\b)(?:\w+(?:::|\.))*(?P<name>[A-Za-z_$][\w$]*)(?P<rest>.*)")
_NO_NAME = re.compile(r"\s*(?:$|[\"'{])|\s+(?:extends\b|implements\b|:)")
_VALUE = re.compile(r"(?:[\s*&]+\w+)?\s*[=;,)]|[\s*&]+\w+\s*[(\[]")                    # struct cart *make(...), struct cart c = {
_SUITE = re.compile(r"(?:\w+\.)?[fx]?(?:describe|context|suite)(?:\.(?:only|skip|each|concurrent|sequential|parallel|serial))*\s*[(\"'`A-Z]")
_NOT_A_NAME = frozenset("public protected private internal static async override virtual abstract sealed readonly const function pub".split())


def _label(line: str) -> str:
    return "@" + re.sub(r"\s+", " ", line.strip())[:60]


def _indent(line: str) -> int:
    line = line.expandtabs(4)
    return len(line) - len(line.lstrip())


def _past(s: str, i: int) -> int | None:
    """The position after the arguments in brackets at i: i when there are none, None when they go on in the next line."""
    if not re.match(r"\s*\(|\[", s[i:]):
        return i
    depth = 0
    for m in re.finditer(r"'(?:\\.|[^'\\])*'|[()\[\]{}]", s[i:]):
        depth += {"(": 1, "[": 1, "{": 1, ")": -1, "]": -1, "}": -1}.get(m[0], 0)
        if not depth:
            return i + m.end()
    return None


def _bare(line: str) -> str:
    """A line without strings, type parameters, comments, attributes and annotations. Empty when it holds nothing else. A name in backticks
    is one word in it: `_ticked_`."""
    s = re.sub(r'"(?:\\.|[^"\\])*"', '""', _TICKED.sub(r"\1_ticked_", line.strip()[:500]))
    while s:
        if s.startswith("//") or _DIRECTIVE.match(s):
            return ""
        if s.startswith("/*"):
            s = s.partition("*/")[2].lstrip()
            continue
        m = _ATTRIBUTE.search(s)
        if not m:
            break
        s = (s[:m.start()] + s[_past(s, m.end()) or len(s):]).strip()
    s, before = re.sub(r"\s(?://|/\*|#\s).*", "", s), None
    while s != before:
        s, before = re.sub(r"<[^<>]*>", "", s), s
    return s


def _name(name: str, line: str) -> str:
    return _TICKED.search(line.strip()[:500])[2] if name == "_ticked_" else name


def _declared(bare: str, path: str) -> tuple[str, str] | None:
    """('class' or 'namespace', the name or '') when a line declares a type or a namespace."""
    m = _DECLARES.match(re.sub(r"^type\s+(\w+)(?:\[[^\]]*\])?\s+(struct|interface)\b", r"\2 \1", bare))     # Go: type Cart struct
    if not m or m["word"] == "object" and path.endswith(".cs"):              # C#: the type of a value
        return None
    kind = "namespace" if m["word"] in ("module", "namespace") else "class"
    rest = re.sub(r"^[^{]*\sfor\s+[&\s]*", " ", m["rest"]) if m["word"] == "impl" else m["rest"]            # Rust: impl Display for Cart
    name = _TYPE_NAME.match(rest)
    if name:
        return None if _VALUE.match(name["rest"]) else (kind, name["name"])
    return (kind, "") if _NO_NAME.match(rest) else None


def _member_name(bare: str) -> tuple[str, bool]:
    """(the name of a member or '', whether it is followed by a parenthesis before any '=')."""
    head = bare.split("=")[0]
    called = next((n for n in re.findall(r"(~?[\w$]+[?!]?)\s*\(", head) if n not in _NOT_A_NAME), "")
    value = re.search(r"\b(?:val|var|let|const)\s+([\w$]+)", head)
    words = re.findall(r"[\w$]+", re.split(r"[{(;:]", re.sub(r"\[[^\]]*\]", "", head))[0])
    return (value[1] if value else called or (words[-1] if words else "")), bool(called)


def _blocks(lines: list[str], first: int, last: int) -> list[list[int]]:
    """[start, declaration, end] of every block in the body of the declaration in line `first`, at the smallest indentation below it. The
    comments and attributes directly above a declaration are part of its block."""
    body = [(_indent(lines[n - 1]), lines[n - 1].strip()) for n in range(first + 1, last + 1)]
    outer = _indent(lines[first - 1])
    depth = min((d for d, s in body if s and d > outer and not s.startswith(("//", "/*", "*")) and not _DIRECTIVE.match(s)
                 and not _ACCESS.fullmatch(s)), default=0)
    out: list[list[int]] = []
    if not 0 < depth < 400:                              # nothing below it, or no code: every level is a call of `_members`
        return out
    block: list[int] | None = None
    above, comment = 0, False                            # the first line of the comments and attributes in front; inside /* ... */
    for n, (d, s) in enumerate(body, first + 1):
        inside = comment
        comment = "*/" not in s if inside else s.startswith("/*") and "*/" not in s[2:]
        if not s:
            above = above if inside else 0
        elif inside or d > depth or d == depth and _CLOSES.match(s):
            if block:
                block[2] = n
        elif d < depth:
            if _CLOSES.match(s) or _ACCESS.fullmatch(s):
                block, above = None, 0
            elif block:                                  # no declaration: a directive, or a line of a long text
                block[2] = n
        elif not _bare(s):
            block, above = None, above or n
        else:
            block, above = [above or n, n, n], 0
            out.append(block)
    return out


def _members(path: str, lines: list[str], first: int, last: int, owner: str, suite: bool) -> list[tuple[str, str, int, int]]:
    """(name, kind, start, end) of everything inside a type, a namespace or a describe block (suite) that is an entry of its own."""
    out = []
    for start, at, end in _blocks(lines, first, last):
        label, bare, long = _label(lines[at - 1]), _bare(lines[at - 1]), end > at
        found = _declared(bare, path) if long else None
        if found:
            kind, name = found[0], _name(found[1], lines[at - 1])
            inner = f"{owner}{name}." if kind == "class" and name else owner
            out.append((inner[:-1] if inner != owner else label, kind, start, end))
            out += _members(path, lines, at, end, inner, False)
        elif long and not owner and _SUITE.match(bare):
            out.append((label, "region", start, end))
            out += _members(path, lines, at, end, "", True)
        else:
            name, called = _member_name(bare)
            if long or called:
                out.append((label if suite or not name else owner + _name(name, lines[at - 1]), "method", start, end))
    return out


def _top_level(lines: list[str], old: bool = False) -> list[list]:
    """[start, end, name] of the blocks that start in column 0. old: as 0.2.0 split a file, where a '{' or a label like `public:` on a line of
    its own started one too."""
    blocks: list[list] = []
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if not s:
            continue
        top = not line[0].isspace() and not line.startswith(_CONTINUE) and (old or s != "{" and not _ACCESS.fullmatch(s))
        if top or not blocks:
            blocks.append([i, i, _label(line) if top else "@(preamble)"])
        else:
            blocks[-1][1] = i
    return blocks


def region_symbols(path: str, text: str) -> list[dict]:
    """Indentation blocks: a block starts at a line in column 0 and runs to the line before the next one. Lines in column 0
    that close or continue a block ('}', 'else', comments, decorators, a '{' on its own) stay in the block they belong to. A block that
    declares a type or a namespace, or calls describe, also gives an entry for each of its members."""
    lines = text.removeprefix(chr(0xFEFF)).replace("\r\n", "\n").split("\n")
    seen: dict[str, int] = {}
    blocks = _top_level(lines)
    out = [_make(path, name, "region", s, e, lines, seen) for s, e, name in blocks]      # first, so that a member never takes their names
    for s, e, name in blocks:
        bare = _bare(lines[s - 1]) if e > s and name != "@(preamble)" else ""
        kind, owner = _declared(bare, path) or ("", "")
        suite = not kind and bool(_SUITE.match(bare))
        if kind or suite:
            owner = f"{_name(owner, lines[s - 1])}." if kind == "class" and owner else ""
            out += [_make(path, n, k, a, b, lines, seen) for n, k, a, b in _members(path, lines, s, e, owner, suite)]
    return _own_text(sorted(out, key=lambda s: s["start"]), lines)


# ---- the entries of 0.2.0 ----------------------------------------------------------------------------------

OLD = "0.2.0"           # the kind of such an entry


def old_entries(path: str, text: str, syms: list[dict], regions: bool) -> list[dict]:
    """What 0.2.0 gave for the same text, where it differs from today: a type with all its members, and other blocks in a file that is
    split by indentation. Only links that 0.2.0 recorded need it. `now`: the entries of today that hold the text of the old one."""
    lines = text.replace("\r\n", "\n").split("\n")
    seen: dict[str, int] = {}
    old = ([_make(path, name, OLD, s, e, lines, seen) for s, e, name in _top_level(lines, old=True)] if regions else
           [{**{k: s[k] for k in ("id", "name", "start", "end")}, "kind": OLD, "hash": s["whole"]} for s in syms if "whole" in s])
    today = {s["id"]: s["hash"] for s in syms}
    old = [o for o in old if today.get(o["id"]) != o["hash"]]
    holder: dict[int, dict] = {}                         # line -> the smallest entry around it
    for s in sorted(syms, key=lambda s: (s["start"], -s["end"])) if old else []:
        if s["name"] != MODULE:
            holder.update(dict.fromkeys(range(s["start"], s["end"] + 1), s))
    for o in old:
        now: dict[str, None] = {}
        for n in range(o["start"], min(o["end"], len(lines)) + 1):
            s = holder.get(n)                            # one that starts further up counts only for more than a brace
            if s and lines[n - 1].strip() and (o["start"] <= s["start"] and s["end"] <= o["end"] or re.search(r"\w", lines[n - 1])):
                now[s["id"]] = None
        o["now"] = list(now)
    return old


# ---- resolve -----------------------------------------------------------------------------------------------

def resolve(project: Path, path: str, text: str) -> dict:
    """{'resolver': ..., 'symbols': [...], 'old': [the entries of 0.2.0 that differ]} for one file."""
    if path.endswith(".py"):
        syms = python_symbols(path, text)
        if syms is not None:
            return {"resolver": "ast", "symbols": syms, "old": old_entries(path, text, syms, regions=False)}
    else:
        syms = ctags_symbols(project, path, text)
        if syms:
            return {"resolver": "ctags", "symbols": syms, "old": old_entries(path, text, syms, regions=False)}
    syms = region_symbols(path, text)
    if not syms:
        n = len(text.replace("\r\n", "\n").split("\n"))
        syms = [{"id": f"{path}::<file>", "name": "<file>", "kind": "file", "start": 1, "end": n, "hash": text_hash(text)}]
    return {"resolver": "regions", "symbols": syms, "old": old_entries(path, text, syms, regions=True)}
