#!/usr/bin/env python3
"""Build or check the example projects in examples/.

    python scripts/make_example.py            rebuild all of them with the real tools (needs git and pytest: pip install pytest)
    python scripts/make_example.py library    rebuild only this one
    python scripts/make_example.py --check    audit the committed examples; hash checks only, so pytest is not needed

shop      two changes with the four documents: add-cart creates the `checkout` capability, and add-discount modifies one rule, withdraws
          another and adds a third
library   one change with a single document, then a bug fix and a refactor in the quick lane

Every step is a real `check.py` call; nothing in `.tracespec/` is written by hand except the documents an agent would write (proposal,
delta spec, design, tasks, overview). The code and the tests stand in this script too: no agent runs. Dates in the archive come from the
day you run it.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
EXAMPLES = ROOT / "examples"
TRANSIENT_DIRS = {".git", ".pytest_cache", "__pycache__"}
TRANSIENT_FILES = {".tracespec-junit.xml", ".tracespec-check.json"}


def w(path: Path, text: str) -> None:
    """Write text with LF line endings on every platform, so the example is byte-identical across systems."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def check(proj: Path, *args: str, expect: int = 0) -> str:
    p = subprocess.run([sys.executable, str(TOOLS / "check.py"), str(proj), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode != expect:
        print(p.stdout + p.stderr)
        raise SystemExit(f"check.py {' '.join(args)} exited {p.returncode}, expected {expect}")
    return p.stdout


def git(proj: Path, *args: str) -> str:
    """git with a made-up author, so that nothing of the person who runs this gets into the example."""
    return subprocess.run(["git", "-C", str(proj), "-c", "user.name=Example Developer", "-c", "user.email=dev@example.com",
                           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                          capture_output=True, text=True, encoding="utf-8", check=True).stdout


def commit(proj: Path, message: str) -> None:
    git(proj, "add", "-A")
    git(proj, "commit", "-q", "-m", message)


def register(proj: Path, name: str, title: str, tier: str = "standard") -> None:
    state = json.loads((proj / ".tracespec.json").read_text(encoding="utf-8"))
    state["changes"][name] = {"title": title, "tier": tier, "phase": "propose", "spec": {"status": "draft"}}
    state["activeChange"] = name
    w(proj / ".tracespec.json", json.dumps(state, indent=2))


def write_change(proj: Path, name: str, proposal: str, design: str, delta: str, tasks: str) -> Path:
    d = proj / ".tracespec" / "changes" / name
    w(d / "proposal.md", proposal)
    w(d / "design.md", design)
    w(d / "specs" / "checkout" / "spec.md", delta)
    w(d / "tasks.md", tasks)
    return d


# ---- change 1: add-cart ------------------------------------------------------------------------------------

PROPOSAL_1 = """# Proposal: Add a cart
Version: 1.0
Status: Draft, for approval
Change: add-cart
Ref: SHOP-12

## Request

> Add a cart that totals the items in it and lets a shopper pay with a gift card.

## Goal

| ID | Goal | Source | Ref |
|---|---|---|---|
| G-1 | A shopper sees what a cart costs and can pay with a gift card | Q-1 | SHOP-12 |

## Capabilities touched

| Capability | New or existing | Why |
|---|---|---|
| checkout | new | The pricing and payment rules of a cart |

## Questions

| ID | Question | Answer (word for word) | Kind |
|---|---|---|---|
| Q-1 | How are item prices represented? | Whole numbers, in cents. | asked |
| Q-2 | Which payment methods must work first? | Gift cards. Cards come later. | asked |

What must never happen (their words): A shopper is charged more than the items cost.

## Assumptions

| ID | Item | Status | Source |
|---|---|---|---|
| ASM-1 | Item prices are never negative | confirmed | Q-1 |
"""

DESIGN_1 = """# Design: Add a cart

## Existing code facts

- Tests are plain pytest functions in `tests/`, named `test_*.py`.
- `shop/catalog.py` already prices single items with `price_of(sku)`. The cart builds on that idea but does not change the catalogue.

## Design decisions

| ID | Decision | Why | Source |
|---|---|---|---|
| D-1 | Two pure functions in a new module `shop/cart.py` | It matches `shop/catalog.py`: plain functions, no state | Q-1 |

## Interfaces the tests call

Test naming rule: every test name carries the number of the criterion it checks, for example `test_AC1_...`.

| Name and location | Signature | Behaviour on error |
|---|---|---|
| shop.cart.total | total(items: list[int]) -> int | none |
| shop.cart.accept_gift | accept_gift(card: str) -> bool | returns False for a card that is not a gift card |

## Affected areas

| Path | New or changed | What |
|---|---|---|
| shop/cart.py | new | total and accept_gift |

## Risks

| ID | Risk | What limits it |
|---|---|---|
| R-1 | A cart total that differs from the sum of the item prices | AC-1 pins the sum |
"""

DELTA_1 = """# Delta: checkout

Purpose: Prices a shopper's cart: its total, discounts and the payment methods accepted at checkout.

## ADDED

### Rules

| ID | Rule | Source |
|---|---|---|
| FR-1 | The total of a cart is the sum of its item prices | Q-1 |
| FR-2 | A gift card is accepted as a payment method | Q-2 |

### Criteria

| ID | Covers | Given / When / Then | Source |
|---|---|---|---|
| AC-1 | FR-1 | Given item prices 100 and 250, when the cart is totalled, then the total is 350 | Q-1 |
| AC-2 | FR-2 | Given the gift card GC-1, when it is offered as payment, then it is accepted | Q-2 |
"""

TASKS_1 = """# Tasks: Add a cart

- [ ] T-1 The interfaces of design.md as stubs, coder only (serves D-1)
- [ ] T-2 Total and gift cards (serves FR-1, FR-2, AC-1, AC-2, needs T-1)
"""

OVERVIEW_1 = """# Add a cart

> Developer overview: read this to understand the feature without opening the agent files in `.tracespec/`. Keep it short.

## Purpose

Shoppers need to see what their cart costs and to pay with a gift card. This change adds the first rules of the `checkout`
capability: the total of a cart, and gift cards as a payment method.

## Design

One new module, `shop/cart.py`, next to `shop/catalog.py`. It is two pure functions with no state: `total` adds up item prices and
`accept_gift` recognises a gift card by its `GC-` prefix. Prices are whole numbers in cents, the unit the catalogue already uses, so the
cart never calls or changes the catalogue. Nothing existing calls the cart yet.

Key decision: plain functions rather than a `Cart` class, because there is no state to hold. A class can wrap them later without
changing callers.

## Key components

| Component | Path | Responsibility |
|---|---|---|
| Cart pricing | `shop/cart.py` | Totals a list of item prices and recognises gift cards |
"""

TEST_1 = '''from shop.cart import accept_gift, total


def test_AC1_total_is_the_sum_of_item_prices():
    assert total([100, 250]) == 350


def test_AC2_a_gift_card_is_accepted():
    assert accept_gift("GC-1") is True
'''

# ---- change 2: add-discount --------------------------------------------------------------------------------

PROPOSAL_2 = """# Proposal: Add a discount
Version: 1.0
Status: Draft, for approval
Change: add-discount
Ref: SHOP-31

## Request

> Give orders over 100 a 10% discount. Gift cards are moving to the payments service.

## Goal

| ID | Goal | Source | Ref |
|---|---|---|---|
| G-1 | Larger orders cost less, and the cart no longer owns gift cards | Q-1 | SHOP-31 |

## Capabilities touched

| Capability | New or existing | Why |
|---|---|---|
| checkout | existing | A new discount rule, a changed total, and one rule withdrawn |

## Questions

| ID | Question | Answer (word for word) | Kind |
|---|---|---|---|
| Q-1 | From what order total does the discount apply? | Over 10000 cents, which is 100.00. | asked |
| Q-2 | What happens to gift cards in the cart module? | The payments service takes them over. Remove them here. | asked |

What must never happen (their words): A discount is applied twice.

## Assumptions

| ID | Item | Status | Source |
|---|---|---|---|
| ASM-1 | The total becomes a float because 10% of a whole number of cents need not be whole | confirmed | Q-1 |
"""

DESIGN_2 = """# Design: Add a discount

## Existing code facts

- `shop/cart.py` has `total(items)` returning an int, and `accept_gift(card)`. Both are covered by tests in `tests/test_cart.py`.
- Tests are plain pytest functions, named `test_*`.

## Design decisions

| ID | Decision | Why | Source |
|---|---|---|---|
| D-1 | The discount is applied inside `total` and the result becomes a float | One place to apply it, so it cannot be applied twice | Q-1 |

## Interfaces the tests call

| Name and location | Signature | Behaviour on error |
|---|---|---|
| shop.cart.total | total(items: list[int]) -> float | none |

## Affected areas

| Path | New or changed | What |
|---|---|---|
| shop/cart.py | changed | the discount in total; accept_gift removed |

## Risks

| ID | Risk | What limits it |
|---|---|---|
| R-1 | The discount applied twice | D-1 and AC-3 |
"""

DELTA_2 = """# Delta: checkout

## ADDED

### Rules

| ID | Rule | Source |
|---|---|---|
| FR-3 | An order whose total is over 10000 gets 10% off | Q-1 |

### Criteria

| ID | Covers | Given / When / Then | Source |
|---|---|---|---|
| AC-3 | FR-3 | Given one item priced 15000, when the cart is totalled, then the total is 13500.0 | Q-1 |

## MODIFIED

### Rules

| ID | Rule | Source |
|---|---|---|
| FR-1 | The total of a cart is the sum of its item prices as a float, before any discount | ASM-1 |

### Criteria

| ID | Covers | Given / When / Then | Source |
|---|---|---|---|
| AC-1 | FR-1 | Given item prices 100 and 250, when the cart is totalled, then the total is the float 350.0 | ASM-1 |

## REMOVED

| ID | Reason | Migration |
|---|---|---|
| FR-2 | Gift cards moved to the payments service | Call payments.accept_gift |
| AC-2 | Gift cards moved to the payments service | Call payments.accept_gift |
"""

TASKS_2 = """# Tasks: Add a discount

- [ ] T-1 The float total and the discount (serves D-1, FR-1, FR-3, AC-1, AC-3)
- [ ] T-2 Remove gift card acceptance (serves FR-2, AC-2, needs T-1)
"""

OVERVIEW_2 = """# Add a discount

> Developer overview: read this to understand the feature without opening the agent files in `.tracespec/`. Keep it short.

## Purpose

Larger orders should cost less, and gift cards are moving to the payments service. This change gives orders over 100.00 a 10% discount
and removes gift card handling from the cart.

## Design

Only `shop/cart.py` changes. `total` now returns a float and applies the discount inside itself, so it can only be applied once:

```mermaid
flowchart LR
    A["item prices (cents)"] --> B["total: sum as float"] --> C{"over 10000?"}
    C -- yes --> D["x 0.9"] --> E["result"]
    C -- no --> E
```

`accept_gift` is gone: callers must use the payments service (`payments.accept_gift`) instead. The catalogue is untouched.

Key decision: the threshold is a module constant, `DISCOUNT_THRESHOLD`, not a parameter, because every caller wants the same rule. If
tiers are ever needed, that constant becomes a table.

## Key components

| Component | Path | Responsibility |
|---|---|---|
| Cart pricing | `shop/cart.py` | Totals item prices and applies the 10% discount over the threshold |
"""

TESTS_2 = '''from shop.cart import total


def test_AC1_total_is_a_float_before_any_discount():
    result = total([100, 250])
    assert result == 350.0
    assert isinstance(result, float)


def test_AC3_orders_over_the_threshold_get_ten_percent_off():
    assert total([15000]) == 13500.0
'''

README_EXAMPLE = """# Example project: shop

A tiny project that went through two TraceSpec changes, generated by `scripts/make_example.py` with the real tools. Look around:

| Where | What |
|---|---|
| `.tracespec.json` | State and layout (which paths are tests and code, the test command) |
| `.tracespec/specs/checkout/spec.md` | The living spec: rules, criteria, withdrawn rules |
| `.tracespec/specs/checkout/trace.db`, `history.jsonl` | The binary trace baseline and the hash-chained ledger |
| `.tracespec/changes/archive/` | The two archived changes: proposal, delta, design, tasks, review log |
| `docs/features/` | The one human-facing overview per change |

Try these from this folder (paths assume the repository layout; Python 3.10+ is enough, pytest is only needed to run the tests):

```bash
python ../../tools/check.py . --view                      # capabilities and drift
python ../../tools/check.py . --audit --no-run            # hash checks against the baseline
python ../../tools/check.py . --trace FR-1                # why a rule exists and what proves it
python ../../tools/check.py . --trace SHOP-31             # everything built for a ticket
python ../../tools/check.py . --trace shop/cart.py:6      # why does this line exist?
```

Then edit `shop/cart.py` and run `--audit --no-run` again: the audit names the rules and criteria that function serves.
"""


# ---- library: one document, then the quick lane ------------------------------------------------------------

PROPOSAL_LIBRARY = """# Proposal: Fees for late books

Version: 1.0
Status: Draft, for approval
Change: late-fees
Tier: small (one document: request, questions, delta, design and tasks)
Ref: LIB-7

## Request

> Charge a fee when a book comes back late.

## Goal

| ID | Goal | Source |
|---|---|---|
| G-1 | Readers bring books back on time, and a forgotten book does not become expensive | Q-1, Q-2 |

## Questions

| ID | Question | Answer (word for word) |
|---|---|---|
| Q-1 | How much is it, for example for a book that is 3 days late? | 20 cents a day, so 60 cents. |
| Q-2 | Is there a maximum, for example for a book that is 40 days late? | Yes, 5 euros. |
| Q-3 | And a book that comes back on the due date, or earlier? | That is free, of course. |

What must never happen (their words): Somebody pays for a book that was on time.

## Assumptions

| ID | Item | Status | Source |
|---|---|---|---|
| ASM-1 | Fees are whole numbers, in cents | confirmed | Q-1 |

## Capability: lending

Purpose: What a reader pays for a borrowed book, and when.

### ADDED

#### Rules

| ID | Rule | Source |
|---|---|---|
| FR-1 | A book that is returned late costs 20 cents for each day after the due date | Q-1, ASM-1 |
| FR-2 | The fee for one book is at most 500 cents | Q-2, ASM-1 |
| FR-3 | A book that is returned on the due date or earlier costs nothing | Q-3 |

#### Criteria

| ID | Covers | Given / When / Then | Source |
|---|---|---|---|
| AC-1 | FR-1 | Given a book due on 1 March 2026, when it is returned on 4 March 2026, then the fee is 60 | Q-1 |
| AC-2 | FR-2 | Given a book due on 1 March 2026, when it is returned 25, 26 or 40 days later, then the fee is 500 | Q-2 |
| AC-3 | FR-3 | Given a book due on 1 March 2026, when it is returned on that day or on any day before it, then the fee is 0 | Q-3 |

## Existing code facts

- `lending/loans.py` has `due_date(borrowed: date) -> date`. Dates are `datetime.date` everywhere.
- Tests are plain pytest functions in `tests/`, named `test_*`.

## Design decisions

| ID | Decision | Why | Source |
|---|---|---|---|
| D-1 | One pure function in a new module `lending/fees.py` | It matches `lending/loans.py`: plain functions on dates | Q-1 |

## Interfaces the tests call

| Name and location | Signature | Behaviour on error |
|---|---|---|
| lending.fees.late_fee | late_fee(due: date, returned: date) -> int | none |

## Affected areas

| Path | New or changed | What |
|---|---|---|
| lending/fees.py | new | late_fee |

## Tasks

- [ ] T-1 The interface as a stub (serves D-1)
- [ ] T-2 The fee (serves FR-1, FR-2, FR-3, AC-1, AC-2, AC-3, needs T-1)
"""

TEST_LIBRARY = """from datetime import date, timedelta

from lending.fees import late_fee

DUE = date(2026, 3, 1)


def test_AC1_three_days_late_costs_60_cents():
    assert late_fee(DUE, date(2026, 3, 4)) == 60


def test_AC2_the_fee_stops_at_five_euros():
    assert [late_fee(DUE, DUE + timedelta(days=n)) for n in (25, 26, 40)] == [500, 500, 500]


def test_AC3_the_due_date_itself_is_free():
    assert late_fee(DUE, DUE) == 0
"""

TEST_LIBRARY_FIX = """

def test_AC3_a_book_that_comes_back_early_is_free():
    assert late_fee(DUE, DUE - timedelta(days=5)) == 0
"""

FEES_BUILT = """def late_fee(due, returned):
    days = (returned - due).days
    return min(days * 20, 500)
"""

FEES_FIXED = """def late_fee(due, returned):
    days = max((returned - due).days, 0)
    return min(days * 20, 500)
"""

FEES_CLEAN = """CENTS_PER_DAY = 20
MAX_FEE = 500


def late_fee(due, returned):
    days_late = max((returned - due).days, 0)
    return min(days_late * CENTS_PER_DAY, MAX_FEE)
"""

OVERVIEW_LIBRARY = """# Fees for late books

> Developer overview: read this to understand the feature without opening the agent files in `.tracespec/`. Keep it short.

## Purpose

A book that comes back late now costs its reader a small fee, with a maximum, so that a forgotten book does not become expensive.

## Design

One pure function, `late_fee`, takes the due date and the day the book came back and returns whole cents. It sits next to
`lending/loans.py`, which computes the due date, and neither calls the other. Nothing collects the fee yet.

Key decision: the function gets both dates instead of a number of days, so that no caller has to count days itself.

## Key components

| Component | Path | Responsibility |
|---|---|---|
| Late fees | `lending/fees.py` | The fee for one book, from its due date and the day it came back |
"""

README_LIBRARY = """# Example project: library

The short ways through TraceSpec: a small change with **one document**, then a **bug fix** and a **refactor** with none. Generated by
`scripts/make_example.py` with the real tools; what an agent would write (documents, tests, code) stands in that script.

## 1. A small change

> `/tracespec charge a fee when a book comes back late`

| What went in | What came out |
|---|---|
| [One document](%(archive)s/proposal.md): the request, three answers, three rules, three criteria | [The code](lending/fees.py) and [its tests](tests/test_fees.py) |
| One approval | [The living spec](.tracespec/specs/lending/spec.md) and [a short overview](docs/features/late-fees.md) |

## 2. A bug fix

> `/tracespec quick a book that comes back 5 days early gets a fee of -100 cents`

Criterion AC-3 already says that such a book is free, but its only test tried the due date itself. So this is not new behaviour, and it needs no
proposal: a new test for AC-3, and the fix.

```diff
%(fix_diff)s
```

The tool runs the new test on the old code as well, and accepts the fix because it fails there:

```
$ check.py . --quick --note "%(fix_note)s"
%(fix_out)s
```

## 3. A refactor

> `/tracespec quick give the two numbers in late_fee a name`

```diff
%(clean_diff)s
```

There is no new test, so the tool runs all tests and also breaks the edited code on purpose, to see whether they would notice:

```
$ check.py . --quick --note "%(clean_note)s"
%(clean_out)s
```

## Look around

Run these in this folder (Python 3.10+ is enough):

```bash
python ../../tools/check.py . --view                      # capabilities and drift
python ../../tools/check.py . --trace AC-3                # both tests of the criterion, and the code
python ../../tools/check.py . --audit --no-run            # clean: both quick edits are part of the record
```
"""


def start(proj: Path, code: str) -> None:
    """What every example project has before its first change, next to its own code."""
    w(proj / ".gitignore", ".pytest_cache/\n__pycache__/\n.tracespec-junit.xml\n.tracespec-check.json\n")
    detected = json.loads(subprocess.run([sys.executable, str(TOOLS / "check.py"), "--detect", str(proj)],
                                         capture_output=True, text=True, check=True).stdout)
    w(proj / ".tracespec.json", json.dumps({
        "process": "tracespec", "processVersion": "2.0", "activeChange": None, "changes": {},
        "layout": {"tests": detected["tests"], "code": [code], "testCmd": detected["testCmd"], "junit": detected["junit"]}},
        indent=2))


def publish(proj: Path, out: Path) -> None:
    """Replace the committed example with the project, without what only a run leaves behind."""
    if out.exists():
        shutil.rmtree(out)
    for src in sorted(proj.rglob("*")):
        rel = src.relative_to(proj)
        if set(rel.parts) & TRANSIENT_DIRS or src.name in TRANSIENT_FILES or rel.parts[:2] == (".tracespec", "cache"):
            continue
        if src.is_file():
            dst = out / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    print(f"wrote {out.relative_to(ROOT).as_posix()}")


def build_shop(out: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp) / "shop"
        # the project before any change
        w(proj / "pyproject.toml", "[project]\nname = 'shop'\nversion = '0.0.0'\n")
        w(proj / "shop" / "__init__.py", "")
        w(proj / "shop" / "catalog.py", 'PRICES = {"apple": 120, "pear": 150}\n\n\ndef price_of(sku):\n    return PRICES[sku]\n')
        w(proj / "tests" / "test_catalog.py", 'from shop.catalog import price_of\n\n\ndef test_price_of_a_known_sku():\n    assert price_of("apple") == 120\n')
        start(proj, "shop/**")

        # ---- change 1
        d = write_change(proj, "add-cart", PROPOSAL_1, DESIGN_1, DELTA_1, TASKS_1)
        register(proj, "add-cart", "Add a cart")
        check(proj, "--baseline")
        check(proj, "--gate", "2")
        check(proj, "--approve", "change", "--by", "Example Developer", "--words", "Yes, approve")
        check(proj, "--task-start", "T-1")
        w(proj / "shop" / "cart.py", "def total(items):\n    raise NotImplementedError\n\n\ndef accept_gift(card):\n    raise NotImplementedError\n")
        check(proj, "--task-done", "T-1")
        w(proj / "tests" / "test_cart.py", TEST_1)                       # the tests exist and fail first
        check(proj, "--gate", "3")
        check(proj, "--task-start", "T-2")
        w(proj / "shop" / "cart.py", 'def total(items):\n    return sum(items)\n\n\ndef accept_gift(card):\n    return card.startswith("GC-")\n')
        check(proj, "--task-done", "T-2")
        check(proj, "--gate", "4")
        check(proj, "--overview")
        w(proj / "docs" / "features" / "add-cart.md", OVERVIEW_1)
        check(proj, "--review", "none")
        check(proj, "--archive")

        # ---- change 2
        write_change(proj, "add-discount", PROPOSAL_2, DESIGN_2, DELTA_2, TASKS_2)
        register(proj, "add-discount", "Add a discount")
        check(proj, "--baseline")
        check(proj, "--gate", "2")
        check(proj, "--approve", "change", "--by", "Example Developer", "--words", "Yes, approve")
        w(proj / "tests" / "test_cart.py", TESTS_2)                      # AC-1 updated, AC-3 added, AC-2's test deleted
        check(proj, "--gate", "3")
        check(proj, "--task-start", "T-1")
        w(proj / "shop" / "cart.py",
          'DISCOUNT_THRESHOLD = 10000\n\n\ndef total(items):\n    subtotal = float(sum(items))\n'
          '    return subtotal * 0.9 if subtotal > DISCOUNT_THRESHOLD else subtotal\n\n\n'
          'def accept_gift(card):\n    return card.startswith("GC-")\n')
        check(proj, "--task-done", "T-1")
        check(proj, "--task-start", "T-2")
        w(proj / "shop" / "cart.py",
          'DISCOUNT_THRESHOLD = 10000\n\n\ndef total(items):\n    subtotal = float(sum(items))\n'
          '    return subtotal * 0.9 if subtotal > DISCOUNT_THRESHOLD else subtotal\n')
        check(proj, "--task-done", "T-2")
        check(proj, "--gate", "4")
        check(proj, "--overview")
        w(proj / "docs" / "features" / "add-discount.md", OVERVIEW_2)
        check(proj, "--review", "none")
        check(proj, "--archive")
        check(proj, "--audit")                                          # a full audit, with a fresh test run
        w(proj / "README.md", README_EXAMPLE)
        publish(proj, out)


def build_library(out: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp) / "library"
        w(proj / "pyproject.toml", "[project]\nname = 'library'\nversion = '0.0.0'\n")
        w(proj / "lending" / "__init__.py", "")
        w(proj / "lending" / "loans.py", "from datetime import timedelta\n\nLOAN_DAYS = 21\n\n\ndef due_date(borrowed):\n"
                                         "    return borrowed + timedelta(days=LOAN_DAYS)\n")
        w(proj / "tests" / "test_loans.py", "from datetime import date\n\nfrom lending.loans import due_date\n\n\n"
                                            "def test_a_loan_lasts_three_weeks():\n    assert due_date(date(2026, 3, 1)) == date(2026, 3, 22)\n")
        start(proj, "lending/**")
        git(proj, "init", "-q")
        commit(proj, "The project before TraceSpec")

        # ---- a small change: one document
        w(proj / ".tracespec" / "changes" / "late-fees" / "proposal.md", PROPOSAL_LIBRARY)
        register(proj, "late-fees", "Fees for late books", tier="small")
        check(proj, "--baseline")
        check(proj, "--gate", "2")
        check(proj, "--approve", "change", "--by", "Example Developer", "--words", "Yes, approve")
        check(proj, "--task-start", "T-1")
        w(proj / "lending" / "fees.py", "def late_fee(due, returned):\n    raise NotImplementedError\n")
        check(proj, "--task-done", "T-1")
        w(proj / "tests" / "test_fees.py", TEST_LIBRARY)
        check(proj, "--gate", "3")
        check(proj, "--task-start", "T-2")
        w(proj / "lending" / "fees.py", FEES_BUILT)
        check(proj, "--task-done", "T-2")
        check(proj, "--gate", "4")
        check(proj, "--overview")
        w(proj / "docs" / "features" / "late-fees.md", OVERVIEW_LIBRARY)
        check(proj, "--review", "none")
        check(proj, "--archive")
        commit(proj, "Fees for late books (late-fees)")

        # ---- the quick lane: a bug fix with a test that fails on the committed code, then a refactor
        shown = {"archive": next((proj / ".tracespec" / "changes" / "archive").iterdir()).relative_to(proj).as_posix()}
        for name, note, fees, tests in (
                ("fix", "an early return gave a negative fee", FEES_FIXED, TEST_LIBRARY + TEST_LIBRARY_FIX),
                ("clean", "same behaviour, the numbers have names", FEES_CLEAN, TEST_LIBRARY + TEST_LIBRARY_FIX)):
            w(proj / "tests" / "test_fees.py", tests)
            w(proj / "lending" / "fees.py", fees)
            diff = git(proj, "diff", "-U1", "--", "lending", "tests").splitlines()
            shown[name + "_diff"] = "\n".join(x for x in diff if not x.startswith(("diff --git", "index ", "--- ")))
            shown[name + "_note"] = note
            shown[name + "_out"] = check(proj, "--quick", "--note", note).strip()
            commit(proj, note)
        check(proj, "--audit")
        w(proj / "README.md", README_LIBRARY % shown)
        publish(proj, out)


BUILDERS = {"shop": build_shop, "library": build_library}


def verify(src: Path) -> int:
    """Audit a copy of a committed example: spec, ledger, trace baseline and every linked symbol, without running tests."""
    if not src.is_dir():
        print(f"{src} does not exist: run python scripts/make_example.py")
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp) / src.name
        shutil.copytree(src, proj)
        p = subprocess.run([sys.executable, str(TOOLS / "check.py"), str(proj), "--audit", "--no-run"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(p.stdout.strip())
        return p.returncode


def main() -> int:
    ap = argparse.ArgumentParser(description="Build or check the projects in examples/.")
    ap.add_argument("name", nargs="*", help=f"only these: {', '.join(BUILDERS)}")
    ap.add_argument("--check", action="store_true", help="audit the committed examples instead of rebuilding them")
    args = ap.parse_args()
    if set(args.name) - set(BUILDERS):
        ap.error(f"the examples are {', '.join(BUILDERS)}")
    codes = [verify(EXAMPLES / n) if args.check else BUILDERS[n](EXAMPLES / n) or 0 for n in args.name or BUILDERS]
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
