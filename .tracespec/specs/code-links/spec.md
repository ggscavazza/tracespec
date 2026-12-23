# Capability: code-links

Purpose: Which part of a source file a rule is linked to, so that only an edit of that part asks to look at the rule again.

> Living spec: how this capability behaves now. Written only by `check.py --archive`; never edit it by hand.
> A change proposes edits as a delta; the audit flags any other edit.

## Behavior rules

| ID | Rule | Source |
|---|---|---|
| FR-1 | The entry of a class, or of another type, stands for the text of the class without the text of its members (methods and nested types), in every language | Q-2 (class-links) |
| FR-2 | Without universal-ctags, a file in another language than Python gets one entry for each member of a type, and one for each test inside a `describe` block; every line that is not blank belongs to at least one entry | Q-1, ASM-1 (class-links) |
| FR-3 | A link that 0.2.0 recorded to a class stays valid until the text of the class or of one of its members is edited | ASM-2 (class-links) |

## Acceptance criteria

| ID | Covers | Given / When / Then | Source |
|---|---|---|---|
| AC-1 | FR-1 | Given sample P (Python), when `return 1` in `total` becomes `return 2`, then the hash of `Cart.total` changes and the hashes of `Cart`, `Cart.add` and `Cart.Line.price` stay the same | Q-2 (class-links) |
| AC-2 | FR-1 | Given sample P, when `LIMIT = 100` becomes `LIMIT = 101`, then the hash of `Cart` changes and no other hash does | Q-2 (class-links) |
| AC-3 | FR-1 | Given sample P, when `return 5` in `Line.price` becomes `return 6`, then the hash of `Cart.Line.price` changes and no other hash does | Q-2 (class-links) |
| AC-4 | FR-1 | Given the universal-ctags output for a class `Cart` in lines 1 to 9 with a method `add` in lines 3 to 5, when line 4 changes, then the hash of `Cart.add` changes and that of `Cart` does not; when line 2 changes, then the hash of `Cart` changes and that of `Cart.add` does not | Q-1 (class-links) |
| AC-5 | FR-1 | Given an archived change whose only task edited `Cart.add` of `shop/cart.py` between `--task-start` and `--task-done`, when `Cart.total` is edited later, then `--audit --no-run` exits 0 and prints no DRIFT-CODE; when `Cart.add` is edited, then it exits 1 and names `shop/cart.py::Cart.add` | Q-2 (class-links) |
| AC-6 | FR-2 | Given sample C (C#) and no universal-ctags, when the file is read, then its entries have the names `@using System;`, `@namespace Shop`, `Cart`, `Cart.Total`, `Cart.Total#2`, `Cart.Name` and `Cart.Count`, in this order | Q-1 (class-links) |
| AC-7 | FR-2 | Given sample C and no universal-ctags, when `return 1;` in `Count` becomes `return 2;`, then the hash of `Cart.Count` changes and no other hash does | Q-1 (class-links) |
| AC-8 | FR-2 | Given sample J (Java) and no universal-ctags, when the file is read, then `CartTest.AC1_keeps_100` starts at the line `@Test` above it (line 4) and ends at line 7, and an edit of line 6 changes only its hash | Q-1 (class-links) |
| AC-9 | FR-2 | Given sample T (TypeScript) and no universal-ctags, when the file is read, then the names are `@export function total(sum: number): number {`, `@export class Cart {`, `Cart.add`, `Cart.remove`, `@describe('cart', () => {`, `@it('AC1 keeps 100', () => {` and `@it('AC2 takes 10% off', () => {`, in this order | Q-1 (class-links) |
| AC-10 | FR-2 | Given samples C, J and T and no universal-ctags, when any one line that is not blank gets ` x` added at its end, then the hash or the name of at least one entry changes, for every such line | ASM-1 (class-links) |
| AC-11 | FR-2 | Given a file `a.java` with the one line `class A { int b() { return 1; } }` and no universal-ctags, when it is read, then it has one entry, `@class A { int b() { return 1; } }` | Q-1 (class-links) |
| AC-12 | FR-3 | Given an archived change whose baseline holds, for `shop/cart.py::Cart`, the hash of the whole text of the class as 0.2.0 recorded it (`symbols.text_hash` of its lines), when nothing is edited, then `--audit --no-run` exits 0; when `Cart.total` is edited, then it exits 1 with DRIFT-CODE for `shop/cart.py::Cart` | ASM-2 (class-links) |
| AC-13 | FR-3 | Given a project whose local cache was filled by 0.2.0 (a row in `symcache` with the plain file hash as `filehash`), when `current.sync` runs and no file was edited, then `current.current_symbols` returns the entries of the new version | ASM-2 (class-links) |

## Non-goals

| ID | Not part of this capability | Source |
|---|---|---|

## Withdrawn

Kept so an ID is never reused.

| ID | Was | Reason | By change |
|---|---|---|---|
