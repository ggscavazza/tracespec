# Proposal: Fees for late books

Version: 1.0
Status: Approved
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

- [x] T-1 The interface as a stub (serves D-1) files: lending/fees.py symbols: lending/fees.py::late_fee
- [x] T-2 The fee (serves FR-1, FR-2, FR-3, AC-1, AC-2, AC-3, needs T-1) files: lending/fees.py symbols: lending/fees.py::late_fee
