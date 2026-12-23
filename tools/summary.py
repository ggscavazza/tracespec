"""The two texts the developer gets to see: the proposal before the approval and the report after the close. Standard library only.

Both are put together from the files, so that what the developer approves is what the documents say, and what the report claims is what
the tool recorded. The coordinator passes them on in the developer's language and may leave things out, never add to them.
"""
from __future__ import annotations

from pathlib import Path

import links
import living
import records
import tracing
from common import overview_path

SIGN = {"ADDED": "+", "MODIFIED": "~"}


def _text(row: dict) -> str:
    """The sentence of a delta row: the rule, the criterion or the reason it goes away."""
    n = 2 if row["id"].startswith("AC-") and row["op"] != "REMOVED" else 1
    return row["cells"][n] if len(row["cells"]) > n else ""


def proposal(title: str, version: str, ch: dict, caps: dict[str, dict], areas: list[tuple[str, str]], unclear: list[str]) -> list[str]:
    """One screen: the goal, what changes per capability (each rule with its criteria), the assumptions, the files."""
    out = [f"{title}, proposal v{version}"]
    named = tracing.named_rows(ch["proposal"] or "")
    out += [f"Goal: {tracing.cell(r, 'goal', fallback=1)}" for i, r in named.items() if i.startswith("G-")]
    by_cap: dict[str, list[dict]] = {}
    for r in ch["rows"]:
        by_cap.setdefault(r["cap"] or "(no capability)", []).append(r)
    for cap, rows in by_cap.items():
        old = caps.get(cap)
        out.append(f"{cap}" + ("" if old else " (new)") + ":")
        shown: set[str] = set()

        def line(r: dict, indent: str) -> None:
            shown.add(r["id"])
            row = (old or living.empty_cap()).get(living.table_of(r["id"]) or "", {}).get(r["id"])
            was = "" if not row else row[2] if r["id"].startswith("AC-") and len(row) > 2 else row[1]
            if r["op"] == "REMOVED":
                out.append(f"{indent}- {r['id']} {was} (goes away: {_text(r)})")
                return
            out.append(f"{indent}{SIGN.get(r['op'], '?')} {r['id']} {_text(r)}")
            if r["op"] == "MODIFIED" and was:
                out.append(f"{indent}    was: {was}")

        for rule in [r for r in rows if not r["id"].startswith("AC-")]:
            line(rule, "  ")
            for ac in rows:
                if ac["id"].startswith("AC-") and ac["id"] not in shown and rule["id"] in tracing.ids_of(ac["cells"][1] if len(ac["cells"]) > 1 else ""):
                    line(ac, "      ")
        for r in rows:
            if r["id"] not in shown:
                line(r, "  ")
    accepted = [f"  {i} {tracing.cell(r, 'item', 'assumption', fallback=1)}" for i, r in named.items() if i.startswith("ASM-")
                and "withdrawn" not in " ".join(r.values()).lower()]
    out += ["Assumptions that this accepts:", *accepted] if accepted else []
    out += ["Files: " + ", ".join(f"{p} ({what})" if what else p for p, what in areas)] if areas else []
    out += ["Not clear yet:", *(f"  {u}" for u in unclear)] if unclear else []
    return out


def closing(project: Path, layout: dict, name: str, feat: dict, ch: dict, model: dict, files: list[str]) -> list[str]:
    """The facts of a finished change, from what the tool recorded."""
    out = [f"{feat.get('title') or name}: closed"]
    by_cap: dict[str, dict[str, list[str]]] = {}
    for r in ch["rows"]:
        by_cap.setdefault(r["cap"], {}).setdefault(r["op"], []).append(r["id"])
    word = {"ADDED": "added", "MODIFIED": "changed", "REMOVED": "withdrawn"}
    out += [f"{cap}: " + "; ".join(f"{word[op]} {', '.join(ids)}" for op, ids in ops.items() if op in word) for cap, ops in by_cap.items()]
    passed = sum(1 for v in model["ac_result"].values() if v == "PASS")
    out.append(f"tests: {passed} of {len(model['ac_result'])} criteria pass; {len(model['cases'])} tests in all")
    s = feat.get("strength") or {}
    if s.get("tried"):
        out.append(f"test strength: the tests noticed {s['noticed']} of {s['tried']} deliberate breaks")
    tries = {t: len(records.attempts(ch["dir"] / "build_loop.md", t)) for t in model["task_rows"]}
    if any(tries.values()):
        out.append("coding attempts: " + ", ".join(f"{t} {n}" for t, n in tries.items() if n))
    try:
        log = (ch["dir"] / "review_log.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        log = ""
    found = [f for f in records.findings(log) if f["text"].lower() != "no findings"]
    counts: dict[str, int] = {}
    for f in found:
        counts[f["outcome"].lower()] = counts.get(f["outcome"].lower(), 0) + 1
    out.append("findings: " + (", ".join(f"{n} {o}" for o, n in counts.items()) if found else "none"))
    out += [f"  left for later: {f['id']} {f['text']} ({f['why']})" for f in found if f["outcome"].lower().startswith("follow-up")]
    out += [f"skipped: {what}: {why}" for what, why in (feat.get("skipped") or {}).items()]
    out += [f"files: {', '.join(files)}"] if files else []
    out.append(f"to read: {overview_path(project, layout, name).relative_to(project).as_posix()}")
    refs = [x for i, r in tracing.named_rows(ch["proposal"] or "").items() if i.startswith("G-") for x in links.refs_of(tracing.cell(r, "ref"))]
    refs += [x for m in links.HEADER_REF.finditer(ch["proposal"] or "") for x in links.refs_of(m.group(1)) if x not in refs and "<<" not in x]
    rules = sorted((r["id"] for r in ch["rows"] if not r["id"].startswith("AC-")), key=tracing.id_key)
    out.append(f"left to do: read the diff, commit it together with .tracespec/ and the overview, for example as "
               f"\"{feat.get('title') or name}\" with the line \"TraceSpec: {name} ({', '.join([*rules, *dict.fromkeys(refs)])})\"")
    return out
