# Proposal: A class stands for its own text, and other languages get one entry per method

Version: 0.1
Status: Approved
Change: class-links
Tier: small (one document: request, questions, delta, design and tasks)

## Request

> yes, rewrite the roadmap and fix them all

It answers a review of the roadmap that proposed to fix how C# and Java files are split when universal-ctags is not installed ("the whole class
counts as one block, so any edit flags every rule linked to that file"), with TraceSpec itself.

## Goal

| ID | Goal | Source |
|---|---|---|
| G-1 | Developers are asked to look at a rule again only when the code that serves it was edited, in classes and in languages other than Python too | Q-1 |

## Questions

| ID | Question | Answer (word for word) |
|---|---|---|
| Q-1 | Do you agree with this split, and should I rewrite the roadmap that way and start with the C# and Java fix? | yes, rewrite the roadmap and fix them all |
| Q-2 | Does the same happen in Python classes? | answered by the repo: `current.touched_since` returns `Cart` and `Cart.add` for an edit of `Cart.add` only, and a later edit of `Cart.total` changes the hash of `Cart` |
| Q-3 | What do the documents promise? | answered by the repo: tools/symbols.py, "an edit elsewhere in a shared file does not flag unrelated rules" |

## Assumptions

| ID | Item | Status | Source |
|---|---|---|---|
| ASM-1 | What must never happen: an edit of a line of code that changes no entry at all, so that nobody is asked to look again | confirmed | Q-3 |
| ASM-2 | A project that was archived with 0.2.0 may not report drift only because of the update. (v0.1 accepted one exception, for a declaration whose opening brace is on a line of its own; D-7 makes it unnecessary) | confirmed | Q-1 |

## Capability: code-links

Purpose: Which part of a source file a rule is linked to, so that only an edit of that part asks to look at the rule again.

### ADDED

#### Rules

| ID | Rule | Source |
|---|---|---|
| FR-1 | The entry of a class, or of another type, stands for the text of the class without the text of its members (methods and nested types), in every language | Q-2 |
| FR-2 | Without universal-ctags, a file in another language than Python gets one entry for each member of a type, and one for each test inside a `describe` block; every line that is not blank belongs to at least one entry | Q-1, ASM-1 |
| FR-3 | A link that 0.2.0 recorded to a class stays valid until the text of the class or of one of its members is edited | ASM-2 |

#### Criteria

| ID | Covers | Given / When / Then | Source |
|---|---|---|---|
| AC-1 | FR-1 | Given sample P (Python), when `return 1` in `total` becomes `return 2`, then the hash of `Cart.total` changes and the hashes of `Cart`, `Cart.add` and `Cart.Line.price` stay the same | Q-2 |
| AC-2 | FR-1 | Given sample P, when `LIMIT = 100` becomes `LIMIT = 101`, then the hash of `Cart` changes and no other hash does | Q-2 |
| AC-3 | FR-1 | Given sample P, when `return 5` in `Line.price` becomes `return 6`, then the hash of `Cart.Line.price` changes and no other hash does | Q-2 |
| AC-4 | FR-1 | Given the universal-ctags output for a class `Cart` in lines 1 to 9 with a method `add` in lines 3 to 5, when line 4 changes, then the hash of `Cart.add` changes and that of `Cart` does not; when line 2 changes, then the hash of `Cart` changes and that of `Cart.add` does not | Q-1 |
| AC-5 | FR-1 | Given an archived change whose only task edited `Cart.add` of `shop/cart.py` between `--task-start` and `--task-done`, when `Cart.total` is edited later, then `--audit --no-run` exits 0 and prints no DRIFT-CODE; when `Cart.add` is edited, then it exits 1 and names `shop/cart.py::Cart.add` | Q-2 |
| AC-6 | FR-2 | Given sample C (C#) and no universal-ctags, when the file is read, then its entries have the names `@using System;`, `@namespace Shop`, `Cart`, `Cart.Total`, `Cart.Total#2`, `Cart.Name` and `Cart.Count`, in this order | Q-1 |
| AC-7 | FR-2 | Given sample C and no universal-ctags, when `return 1;` in `Count` becomes `return 2;`, then the hash of `Cart.Count` changes and no other hash does | Q-1 |
| AC-8 | FR-2 | Given sample J (Java) and no universal-ctags, when the file is read, then `CartTest.AC1_keeps_100` starts at the line `@Test` above it (line 4) and ends at line 7, and an edit of line 6 changes only its hash | Q-1 |
| AC-9 | FR-2 | Given sample T (TypeScript) and no universal-ctags, when the file is read, then the names are `@export function total(sum: number): number {`, `@export class Cart {`, `Cart.add`, `Cart.remove`, `@describe('cart', () => {`, `@it('AC1 keeps 100', () => {` and `@it('AC2 takes 10% off', () => {`, in this order | Q-1 |
| AC-10 | FR-2 | Given samples C, J and T and no universal-ctags, when any one line that is not blank gets ` x` added at its end, then the hash or the name of at least one entry changes, for every such line | ASM-1 |
| AC-11 | FR-2 | Given a file `a.java` with the one line `class A { int b() { return 1; } }` and no universal-ctags, when it is read, then it has one entry, `@class A { int b() { return 1; } }` | Q-1 |
| AC-12 | FR-3 | Given an archived change whose baseline holds, for `shop/cart.py::Cart`, the hash of the whole text of the class as 0.2.0 recorded it (`symbols.text_hash` of its lines), when nothing is edited, then `--audit --no-run` exits 0; when `Cart.total` is edited, then it exits 1 with DRIFT-CODE for `shop/cart.py::Cart` | ASM-2 |
| AC-13 | FR-3 | Given a project whose local cache was filled by 0.2.0 (a row in `symcache` with the plain file hash as `filehash`), when `current.sync` runs and no file was edited, then `current.current_symbols` returns the entries of the new version | ASM-2 |

## Existing code facts

- `tools/symbols.py`: `resolve(project: Path, path: str, text: str) -> {"resolver": "ast" | "ctags" | "regions", "symbols": [...]}`. Each symbol is a dict
  with `id` (`path::name`), `name`, `kind`, `start`, `end` (line numbers from 1, both included) and `hash`. `text_hash(text) -> str`.
- `resolve` uses universal-ctags when `symbols.ctags_available()` returns a path. A machine that runs the tests may have it: patch `ctags_available` to return
  `None` for the criteria that say "no universal-ctags".
- `symbols.parse_ctags_json(output: str, path: str, text: str) -> list[dict] | None` reads the JSON lines of universal-ctags. A tag looks like
  `{"_type": "tag", "name": "add", "kind": "method", "line": 3, "end": 5, "scope": "class:Cart"}`; its name becomes `Cart.add`. A class has `"kind": "class"`
  and no scope.
- A block at the top level of a file in another language is named `@` and its first line, blanks reduced to one, at most 60 characters after the `@`. A second
  entry with the same name gets `#2`. A Python file also has the entry `<module>` for its top-level statements.
- `current.sync(project: Path, layout: dict)` fills the cache and `current.current_symbols(project) -> {id: dict}` reads it. The cache is
  `store.cache(project)`, a context manager that gives an sqlite3 connection. Table `symcache(path, filehash, resolver, symbols)`: `symbols` is the JSON
  list of the symbols of one file. Table `filecache(path, mtime_ns, size, hash, seen_ns)`. `common.file_hash(path)` gives the hash of a file.
- `store.read_baseline(project, capability)` returns `{"nodes": {id: (kind, text, hash)}, "edges": set, "hash": ..., "meta": ...}`; `store.write_baseline(project,
  capability, nodes, edges, meta)` writes it and returns its hash. The ledger (`.tracespec/specs/<capability>/`) also holds that hash, so a test that
  changes the baseline by hand gets DRIFT-SPEC as well. To build an old baseline without that, patch `symbols.resolve` while the change is archived.
- `current.sync` calls `symbols.resolve` for a file only when `symcache` has no row for the file's present hash. `--approve`, `--audit` and other commands fill
  the cache too, so a patch of `resolve` has an effect only on files that are not cached yet: empty `symcache` first.
- What 0.2.0 gave for a file in another language without universal-ctags: a block starts at each line in column 0 that does not begin with one of `}`, `)`,
  `]`, `end`, `else`, `elif`, `except`, `finally`, `case `, `//`, `#`, `/*`, `*`, `<!--`, `-->`, `@`, and it runs to the last line before the next block that is not blank.
  Its kind is `region`, its name is `@` and its first line, its hash is the `text_hash` of its lines. For sample C the names were `@using System;`,
  `@namespace Shop` (that one line) and `@{` (all the rest).
- The table `snapshot(task, node, hash)` of the cache holds what `--task-start` noted: a row for each code entry (`node` is its id), and one row with an empty
  `node` and `hash` that marks the start. `task` is `<change>/<T-n>`.
- `--reconfirm <capability>` records the present code for a capability when every criterion passes, and prints what it did.
- Test helpers: `test_flow.Env(tmp)` (`root`, `run(*args) -> (exit code, output)`, `add_change(name, delta, tasks)`, `approve() -> (exit code, output)`,
  `tasks_file(name)`), `test_kit.RealEnv(tmp)` (real code and tests, `write`, `replace`, `built_change(code=...)`, `archived_change()`), and `archived(tmp)` in
  `tools/test_trace.py`. Tests are `unittest` classes with temporary folders. They write files as bytes when exact text matters.

Sample P, `shop/cart.py`:

```python
class Cart:
    LIMIT = 100

    def add(self, x):
        return x

    class Line:
        def price(self):
            return 5

    def total(self):
        return 1
```

Sample C, `Shop/Cart.cs`:

```csharp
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
```

Sample J, `CartTest.java`:

```java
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
```

Sample T, `cart.test.ts`:

```ts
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
```

## Design decisions

| ID | Decision | Why | Source |
|---|---|---|---|
| D-1 | `hash` of an entry that has members inside is the hash of its lines that no member covers, without blank lines. The entry also gets the key `whole`: the hash of all its lines, as 0.2.0 computed `hash`. `start` and `end` stay those of the whole class. The same helper does it for all three resolvers | One rule for every language; line lookups keep working | Q-2 |
| D-2 | `current.hash_now(node, syms, files, was=None)` returns `was` when it equals the entry's `whole`, else `hash`. Every place that compares a recorded hash with the current one passes the recorded one: `ledger.py` (audit, reconfirm), `graph.py` (state), `quick.py`, `check.py` (archive), `current.py` (stale runs), `steps.py` (`test_work`, which asks whether the tests of a modified criterion are still the old ones) | A baseline of 0.2.0 needs no conversion, and an edit it would have seen is still seen | ASM-2 |
| D-3 | `symbols.VERSION` (a number) is part of the `filehash` that `current.sync` stores in `symcache` | A cached entry of an older version is read again, without a new column | ASM-2 |
| D-4 | The fallback goes on splitting by indentation. A top-level block that declares a type or a namespace (`class`, `interface`, `struct`, `enum`, `record`, `object`, `trait`, `impl`, `extension`, `protocol`, `module`, `namespace`), or that calls `describe`, `context` or `suite`, is split again at the smallest indentation below its first line. Namespaces are not part of a name | Small, no parser for each language, and it is as good as the project's formatting, which tools keep in order in these languages | Q-1 |
| D-5 | A member is a block with a body on more than one line, or a line where a name is followed by `(` before any `=`. Everything else (fields, one-line properties, braces) belongs to the type. Comments, attributes and annotations directly above a member, without a blank line, belong to the member. Attributes and annotations, with their arguments, are left out when the name of a member is read. A member is named `Type.name`, a nested type `Type.Inner.name`; when no name can be read, `@` and its first line. A test inside `describe` is always named `@` and its first line | The name of a method survives a new parameter; the number of a criterion in a test name is found | Q-1 |
| D-6 | A line with nothing but `{` belongs to the block above it | Otherwise the usual C# and C++ style gives two entries for one declaration | Q-1, ASM-2 |
| D-7 | For a file that is split by indentation, the entries that 0.2.0 gave for the same text stay known next to those of today (their id, lines and hash). They are only for old links: no list, query or new link shows them. A link of a baseline is unchanged when its recorded hash fits the entry of today, its `whole`, or the entry of 0.2.0 with that id, also when that id does not exist any more (`@{`). `--archive` and `--reconfirm` keep such a link exactly as it is recorded. When it does not fit any more, `--audit` reports it, and `--archive` or `--reconfirm` replaces it by links to every entry of today that lies in the lines of the old one, with the same rules and criteria. An old link is dropped only when nothing is left in its place, and that is printed | An old link may never lose the code it stood for without a word | ASM-1, ASM-2 |
| D-8 | When the name of a test class or of a `describe` block holds the number of a criterion, everything inside it is a test of that criterion too, except an entry whose own name holds a number. In every language | Its own text no longer holds its tests | Q-2, ASM-1 |
| D-9 | Splitting by indentation: a label such as `public:` or `private:` in column 0 does not start a block at the top level either; a byte order mark at the start of the file is ignored; a name in backticks (Kotlin) is taken with its blanks and without the backticks, as test runners report it | These are common styles in C++, C# and Kotlin | Q-1 |
| D-10 | A task that was started with 0.2.0 and is finished after the update records only what was edited: an entry that the snapshot does not know is not new when it lies in an entry of 0.2.0 that the snapshot knows with the same hash | Otherwise the rule is linked to every class of the project | ASM-2 |
| D-11 | A task that 0.2.0 finished, in a change that is archived after the update, keeps its code too. A change that 0.2.0 started is one whose `baseline.json` exists and has no `mentions`. In such a change, an entry that a task line names in a file split by indentation stands for all its lines: the task is linked to every entry of today that lies in them, also when the entry itself does not exist any more (`@{`). In Python and with universal-ctags the task line names the methods already, so nothing changes there. In such a change, an entry that is gone with nothing in its place is printed by `--archive`, as in D-7. In a change of the present version it is not: a later task may rename what an earlier one wrote | The task line is the only record of what the task built | ASM-1, ASM-2 |
| D-12 | The hook and `--context <file:line>` find the rules of a link of 0.2.0 for every line of its block, also when its entry does not exist any more | Otherwise the hook is silent where it spoke before the update | ASM-2 |

## Interfaces the tests call

| Name and location | Signature | Behaviour on error |
|---|---|---|
| `symbols.resolve` | `(project: Path, path: str, text: str) -> dict` | never raises for text it cannot split: fewer, larger entries |
| `symbols.parse_ctags_json` | `(output: str, path: str, text: str) -> list[dict] \| None` | `None` when a tag has no end line |
| `current.hash_now` | `(node: str, syms: dict, files: dict, was: str \| None = None) -> str \| None` | `None` when the entry is gone |
| `check.py --audit --no-run`, `--task-start T-n`, `--task-done T-n`, `--archive` | as today, through `Env.run(...)` | as today |

## Affected areas

| Path | New or changed | What |
|---|---|---|
| tools/symbols.py | changed | the three resolvers, `VERSION` |
| tools/current.py | changed | `hash_now`, the cache key, stale runs |
| tools/ledger.py | changed | pass the recorded hash |
| tools/graph.py | changed | pass the recorded hash |
| tools/quick.py | changed | pass the recorded hash |
| tools/steps.py | changed | pass the recorded hash |
| tools/links.py | changed | keep or replace an old link (D-7), the tests inside a class or `describe` block (D-8), the tasks that 0.2.0 finished (D-11) |
| tools/context.py | changed | the hook knows the blocks of 0.2.0 (D-12) |
| tools/check.py | changed | pass the recorded hash |
| tools/test_symbols.py | new | the tests of this change |
| tools/test_trace.py | changed | only where an old test says that a class holds its methods |
| docs/customization.md | changed | "Symbols" |
| docs/concepts.md | changed | what a code link points at, if it says otherwise |
| reference.md | changed | what a code link points at, if it says otherwise |
| CHANGELOG.md | changed | a line under Unreleased |

## Tasks

- [x] T-1 A class stands for its own text, old links stay valid (serves D-1, D-2, D-3, FR-1, FR-3, AC-1, AC-2, AC-3, AC-4, AC-5, AC-12, AC-13) files: tools/check.py, tools/current.py, tools/graph.py, tools/ledger.py, tools/quick.py, tools/symbols.py symbols: tools/check.py::cmd_archive ;; tools/current.py::by_hash ;; tools/current.py::current_symbols ;; tools/current.py::hash_now ;; tools/current.py::run_state ;; tools/current.py::sync ;; tools/current.py::touched_since ;; tools/graph.py::Now ;; tools/graph.py::Now.__init__ ;; tools/graph.py::Now.state ;; tools/ledger.py::audit ;; tools/ledger.py::reconfirm ;; tools/quick.py::check ;; tools/quick.py::symbols_of ;; tools/symbols.py::<module> ;; tools/symbols.py::_own_text ;; tools/symbols.py::parse_ctags_json ;; tools/symbols.py::python_symbols
- [x] T-2 One entry per member without universal-ctags (serves D-2, D-4, D-5, D-6, FR-2, AC-6, AC-7, AC-8, AC-9, AC-10, AC-11, needs T-1) files: tools/steps.py, tools/symbols.py symbols: tools/steps.py::test_work ;; tools/symbols.py::<module> ;; tools/symbols.py::_bare ;; tools/symbols.py::_blocks ;; tools/symbols.py::_declared ;; tools/symbols.py::_indent ;; tools/symbols.py::_label ;; tools/symbols.py::_member_name ;; tools/symbols.py::_members ;; tools/symbols.py::_own_text ;; tools/symbols.py::region_symbols
- [x] T-3 Old links never lose their code, and the styles the review found (serves D-2, D-7, D-8, D-9, D-10, D-11, D-12, FR-1, FR-2, FR-3, AC-1, AC-6, AC-8, AC-9, AC-10, AC-12, AC-13, needs T-2) files: tools/check.py, tools/context.py, tools/current.py, tools/graph.py, tools/ledger.py, tools/links.py, tools/quick.py, tools/steps.py, tools/symbols.py symbols: tools/check.py::cmd_archive ;; tools/context.py::for_call ;; tools/current.py::Symbols ;; tools/current.py::Symbols.__init__ ;; tools/current.py::Symbols.add ;; tools/current.py::by_hash ;; tools/current.py::current_symbols ;; tools/current.py::hash_now ;; tools/current.py::record_run ;; tools/current.py::sync ;; tools/current.py::touched_since ;; tools/current.py::unchanged ;; tools/graph.py::Now ;; tools/graph.py::Now.state ;; tools/graph.py::resolve ;; tools/ledger.py::audit ;; tools/ledger.py::basis_nodes ;; tools/ledger.py::reconfirm ;; tools/links.py::<module> ;; tools/links.py::assemble_baseline ;; tools/links.py::carry ;; tools/links.py::change_graph ;; tools/links.py::link ;; tools/links.py::started_with_old ;; tools/links.py::test_links ;; tools/quick.py::check ;; tools/quick.py::symbols_of ;; tools/steps.py::test_work ;; tools/symbols.py::<module> ;; tools/symbols.py::_bare ;; tools/symbols.py::_members ;; tools/symbols.py::_name ;; tools/symbols.py::_past ;; tools/symbols.py::_top_level ;; tools/symbols.py::old_entries ;; tools/symbols.py::region_symbols ;; tools/symbols.py::resolve
