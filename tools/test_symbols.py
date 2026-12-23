"""Tests of what an entry of a source file stands for: a class without its members, and one entry per member in other languages.
Run: python -m unittest test_symbols   (from the tools folder)"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from collections import namedtuple
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import current  # noqa: E402
import store  # noqa: E402
import symbols  # noqa: E402
from test_flow import DELTA_1, DELTA_2, TASKS_2, TASKS_OPEN, Env  # noqa: E402
from test_kit import RealEnv  # noqa: E402

LAYOUT = {"tests": ["tests/**"], "code": ["shop/**"], "protected": []}

PY = '''\
class Cart:
    LIMIT = 100

    def add(self, x):
        return x

    class Line:
        def price(self):
            return 5

    def total(self):
        return 1
'''

CSHARP = '''\
using System;

namespace Shop
{
    /// <summary>A cart.</summary>
    public class Cart
    {
        private readonly int limit = 100;

        public decimal Total(decimal sum)
        {
            return sum > limit ? sum * 0.9m : sum;
        }

        public decimal Total() => Total(0);

        public string Name
        {
            get { return "cart"; }
        }

        // how many
        public int Count()
        {
            return 1;
        }
    }
}
'''

JAVA = '''\
package shop;

class CartTest {
    @Test
    void AC1_keeps_100() {
        assertEquals(100, new Cart().total(100));
    }

    @Test
    void AC2_takes_10_percent_off() {
        assertEquals(180, new Cart().total(200));
    }
}
'''

TS = '''\
export function total(sum: number): number {
  return sum > 100 ? sum * 0.9 : sum;
}

export class Cart {
  add(a: number) {
    return a;
  }

  remove(a: number) {
    return -a;
  }
}

describe('cart', () => {
  it('AC1 keeps 100', () => {
    expect(total(100)).toBe(100);
  });

  it('AC2 takes 10% off', () => {
    expect(total(200)).toBe(180);
  });
});
'''

CPP = '''\
#include <vector>

class Cart {
public:
    int total(int sum) {
        return sum;
    }

    int count() const {
        return 1;
    }

private:
    int limit_ = 100;

    int twice(int v) {
        return v * 2;
    }
};
'''

KOTLIN = '''\
package shop

class CartTest {
    @Test
    fun `AC1 keeps 100`() {
        assertEquals(100, total(100))
    }

    @Test
    fun `AC2 takes 10 percent off`() {
        assertEquals(180, total(200))
    }
}
'''

# a test class and a describe block that hold the number of a criterion, with a test that holds none, and what a run calls them
PY_TESTS = "class Test_AC1_total:\n    def test_sum(self):\n        assert 1 + 2 == 3\n\n\ndef test_AC2_b():\n    pass\n"
PY_CASES = [("Test_AC1_total.test_sum", "pass"), ("test_AC2_b", "pass")]
TS_TESTS = "describe('AC1 total', () => {\n  it('keeps 100', () => {\n    expect(total(100)).toBe(100);\n  });\n});\n"
TS_CASES = [("AC1 total keeps 100", "pass"), ("test_AC2_b", "pass")]

# code that 0.2.0 linked: the names it gave, an edit of the class itself, and an edit of each method that lies in the first link
Old = namedtuple("Old", "path text links own methods")
OLD = (
    Old("shop/cart.ts", TS[:TS.index("\ndescribe(")], ["@export class Cart {"],
        ("  add(a: number) {", "  limit = 100;\n\n  add(a: number) {"),
        {"Cart.add": ("return a;", "return a + 0;"), "Cart.remove": ("return -a;", "return 0 - a;")}),
    Old("shop/Cart.cs", CSHARP, ["@{", "@namespace Shop"],
        ("limit = 100", "limit = 101"),
        {"Cart.Total": ("sum * 0.9m", "sum * 0.8m"), "Cart.Total#2": ("Total(0)", "Total(1)"),
         "Cart.Name": ('"cart"', '"basket"'), "Cart.Count": ("return 1;", "return 2;")}))

CTAGS = "\n".join(json.dumps(t) for t in (
    {"_type": "tag", "name": "Cart", "kind": "class", "line": 1, "end": 9},
    {"_type": "tag", "name": "add", "kind": "method", "line": 3, "end": 5, "scope": "class:Cart"}))
CTAGS_LINES = ["class Cart {", "  limit = 100;", "  add(a) {", "    return a;", "  }", "", "  name = 'cart';", "", "}"]


def entries(path, text):
    """The entries of a file, in order, on a machine without universal-ctags."""
    with mock.patch.object(symbols, "ctags_available", return_value=None):
        return symbols.resolve(Path("."), path, text)["symbols"]


def name(s):
    """The name in the id of an entry (path::name): it is unique in the file, with #2 for a second one."""
    return s["id"].split("::", 1)[1]


def names(path, text):
    return [name(s) for s in entries(path, text)]


def hashes(syms):
    return {name(s): s["hash"] for s in syms}


def differing(before, after):
    """The names whose hash is not the same in two lists of entries, which must hold the same names."""
    a, b = hashes(before), hashes(after)
    assert list(a) == list(b), (list(a), list(b))
    return [n for n in a if a[n] != b[n]]


def changed(path, text, old, new):
    """The names whose hash changes when one piece of the text is edited."""
    assert text.count(old) == 1, (old, text.count(old))
    return differing(entries(path, text), entries(path, text.replace(old, new)))


def missed_lines(samples):
    """The lines, as path:line, where an edit changes the name or the hash of no entry."""
    missed = []
    for path, text in samples:
        before = [(name(s), s["hash"]) for s in entries(path, text)]
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if line.strip():
                after = entries(path, "\n".join(lines[:i] + [line + " x"] + lines[i + 1:]) + "\n")
                if [(name(s), s["hash"]) for s in after] == before:
                    missed.append(f"{path}:{i + 1}")
    return missed


def edit(text, piece):
    old, new = piece
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def as_020(syms, text):
    """The same entries with the hash 0.2.0 gave a class: that of its whole text, methods included."""
    out = []
    for s in syms:
        s = {k: v for k, v in s.items() if k != "whole"}
        if name(s) in ("Cart", "Test_AC1_total"):
            s["hash"] = symbols.text_hash("\n".join(text.splitlines()[s["start"] - 1:s["end"]]))
        if not name(s).startswith("Test_AC1_total."):          # 0.2.0 linked no test whose own name holds no number
            out.append(s)
    return out


NO_START = ("}", ")", "]", "end", "else", "elif", "except", "finally", "case ", "//", "#", "/*", "*", "<!--", "-->", "@")


def regions_020(path, text):
    """What 0.2.0 gave for a file in another language without universal-ctags: a block from each line in column 0 to the next one."""
    lines, out, seen = text.splitlines(), [], {}
    starts = [i for i, line in enumerate(lines) if line.strip() and not line[0].isspace() and not line.startswith(NO_START)]
    for start, end in zip(starts, starts[1:] + [len(lines)]):
        while not lines[end - 1].strip():
            end -= 1
        title = "@" + " ".join(lines[start].split())[:60]
        seen[title] = seen.get(title, 0) + 1
        if seen[title] > 1:
            title += f"#{seen[title]}"
        out.append({"id": f"{path}::{title}", "name": title, "kind": "region", "start": start + 1, "end": end,
                    "hash": symbols.text_hash("\n".join(lines[start:end]))})
    return out


@contextlib.contextmanager
def version_020(root):
    """The commands inside it see the entries of 0.2.0; none of these stay in the cache."""
    resolve = symbols.resolve

    def resolve_020(project, path, text):
        r = resolve(project, path, text)
        return {**r, "symbols": regions_020(path, text) if r["resolver"] == "regions" else as_020(r["symbols"], text)}
    empty_cache(root)
    with mock.patch.object(symbols, "resolve", side_effect=resolve_020):
        yield
    empty_cache(root)


def recorded(env, path, cap="checkout"):
    """The links of the baseline to one file: {id: hash}."""
    nodes = store.read_baseline(env.root, cap)["nodes"]
    return {i: n[2] for i, n in nodes.items() if i.startswith(path + "::")}


def tick_tasks(env, path, ids):
    """Every task of add-cart is done, and the line of T-2 names these entries."""
    env.tasks_file("add-cart").write_text(
        "- [x] T-1 Skeleton (serves D-1)\n"
        f"- [x] T-2 Total (serves FR-1, FR-2, AC-1, AC-2, needs T-1) files: {path} symbols: {' ;; '.join(ids)}\n")


def archived_after_the_update(env, old, names, started_by_020):
    """Change add-cart, whose finished task names these entries of `old`, archived by the present version; returns the output."""
    write(env.root, old.path, old.text)
    env.add_change("add-cart", DELTA_1, TASKS_OPEN)
    for run in (lambda: env.run("--baseline"), lambda: env.approve("add-cart")):
        rc, out = run()
        assert rc == 0, out
    path = env.root / ".tracespec/changes/add-cart/baseline.json"
    start = json.loads(path.read_text(encoding="utf-8"))
    if started_by_020:
        start.pop("mentions", None)
        path.write_text(json.dumps(start), encoding="utf-8")
    else:
        assert "mentions" in start, sorted(start)
    tick_tasks(env, old.path, [f"{old.path}::{n}" for n in names])
    rc, out = env.run("--archive", "--ir-open", "0", "--change", "add-cart")
    assert rc == 0, out
    return out


def archived_by_020(env, old):
    """Change add-cart, archived and tested with 0.2.0, whose code is the links of `old`."""
    write(env.root, old.path, old.text)
    ids = [f"{old.path}::{n}" for n in old.links]
    env.add_change("add-cart", DELTA_1, TASKS_OPEN)
    rc, out = env.approve("add-cart")
    assert rc == 0, out
    tick_tasks(env, old.path, ids)
    with version_020(env.root):
        for args in (("--archive", "--ir-open", "0", "--change", "add-cart"), ("--audit",)):       # the audit records a run of the tests
            rc, out = env.run(*args)
            assert rc == 0, out
    want = {s["id"]: s["hash"] for s in regions_020(old.path, old.text) if s["id"] in ids}
    assert len(want) == len(ids) and recorded(env, old.path) == want, (recorded(env, old.path), want)


@contextlib.contextmanager
def old_project(old, kind=Env):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        env = kind(tmp)
        archived_by_020(env, old)
        yield env


def archive_another(env, cap, path="shop/invoice.py", link="invoice"):
    """Archive a change of `cap` that has nothing to do with the code that is already linked; returns the output."""
    purpose = "Purpose: Invoices are built from the checkout total.\n" if cap != "checkout" else ""
    env.add_change("add-invoice", f"# Delta: {cap}\n{purpose}## ADDED\n### Rules\n| ID | Rule | Source |\n|---|---|---|\n"
                   "| FR-10 | An invoice shows the total | Q-1 |\n### Criteria\n| ID | Covers | Given / When / Then | Source |\n"
                   "|---|---|---|---|\n| AC-10 | FR-10 | invoice([1]) shows 1 | Q-1 |\n",
                   "- [ ] T-1 Invoice (serves D-1, FR-10, AC-10)\n", cap=cap)
    rc, out = env.approve("add-invoice")
    assert rc == 0, out
    write(env.root, "shop/invoice.py", "def invoice(items):\n    return sum(items)\n")
    write(env.root, "tests/test_invoice.py", "def test_AC10_i():\n    pass\n")
    env.tasks_file("add-invoice").write_text(
        f"- [x] T-1 Invoice (serves D-1, FR-10, AC-10) files: {path} symbols: {path}::{link}\n")
    if not isinstance(env, RealEnv):                           # that one runs its tests
        env.set_cases([("test_AC1_a", "pass"), ("test_AC2_b", "pass"), ("test_AC10_i", "pass")])
    rc, out = env.run("--archive", "--ir-open", "0", "--change", "add-invoice")
    assert rc == 0, out
    return out


def write(root, rel, text):
    (Path(root) / rel).write_bytes(text.encode("utf-8"))


def write_cart(root, text):
    write(root, "shop/cart.py", text)


def empty_cache(root):
    """As in a fresh clone: the cache is not in git, so every file is read again."""
    with store.cache(root) as conn:
        conn.execute("DELETE FROM symcache")
        conn.execute("DELETE FROM filecache")
        conn.commit()


# ---- a class stands for its own text -----------------------------------------------------------------------

class ClassTextTests(unittest.TestCase):
    def test_AC1_an_edit_of_a_method_changes_the_method_and_not_its_class(self):
        got = changed("shop/cart.py", PY, "return 1\n", "return 2\n")
        self.assertIn("Cart.total", got)
        for other in ("Cart", "Cart.add", "Cart.Line.price"):
            self.assertIn(other, names("shop/cart.py", PY))
            self.assertNotIn(other, got)

    def test_AC2_an_edit_of_a_line_of_the_class_itself_changes_only_the_class(self):
        self.assertEqual(changed("shop/cart.py", PY, "LIMIT = 100", "LIMIT = 101"), ["Cart"])

    def test_AC3_an_edit_in_a_nested_class_changes_only_the_method_that_was_edited(self):
        self.assertEqual(changed("shop/cart.py", PY, "return 5", "return 6"), ["Cart.Line.price"])

    def test_AC4_with_ctags_a_class_does_not_hold_its_methods(self):
        def edited(line=None):
            lines = [text + " // edited" if n == line else text for n, text in enumerate(CTAGS_LINES, 1)]
            return symbols.parse_ctags_json(CTAGS, "shop/cart.js", "\n".join(lines) + "\n")
        self.assertEqual({s["id"] for s in edited()}, {"shop/cart.js::Cart", "shop/cart.js::Cart.add"})
        self.assertEqual(differing(edited(), edited(line=4)), ["Cart.add"])
        self.assertEqual(differing(edited(), edited(line=2)), ["Cart"])


# ---- one entry per member without universal-ctags ----------------------------------------------------------

class MemberTests(unittest.TestCase):
    def test_AC6_a_csharp_class_gets_one_entry_per_member(self):
        self.assertEqual(names("Shop/Cart.cs", CSHARP),
                         ["@using System;", "@namespace Shop", "Cart", "Cart.Total", "Cart.Total#2", "Cart.Name", "Cart.Count"])

    def test_AC7_an_edit_of_a_csharp_method_changes_only_that_method(self):
        self.assertEqual(changed("Shop/Cart.cs", CSHARP, "return 1;", "return 2;"), ["Cart.Count"])

    def test_AC8_a_java_test_holds_its_annotation_and_nothing_of_its_neighbours(self):
        found = {name(s): s for s in entries("CartTest.java", JAVA)}
        self.assertIn("CartTest.AC1_keeps_100", found)
        test = found["CartTest.AC1_keeps_100"]
        self.assertEqual((test["start"], test["end"]), (4, 7))
        self.assertEqual(changed("CartTest.java", JAVA, "assertEquals(100, ", "assertEquals(101, "), ["CartTest.AC1_keeps_100"])

    def test_AC8_an_annotation_with_arguments_belongs_to_its_member_and_does_not_name_it(self):
        above = JAVA.replace("    @Test\n    void AC1", '    @DisplayName("keeps (100)")\n    @Test\n    void AC1')
        same_line = JAVA.replace("    @Test\n    void ", "    @Test(timeout = 5) void ")
        csharp = ('public class CartTest\n{\n    [Theory(DisplayName = "keeps (100)")]\n    public void AC1_keeps_100()\n    {\n'
                  '        Assert.Equal(100, new Cart().Total(100));\n    }\n\n    [Fact]\n    public void AC2_takes_10_percent_off()\n    {\n'
                  '        Assert.Equal(180, new Cart().Total(200));\n    }\n}\n')
        for case, path, text, lines, old, new in (
                ("java, above", "CartTest.java", above, (4, 8), '"keeps (100)"', '"holds (100)"'),
                ("java, same line", "CartTest.java", same_line, (4, 6), "(timeout = 5) void AC1", "(timeout = 6) void AC1"),
                ("csharp, above", "CartTest.cs", csharp, (3, 7), '"keeps (100)"', '"holds (100)"')):
            with self.subTest(case):
                found = {name(s): s for s in entries(path, text)}
                self.assertEqual([n for n in found if n.startswith("CartTest.")],
                                 ["CartTest.AC1_keeps_100", "CartTest.AC2_takes_10_percent_off"])
                test = found["CartTest.AC1_keeps_100"]
                self.assertEqual((test["start"], test["end"]), lines)
                self.assertEqual(changed(path, text, old, new), ["CartTest.AC1_keeps_100"])

    def test_AC9_a_typescript_file_gets_one_entry_per_method_and_per_test(self):
        self.assertEqual(names("cart.test.ts", TS),
                         ["@export function total(sum: number): number {", "@export class Cart {", "Cart.add", "Cart.remove",
                          "@describe('cart', () => {", "@it('AC1 keeps 100', () => {", "@it('AC2 takes 10% off', () => {"])

    def test_AC6_a_byte_order_mark_changes_no_name(self):
        self.assertEqual(names("Shop/Cart.cs", "\ufeff" + CSHARP),
                         ["@using System;", "@namespace Shop", "Cart", "Cart.Total", "Cart.Total#2", "Cart.Name", "Cart.Count"])

    def test_AC8_labels_in_column_0_do_not_end_a_cpp_class(self):
        self.assertEqual([n for n in names("shop/cart.cpp", CPP) if n.startswith("Cart.")], ["Cart.total", "Cart.count", "Cart.twice"])
        for member, old, new in (("Cart.total", "return sum;", "return sum + 0;"), ("Cart.count", "return 1;", "return 2;"),
                                 ("Cart.twice", "v * 2", "v + v")):
            self.assertEqual(changed("shop/cart.cpp", CPP, old, new), [member])

    def test_AC8_a_kotlin_test_named_in_backticks_has_its_name_in_full(self):
        self.assertEqual([n for n in names("CartTest.kt", KOTLIN) if n.startswith("CartTest.")],
                         ["CartTest.AC1 keeps 100", "CartTest.AC2 takes 10 percent off"])
        self.assertEqual(changed("CartTest.kt", KOTLIN, "assertEquals(100, ", "assertEquals(101, "), ["CartTest.AC1 keeps 100"])

    def test_AC10_an_edit_of_any_line_changes_an_entry(self):
        self.assertEqual(missed_lines((("Shop/Cart.cs", CSHARP), ("CartTest.java", JAVA), ("cart.test.ts", TS))), [])

    def test_AC10_an_edit_of_any_line_of_a_cpp_or_kotlin_file_changes_an_entry(self):
        self.assertEqual(missed_lines((("shop/cart.cpp", CPP), ("CartTest.kt", KOTLIN))), [])

    def test_AC11_a_type_on_one_line_is_one_entry(self):
        self.assertEqual(names("a.java", "class A { int b() { return 1; } }\n"), ["@class A { int b() { return 1; } }"])


# ---- the audit, and the links and the cache of 0.2.0 -------------------------------------------------------

class ClassLinkTests(unittest.TestCase):
    def test_AC5_a_task_that_edited_a_method_is_not_asked_about_the_other_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Env(tmp)
            write_cart(tmp, PY)
            env.add_change("add-cart", DELTA_1, "- [ ] T-1 Add (serves D-1, FR-1, FR-2, AC-1, AC-2)\n")
            self.assertEqual(env.approve()[0], 0)
            rc, out = env.run("--task-start", "T-1")
            self.assertEqual(rc, 0, out)
            built = PY.replace("return x\n", "return [x]\n")
            write_cart(tmp, built)
            rc, out = env.run("--task-done", "T-1")
            self.assertEqual(rc, 0, out)
            rc, out = env.run("--archive", "--ir-open", "0")
            self.assertEqual(rc, 0, out)
            write_cart(tmp, built.replace("return 1\n", "return 1 + 1\n"))                 # Cart.total only
            rc, out = env.run("--audit", "--no-run")
            self.assertEqual(rc, 0, out)
            self.assertNotIn("DRIFT-CODE", out)
            write_cart(tmp, built.replace("return [x]\n", "return [x, x]\n"))              # Cart.add
            rc, out = env.run("--audit", "--no-run")
            self.assertEqual(rc, 1, out)
            self.assertIn("shop/cart.py::Cart.add", out)

    def test_AC12_a_class_link_of_020_holds_until_the_class_or_a_method_is_edited(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Env(tmp)
            write_cart(tmp, PY)
            env.add_change("add-cart", DELTA_1, TASKS_OPEN)
            self.assertEqual(env.approve()[0], 0)
            env.tasks_file("add-cart").write_text(
                "- [x] T-1 Skeleton (serves D-1)\n"
                "- [x] T-2 Total (serves FR-1, FR-2, AC-1, AC-2, needs T-1) files: shop/cart.py symbols: shop/cart.py::Cart\n")
            resolve = symbols.resolve

            def resolve_020(project, path, text):
                r = resolve(project, path, text)
                return {**r, "symbols": as_020(r["symbols"], text)}
            empty_cache(env.root)                                                          # --approve filled it: resolve would not be called
            with mock.patch.object(symbols, "resolve", side_effect=resolve_020) as patched:
                rc, out = env.run("--archive", "--ir-open", "0")
            self.assertEqual(rc, 0, out)
            self.assertTrue(patched.called)
            empty_cache(env.root)                                                          # it holds the entries of the patched resolve
            whole = symbols.text_hash(PY.rstrip("\n"))                                     # the class is the whole file
            self.assertEqual(store.read_baseline(env.root, "checkout")["nodes"]["shop/cart.py::Cart"][2], whole)

            rc, out = env.run("--audit", "--no-run")
            self.assertEqual(rc, 0, out)
            self.assertNotEqual(current.current_symbols(env.root)["shop/cart.py::Cart"]["hash"], whole,
                                "the class still stands for its whole text, so this baseline is not an old one")
            write_cart(tmp, PY.replace("return 1\n", "return 1 + 1\n"))                    # Cart.total
            rc, out = env.run("--audit", "--no-run")
            self.assertEqual(rc, 1, out)
            self.assertIn("DRIFT-CODE", out)
            self.assertRegex(out, r"shop/cart\.py::Cart(?![.\w])")

    def test_AC13_entries_that_020_cached_are_read_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "shop").mkdir()
            write_cart(root, PY)
            cart = root / "shop" / "cart.py"
            os.utime(cart, ns=(time.time_ns() - 60_000_000_000,) * 2)                      # an old file: its cached hash is trusted
            current.sync(root, LAYOUT)
            new = symbols.resolve(root, "shop/cart.py", PY)
            old = as_020(new["symbols"], PY)
            with store.cache(root) as conn:
                conn.execute("DELETE FROM symcache")
                conn.execute("INSERT INTO symcache (path, filehash, resolver, symbols) VALUES (?, ?, ?, ?)",
                             ("shop/cart.py", common.file_hash(cart), new["resolver"], json.dumps(old)))
                conn.commit()
            current.sync(root, LAYOUT)
            got = {i: s["hash"] for i, s in current.current_symbols(root).items()}
            self.assertEqual(got, {s["id"]: s["hash"] for s in new["symbols"]})
            self.assertNotEqual(got["shop/cart.py::Cart"], symbols.text_hash(PY.rstrip("\n")))     # what 0.2.0 had cached


class NoCtags(unittest.TestCase):
    """Whole commands on a machine without universal-ctags."""

    def setUp(self):
        patch = mock.patch.object(symbols, "ctags_available", return_value=None)
        patch.start()
        self.addCleanup(patch.stop)

    def audit(self, env, want):
        rc, out = env.run("--audit", "--no-run")
        self.assertEqual(rc, want, out)
        return out


class OldLinkTests(NoCtags):
    """Links that 0.2.0 recorded to a block of a file in another language."""

    def test_AC12_links_to_blocks_of_020_hold_while_nothing_is_edited(self):
        for old in OLD:
            with self.subTest(old.path), old_project(old) as env:
                self.audit(env, 0)

    def test_AC12_an_archive_or_a_reconfirm_keeps_an_old_link_and_a_later_edit_is_reported(self):
        steps = {"archive": lambda env: archive_another(env, "checkout"),
                 "reconfirm": lambda env: self.assertEqual(env.run("--reconfirm", "checkout", "--note", "looked at it")[0], 0)}
        for step, run in steps.items():
            for old in OLD:
                with self.subTest(step=step, path=old.path), old_project(old) as env:
                    before = recorded(env, old.path)
                    run(env)
                    self.assertEqual(recorded(env, old.path), before)
                    self.audit(env, 0)
                    write(env.root, old.path, edit(old.text, list(old.methods.values())[-1]))
                    out = self.audit(env, 1)
                    self.assertIn("DRIFT-CODE", out)
                    self.assertIn(f"{old.path}::{old.links[0]}", out)

    def test_AC12_after_an_edit_and_a_reconfirm_every_method_of_the_old_block_is_linked(self):
        for old in OLD:
            with self.subTest(old.path), old_project(old) as env:
                text = edit(old.text, old.own)
                write(env.root, old.path, text)
                self.audit(env, 1)
                rc, out = env.run("--reconfirm", "checkout", "--note", "a new limit")
                self.assertEqual(rc, 0, out)
                self.audit(env, 0)
                for method, piece in old.methods.items():
                    write(env.root, old.path, edit(text, piece))
                    out = self.audit(env, 1)
                    for needle in ("DRIFT-CODE", f"{old.path}::{method}", "FR-1", "AC-2"):
                        self.assertIn(needle, out)

    def test_AC12_an_unedited_old_link_is_not_changed_in_a_trace_and_its_result_is_fresh(self):
        for old in OLD:
            with self.subTest(old.path), old_project(old) as env:
                rc, out = env.run("--trace", old.path)
                self.assertEqual(rc, 0, out)
                self.assertIn(f"{old.path}::{old.links[0]}", out)
                self.assertNotIn("CHANGED", out)
                self.assertNotIn("MISSING", out)
                self.assertIn("run: PASS (fresh)", env.run("--trace", "AC-1")[1])
                write(env.root, old.path, edit(old.text, list(old.methods.values())[-1]))
                self.assertIn("run: PASS (stale", env.run("--trace", "AC-1")[1])

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_AC12_an_unedited_old_link_does_not_stop_a_quick_edit_of_another_file(self):
        for old in OLD:
            with self.subTest(old.path), old_project(old, RealEnv) as env:
                env.git_init()
                before = recorded(env, old.path)
                env.write("shop/other.py", "x = 1\n")
                rc, out = env.run("--quick", "--note", "a small edit")
                self.assertEqual(rc, 0, out)
                self.assertIn("QUICK OK", out)
                self.assertEqual(recorded(env, old.path), before)
                self.audit(env, 0)

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_AC12_a_quick_refactor_inside_an_old_block_keeps_its_other_methods_linked(self):
        for old in OLD:
            old = old._replace(links=old.links[:1])
            with self.subTest(old.path), old_project(old, RealEnv) as env:
                env.git_init()
                first, *others = old.methods.values()
                text = edit(old.text, first)
                write(env.root, old.path, text)
                rc, out = env.run("--quick", "--note", "a small refactor")
                self.assertNotIn("had already changed before this edit", out)
                self.assertEqual(rc, 0, out)
                self.assertIn("QUICK OK (refactor)", out)
                self.audit(env, 0)
                for piece in others:
                    write(env.root, old.path, edit(text, piece))
                    out = self.audit(env, 1)
                    self.assertIn("DRIFT-CODE", out)
                    self.assertIn("FR-1", out)

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_AC12_a_quick_edit_leaves_another_capability_with_an_old_link_as_it_is(self):
        for old in OLD:
            with self.subTest(old.path), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                env = RealEnv(tmp)
                env.archived_change()                                                      # checkout, linked to shop/cart.py::total
                env.write(old.path, old.text)
                with version_020(env.root):
                    archive_another(env, "billing", old.path, old.links[0])
                block = [s for s in regions_020(old.path, old.text) if s["name"] == old.links[0]][0]
                self.assertEqual(recorded(env, old.path, "billing"), {block["id"]: block["hash"]})
                env.git_init()

                def files(cap):
                    return {p: data for p, data in env.files().items() if cap in p}
                billing, checkout = files("billing"), files("checkout")
                self.assertIn(".tracespec/specs/billing/history.jsonl", billing)
                env.replace("shop/cart.py", "The sum", "Sum")
                rc, out = env.run("--quick", "--note", "the wording")
                self.assertEqual(rc, 0, out)
                self.assertIn("QUICK OK (refactor)", out)
                self.assertNotEqual(files("checkout"), checkout)                           # this one was refreshed
                self.assertEqual(files("billing"), billing)
                self.audit(env, 0)

    def test_AC12_a_recorded_result_goes_stale_when_a_method_of_an_old_block_is_edited(self):
        for old in OLD:
            old = old._replace(links=old.links[:1])
            with self.subTest(old.path), old_project(old) as env:
                rc, out = env.run("--audit")                                               # a run that the present version records
                self.assertEqual(rc, 0, out)
                self.assertIn("run: PASS (fresh)", env.run("--trace", "AC-1")[1])
                for method, piece in old.methods.items():
                    write(env.root, old.path, edit(old.text, piece))
                    self.assertIn("run: PASS (stale", env.run("--trace", "AC-1")[1], method)

    def test_AC12_an_unedited_old_link_is_not_touched_by_the_archive_of_another_capability(self):
        for old in OLD:
            with self.subTest(old.path), old_project(old) as env:
                before = store.read_baseline(env.root, "checkout")["hash"]
                self.assertNotIn("checkout: reconfirmed", archive_another(env, "billing"))
                self.assertEqual(store.read_baseline(env.root, "checkout")["hash"], before)
                self.audit(env, 0)

    def test_AC12_a_modified_criterion_still_has_its_old_tests_when_020_recorded_their_class(self):
        alone = PY_TESTS[PY_TESTS.index("def test_AC2_b"):]
        for path, link, files, cases in (
                ("tests/test_cart.py", "Test_AC1_total", {"tests/test_cart.py": PY_TESTS}, PY_CASES),
                ("tests/cart.test.ts", "@describe('AC1 total', () => {", {"tests/test_cart.py": alone, "tests/cart.test.ts": TS_TESTS}, TS_CASES)):
            with self.subTest(path), tempfile.TemporaryDirectory() as tmp:
                env = Env(tmp, cases)
                for rel, text in files.items():
                    write(tmp, rel, text)
                archived_by_020(env, OLD[0])
                self.assertEqual([i for i in recorded(env, path) if "AC1" in i], [f"{path}::{link}"])
                env.add_change("add-discount", DELTA_2, TASKS_2)
                for args in (("--baseline",), ("--approve", "change", "--by", "Dev", "--words", "yes, approved"),
                             ("--task-start", "T-1"), ("--task-done", "T-1")):
                    rc, out = env.run(*args)
                    self.assertEqual(rc, 0, out)
                self.assertIn("change the tests of AC-1 to the new behaviour", env.run("--next")[1])

    def test_AC12_a_task_that_020_finished_keeps_every_method_of_the_block_it_names(self):
        for old in OLD:
            with self.subTest(old.path), tempfile.TemporaryDirectory() as tmp:
                env = Env(tmp)
                archived_after_the_update(env, old, old.links[:1], started_by_020=True)
                self.audit(env, 0)
                for method, piece in old.methods.items():
                    write(tmp, old.path, edit(old.text, piece))
                    out = self.audit(env, 1)
                    for needle in ("DRIFT-CODE", f"{old.path}::{method}", "FR-1"):
                        self.assertIn(needle, out)

    def test_AC12_a_task_of_the_present_version_that_names_a_class_links_only_its_own_text(self):
        old = OLD[0]
        with tempfile.TemporaryDirectory() as tmp:
            env = Env(tmp)
            archived_after_the_update(env, old, old.links, started_by_020=False)
            self.assertEqual(list(recorded(env, old.path)), [f"{old.path}::{old.links[0]}"])
            for piece in old.methods.values():
                write(tmp, old.path, edit(old.text, piece))
                self.audit(env, 0)
            write(tmp, old.path, edit(old.text, old.own))
            self.assertIn("DRIFT-CODE", self.audit(env, 1))

    def test_AC12_the_archive_prints_an_entry_of_a_task_that_has_nothing_in_its_place(self):
        old = OLD[0]
        for started_by_020 in (True, False):
            with self.subTest(started_by_020=started_by_020), tempfile.TemporaryDirectory() as tmp:
                env = Env(tmp)
                out = archived_after_the_update(env, old, [*old.links, "@export class Basket {"], started_by_020)
                (self.assertIn if started_by_020 else self.assertNotIn)(f"{old.path}::@export class Basket {{", out)
                self.assertNotIn(f"{old.path}::@export class Basket {{", recorded(env, old.path))
                self.assertIn(f"{old.path}::{old.links[0]}", recorded(env, old.path))

    def test_AC12_context_prints_the_rule_for_every_line_of_an_old_block(self):
        for old in OLD:
            old = old._replace(links=old.links[:1])
            block = [s for s in regions_020(old.path, old.text) if s["name"] == old.links[0]][0]
            lines = [block["start"], *(old.text[:old.text.index(piece[0])].count("\n") + 1 for piece in old.methods.values()), block["end"]]
            with self.subTest(old.path), old_project(old) as env:
                for n in lines:
                    rc, out = env.run("--context", f"{old.path}:{n}")
                    self.assertEqual(rc, 0, f"line {n}: {out}")
                    self.assertIn("FR-1 [checkout] Total is the sum of items", out)
                self.assertNotIn("FR-1", env.run("--context", f"{old.path}:1")[1])         # above the block

    def test_AC12_the_hook_shows_the_rule_when_a_method_of_an_old_block_is_edited(self):
        folders = os.environ["PATH"].split(os.pathsep)                                     # the hook is a program of its own: no ctags there either
        path = os.pathsep.join(d for d in folders if d and not any(shutil.which(c, path=d) for c in ("ctags", "universal-ctags", "uctags")))
        for old in OLD:
            old = old._replace(links=old.links[:1])
            with self.subTest(old.path), old_project(old) as env:
                def hook(old_string, new_string):
                    call = {"session_id": "s1", "cwd": str(env.root), "tool_name": "Edit",
                            "tool_input": {"file_path": old.path, "old_string": old_string, "new_string": new_string}}
                    return subprocess.run([sys.executable, str(HERE / "context.py")], input=json.dumps(call).encode(),
                                          capture_output=True, timeout=60, env={**os.environ, "PATH": path}).stdout
                self.assertEqual(hook(old.text.splitlines()[0], "x"), b"")                 # above the block
                answer = hook(*list(old.methods.values())[-1])
                self.assertNotEqual(answer, b"", "the hook is silent")
                self.assertIn("FR-1", json.loads(answer)["hookSpecificOutput"]["additionalContext"])

    def test_AC13_a_task_that_020_started_records_only_what_was_edited(self):
        stock = "export class Stock {\n  take(a: number) {\n    return a - 1;\n  }\n}\n"
        files = {"shop/stock.ts": stock, **{old.path: old.text for old in OLD}}
        with tempfile.TemporaryDirectory() as tmp:
            env = Env(tmp)
            for rel, text in files.items():
                write(tmp, rel, text)
            env.add_change("add-cart", DELTA_1, "- [ ] T-1 Stock (serves D-1, FR-1, FR-2, AC-1, AC-2)\n")
            self.assertEqual(env.approve()[0], 0)
            self.assertEqual(env.run("--task-start", "T-1")[0], 0)
            with store.cache(env.root) as conn:                                            # the snapshot as 0.2.0 wrote it
                for rel, text in files.items():
                    conn.execute("DELETE FROM snapshot WHERE task = ? AND node LIKE ?", ("add-cart/T-1", rel + "::%"))
                    conn.executemany("INSERT INTO snapshot (task, node, hash) VALUES (?, ?, ?)",
                                     [("add-cart/T-1", s["id"], s["hash"]) for s in regions_020(rel, text)])
                conn.commit()
            write(tmp, "shop/stock.ts", edit(stock, ("a - 1", "a - 2")))
            rc, out = env.run("--task-done", "T-1")
            self.assertEqual(rc, 0, out)
            line = [x for x in env.tasks_file("add-cart").read_text().splitlines() if "T-1" in x][0]
            self.assertIn("shop/stock.ts::Stock.take", line)
            for rel in ("shop/cart.ts", "shop/Cart.cs", "shop/cart.py"):                   # nobody edited these
                self.assertNotIn(rel, line)


class NumberedGroupTests(NoCtags):
    """A test class or a describe block whose name holds the number of a criterion, around a test whose name holds none."""

    def edited_test(self, files, cases, path, test, piece):
        with tempfile.TemporaryDirectory() as tmp:
            env = Env(tmp, cases)
            for rel, text in files.items():
                write(tmp, rel, text)
            rc, out = env.finish_change_1()
            self.assertEqual(rc, 0, out)
            self.audit(env, 0)
            write(tmp, path, edit(files[path], piece))
            out = self.audit(env, 1)
            for needle in ("DRIFT-TEST", f"{path}::{test}", "AC-1"):
                self.assertIn(needle, out)

    def test_AC1_an_edit_of_a_method_in_a_numbered_test_class_is_drift_of_that_criterion(self):
        self.edited_test({"tests/test_cart.py": PY_TESTS}, PY_CASES, "tests/test_cart.py", "Test_AC1_total.test_sum", ("1 + 2", "2 + 1"))

    def test_AC9_an_edit_of_a_test_in_a_numbered_describe_block_is_drift_of_that_criterion(self):
        self.edited_test({"tests/test_cart.py": "def test_AC2_b():\n    pass\n", "tests/cart.test.ts": TS_TESTS}, TS_CASES,
                         "tests/cart.test.ts", "@it('keeps 100', () => {", ("toBe(100)", "toBe(101)"))


if __name__ == "__main__":
    unittest.main()
