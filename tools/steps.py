"""Where a change stands, and the one next step: the logic behind `check.py --go` and `--next`. Standard library only.

The process is decided here, from the files, and not remembered by the coordinator: a new session, or one whose context was compacted,
asks and goes on. `after_approval` looks at the approved documents, the task ticks, the symbols, the last checks and the logs, and
returns the first thing that is missing. A step that needs no judgement carries the command that does it (`auto`), and `--go` runs it;
every other step is for an agent, the coordinator or the developer, and says exactly what to hand over.
"""
from __future__ import annotations

import json
from pathlib import Path

import current
import links
import living
import records
import store
import strength
import tracing
from common import fingerprint_text, overview_path, specs_dir
from records import MAX_ATTEMPTS

SKIPPABLE = ("strength", "review", "checks")


class Step:
    """One next step: what to do, the commands or actions in order, and the part of a workflow that explains it.
    auto: the command that does the whole step, when it needs no judgement. stuck: what to do when that command fails."""

    def __init__(self, title: str, do: list[str] | None = None, read: str = "", auto: list[str] | None = None, stuck: list[str] | None = None) -> None:
        self.title, self.do, self.read, self.auto, self.stuck = title, do or [], read, auto, stuck or []

    def lines(self) -> list[str]:
        do = self.do or ["check.py <project> --go (it runs " + " ".join(self.auto or []) + ", and goes on)"]
        out = [f"NEXT: {self.title}"]
        n = 0
        for d in do:
            if d.startswith("    "):          # a brief to hand over as it is, or a text to show
                out.append("   " + d)
            else:
                n += 1
                out.append(f"  {n}. {d}")
        return out + ([f"  how: {self.read}"] if self.read else [])


def brief(lines: list[str]) -> list[str]:
    return ["    " + l for l in lines]


# ---- what is known -----------------------------------------------------------------------------------------

def evidence(project: Path, ch: dict) -> str:
    """Identifies the code, the tests and the documents a passed gate belongs to."""
    return strength.tree_hash(project) + "/" + fingerprint_text(ch["text"] + tracing.task_lines(ch["tasks"]))


def documents(project: Path, ch: dict) -> str:
    """The documents an agent has to read, by name: those of the change, and the living specs of its capabilities."""
    names = [ch["dir"] / n for n in ("proposal.md", "design.md", "tasks.md") if (ch["dir"] / n).is_file()]
    names += sorted((ch["dir"] / "specs").glob("*/spec.md"))
    caps = sorted({r["cap"] for r in ch["rows"] if r["cap"]})
    names += [p for p in (specs_dir(project) / c / "spec.md" for c in caps) if p.is_file()]
    return ", ".join(p.relative_to(project).as_posix() for p in names)


def test_work(project: Path, layout: dict, ops: dict[str, str], tasks: dict[str, dict], mentions: set[str]) -> tuple[list[str], list[str], list[str]]:
    """What is left for the test writer: criteria without a test, modified ones whose tests are as they were at the last archive, and
    removed ones that a test still names. mentions: numbers that stood in the text of a test file before the change (sample data, a comment)
    without a test of that name; for them only the name of a test counts."""
    syms, files = current.current_symbols(project), current.current_files(project)
    acs = {i for i in ops if i.startswith("AC-")}
    _nodes, edges = links.test_links(project, layout, acs, syms, files)
    tests: dict[str, list[str]] = {}
    for t, ac, _k in edges:
        if "::" in t or ops[ac] != "ADDED" or ac not in mentions:
            tests.setdefault(ac, []).append(t)
    old: dict[str, str] = {}
    for cap in living.load_living(project):
        base = store.read_baseline(project, cap)
        old.update({i: h for i, (kind, _t, h) in (base or {"nodes": {}})["nodes"].items() if kind == "test"})
    unedited = current.unchanged(old, syms) | {f for f, h in files.items() if old.get(f) == h}
    as_it_was = lambda test: test in unedited or test.split("::")[0] in unedited  # noqa: E731    (the archive may know only its file)
    built = {i for t in tasks.values() if t["done"] for i in t["serves"]}
    missing = [a for a in acs if ops[a] != "REMOVED" and not tests.get(a)]
    same = [a for a in acs if ops[a] == "MODIFIED" and a not in built and tests.get(a) and all(as_it_was(t) for t in tests[a])]
    left = [a for a in acs if ops[a] == "REMOVED" and any("::" in t for t in tests.get(a, []))]
    return tuple(sorted(x, key=living.id_key) for x in (missing, same, left))


# ---- the steps after the approval --------------------------------------------------------------------------

class Situation:
    """Everything the decision needs about one approved change."""

    def __init__(self, project: Path, layout: dict, name: str, feat: dict, ch: dict, ops: dict[str, str], has_baseline: bool,
                 checks: list, overview_gaps: list[str], build_approved: bool) -> None:
        self.project, self.layout, self.name, self.feat, self.ch, self.ops = project, layout, name, feat, ch, ops
        self.has_baseline, self.checks, self.overview_gaps, self.build_approved = has_baseline, checks, overview_gaps, build_approved
        self.skipped = feat.get("skipped") or {}
        try:
            self.mentions = set(json.loads((ch["dir"] / "baseline.json").read_text(encoding="utf-8")).get("mentions") or [])
        except (OSError, ValueError):
            self.mentions = set()

    def noted(self, key: str) -> str | None:
        return current.noted(self.project, f"{self.name}:{key}")

    def hand_over(self, *lines: str) -> list[str]:
        return brief([f"Project: {self.project.as_posix()}", f"Change: {self.name}", *lines, f"Read: {documents(self.project, self.ch)}"])


def after_approval(s: Situation) -> Step:
    tasks = tracing.parse_tasks(s.ch["tasks_text"])
    if not tasks:
        return Step("the change has no task list", ["write the tasks", 'check.py <project> --amend --note "added the task list" --go'], "workflows/update.md")
    serves_ac = lambda t: any(i.startswith("AC-") for i in tasks[t]["serves"])  # noqa: E731
    first = next((n for n, t in enumerate(tasks) if serves_ac(t)), len(tasks))
    before_tests = [t for t in list(tasks)[:first] if not tasks[t]["done"]]
    started = any(tasks[t]["done"] for t in tasks if serves_ac(t))
    missing, same, left = test_work(s.project, s.layout, s.ops, tasks, s.mentions)
    if not s.has_baseline and not started and missing:
        return Step("record the tests that exist before the change", auto=["--baseline"])
    if before_tests and not started:
        return _task(s, before_tests[0], tasks[before_tests[0]])
    if missing or same or left:
        work = [f"write new tests for {', '.join(missing)}"] * bool(missing) \
            + [f"change the tests of {', '.join(same)} to the new behaviour"] * bool(same) + [f"delete the tests of {', '.join(left)}"] * bool(left)
        return Step("the tests: " + "; ".join(work), [
            "start the agent tracespec-test-writer with exactly this, and nothing about the code:", *s.hand_over("Your work: " + "; ".join(work)),
            "check.py <project> --go"], "workflows/apply.md, Tests")
    if not started and s.noted("gate3") is None:
        return Step("check the tests before any code is written", auto=["--gate", "3"], read="workflows/apply.md, Tests", stuck=[
            "a finding about a test goes back to tracespec-test-writer, as it is printed; one about a document: workflows/update.md"])
    todo = [t for t in tasks if not tasks[t]["done"]]
    if todo:
        ready = [t for t in todo if all(tasks.get(n, {"done": False})["done"] for n in tasks[t]["needs"])]
        if not ready:
            return Step(f"{', '.join(todo)} wait for tasks that do not exist or wait for each other", [
                "correct the 'needs' in the task list", 'check.py <project> --amend --note "..." --go'], "workflows/update.md")
        return _task(s, ready[0], tasks[ready[0]])
    return _verify(s, tasks)


def _task(s: Situation, tid: str, task: dict) -> Step:
    """Build one task: at most MAX_ATTEMPTS coding attempts, each logged before it starts and judged by the tests afterwards."""
    tries, tree = records.attempts(s.ch["dir"] / "build_loop.md", tid), strength.tree_hash(s.project)
    title, seen = f"{tid}: {task['text'][:90]}", s.noted(f"{tid}:tree")
    done = Step(f"{title}: is it done?", auto=["--task-done", tid])
    if tries and records.is_open(tries[-1]):
        if seen is None or not current.has_snapshot(s.project, f"{s.name}/{tid}"):       # the cache is gone, or another computer
            return Step(title, auto=["--task-start", tid])
        if seen != tree:
            return done
        n, before = len(tries), tries[-1][1]
        idea = [f"This attempt: {tries[-1][2]}"] if tries[-1][2] else []
        known = n > 1 or any(t != tid and records.attempts(s.ch["dir"] / "build_loop.md", t) for t in tracing.parse_tasks(s.ch["tasks_text"]))
        return Step(f"{title}: attempt {n} of {max(n, MAX_ATTEMPTS)}", [
            ("send the tracespec-coder that built the task before (it knows the documents and the code already; start a new one only when it is "
             "gone)" if known else "start the agent tracespec-coder with") + " exactly this, and nothing about how a test checks something:",
            *s.hand_over(f"Task: {tid} {task['text']}", f"Criteria before this attempt: {before}", *idea), "check.py <project> --go",
            f"(only when nothing is left to build in {tid}: check.py <project> --task-done {tid} --go)"], "workflows/apply.md, Code")
    if tries and seen is not None and seen != tree:                                     # for example, a wrong test was corrected
        return done
    if len(tries) >= MAX_ATTEMPTS:
        return Step(f"{tid} is not done after {len(tries)} coding attempts: {tries[-1][3]}", [
            "tell the developer which criteria still fail and what was tried (build_loop.md), and ask how to go on",
            f'one more attempt, when they allow it: check.py <project> --task-start {tid} --by "<name>" --note "<what it does differently>" --go'],
            "workflows/apply.md, When something is wrong")
    if tries:
        return Step(f"{tid}: attempt {len(tries)} of {MAX_ATTEMPTS} did not finish it: {tries[-1][3]}", [
            "find what is missing or wrong, from the criterion and the reason of the failure, not from the test's code",
            f'check.py <project> --task-start {tid} --note "<what the next attempt does differently>" --go',
            "a test that contradicts its criterion, or a gap in the documents, is not a coding attempt"], "workflows/apply.md, When something is wrong")
    return Step(title, auto=["--task-start", tid])


def _verify(s: Situation, tasks: dict[str, dict]) -> Step:
    """Every task is done: the checks, the strength of the tests, the review, the overview, and the close."""
    if s.noted("gate4") != evidence(s.project, s.ch):
        return Step("every task is done: check the whole build", auto=["--gate", "4"], read="workflows/verify.md", stuck=[
            "a failing test or criterion: a new task for it in the task list (`--amend`), built like the others",
            "a file outside 'Affected areas': revert it, or add the path to the documents (`--amend`)"])
    if s.checks and "checks" not in s.skipped and s.noted("checks") != strength.tree_hash(s.project):
        return Step("the project's own checks", auto=["--checks"], read="workflows/verify.md", stuck=[
            "send tracespec-coder the failing check and its output (for a test file: tracespec-test-writer)"])
    built = [x for t in tasks.values() for x in t["symbols"]]
    if s.layout["strength"] and "strength" not in s.skipped and strength.measurable(built) \
            and s.noted("strength") != strength.tree_hash(s.project):
        return Step("would the tests notice wrong code?", auto=["--strength"], read="workflows/verify.md, Test strength", stuck=[
            "fix the reason it could not be measured",
            'or, when the developer agrees to go on without it: check.py <project> --skip strength --by "<name>" --words "<their words>" --go'])
    found = records.findings(check_log(s.ch))
    unsettled = [f for f in found if f["open"]]
    if unsettled and not any(f["id"].startswith("IR-") for f in unsettled):
        return _settle(unsettled, "no test notices when this code breaks", "workflows/verify.md, Test strength")
    if not overview_path(s.project, s.layout, s.name).is_file():
        return Step("start the developer overview", auto=["--overview"])
    rel = overview_path(s.project, s.layout, s.name).relative_to(s.project).as_posix()
    if not any(f["id"].startswith("IR-") for f in found) and "review" not in s.skipped:
        early = s.feat.get("passedBefore") or []
        files = sorted({f for t in tasks.values() for f in t["files"]})
        return Step("the independent review", [
            "start the agent tracespec-reviewer with exactly this, not your own summary (it records its findings itself):",
            *s.hand_over(f"Code of the change: {', '.join(files) or 'see git status'}",
                         *([f"Look at these first, their tests passed before the code was written: {', '.join(early)}"] if early else [])),
            *([f"while it works, write {rel}: its three sections, from the code that was built"] if s.overview_gaps else []),
            "check.py <project> --go"], "workflows/verify.md, Review and Overview")
    if unsettled:
        return _settle(unsettled, "found by the independent review", "workflows/verify.md, Review")
    if s.overview_gaps:
        return Step(f"write the developer overview {rel}", ["its three sections, from the code that was built", *s.overview_gaps[:4], "check.py <project> --go"],
                    "workflows/verify.md, Overview")
    if not s.build_approved:
        return Step("ask the developer to approve the build (approveBuild is on)", [
            f"say in a few lines what was built, point to {rel}, and ask one question: approve the build?",
            'check.py <project> --approve build --by "<name>" --words "<their exact words>" --go'], "workflows/archive.md")
    return Step("everything is in place: close the change", auto=["--archive"], read="workflows/archive.md")


def _settle(found: list[dict], what: str, read: str) -> Step:
    first = found[0]["id"]
    shown = brief([f"{f['id']} {f['text']}" + (f" ({f['outcome']})" if f["outcome"] else "") for f in found])
    if first.startswith("ST-"):
        ways = ["a criterion says what should happen, and no test checks it: start tracespec-test-writer with the criterion and the input, for "
                'example "AC-3 at exactly 100" (never the code or the break), then --go: the row settles itself once the tests notice it']
    else:
        ways = ["a defect: tracespec-test-writer writes a test that fails first, then a task for it in the task list and `--amend --note \"...\" "
                f'--go`; when it is built: check.py <project> --settle {first} --as fixed --note "T-n" --go']
    return Step(f"settle {', '.join(f['id'] for f in found)}: {what}", [
        *shown, *ways, f'nothing to do: check.py <project> --settle {first} --as not-a-problem --note "<why>" --go',
        "the documents do not say what should happen: the developer decides (workflows/update.md), or does it later: "
        f'--settle {first} --as follow-up --by "<name>" --words "<their words>" --go'], read)


def check_log(ch: dict) -> str:
    try:
        return (ch["dir"] / "review_log.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
