# Capability: lending

Purpose: What a reader pays for a borrowed book, and when.

> Living spec: how this capability behaves now. Written only by `check.py --archive`; never edit it by hand.
> A change proposes edits as a delta; the audit flags any other edit.

## Behavior rules

| ID | Rule | Source |
|---|---|---|
| FR-1 | A book that is returned late costs 20 cents for each day after the due date | Q-1, ASM-1 (late-fees) |
| FR-2 | The fee for one book is at most 500 cents | Q-2, ASM-1 (late-fees) |
| FR-3 | A book that is returned on the due date or earlier costs nothing | Q-3 (late-fees) |

## Acceptance criteria

| ID | Covers | Given / When / Then | Source |
|---|---|---|---|
| AC-1 | FR-1 | Given a book due on 1 March 2026, when it is returned on 4 March 2026, then the fee is 60 | Q-1 (late-fees) |
| AC-2 | FR-2 | Given a book due on 1 March 2026, when it is returned 25, 26 or 40 days later, then the fee is 500 | Q-2 (late-fees) |
| AC-3 | FR-3 | Given a book due on 1 March 2026, when it is returned on that day or on any day before it, then the fee is 0 | Q-3 (late-fees) |

## Non-goals

| ID | Not part of this capability | Source |
|---|---|---|

## Withdrawn

Kept so an ID is never reused.

| ID | Was | Reason | By change |
|---|---|---|---|
