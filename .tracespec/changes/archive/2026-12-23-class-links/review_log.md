# Review log

## Approvals

| Document | Version | Approver's words (exact) | Name | Date | Gate | Fingerprint |
|---|---|---|---|---|---|---|
| Proposal | 0.1 | yes, approve the proposal and build it | knrl | 2026-12-23 | approve | 2e8e7387ff7d2911 |
| Archive | 0.1 | archived: every criterion passes, no review finding open, no file outside the affected areas | automatic | 2026-12-23 | archive | 27c2cec9ecb54510 |

## Amendments

| Date | Proposal version | Note | Fingerprint before | Fingerprint after |
|---|---|---|---|---|
| 2026-12-23 | 0.1 | Two existing code facts added, no rule or criterion changed: symbols.resolve is what computes the hashes, and current.sync calls it only for files that are not cached | 2e8e7387ff7d2911 | f0809076aa7fc097 |
| 2026-12-23 | 0.1 | tools/steps.py also compares a recorded hash with the current one (found by the coder): added to D-2, to the affected areas and to T-2. No rule or criterion changed | f0809076aa7fc097 | 8f15e619314f2fe5 |
| 2026-12-23 | 0.1 | D-5 says that attributes and annotations are left out when the name of a member is read (asked by the test writer). No rule or criterion changed | 8f15e619314f2fe5 | 393c249a21305edd |
| 2026-12-23 | 0.1 | The independent review found IR-1 to IR-8. D-7 to D-10 and T-3 fix them; the exception in ASM-2 is no longer needed. No rule or criterion changed | 393c249a21305edd | 7b19589cc68772cd |
| 2026-12-23 | 0.1 | D-9 says what a Kotlin name in backticks becomes: the name without the backticks. The test writer asked | 7b19589cc68772cd | 4de5ef16986abf11 |
| 2026-12-23 | 0.1 | D-11 and D-12: tasks that 0.2.0 finished keep their code when the change is archived after the update, and the hook knows the old blocks. The coder found both | 4de5ef16986abf11 | 19174dcce3e6bb90 |
| 2026-12-23 | 0.1 | D-11 says for which changes a lost entry is printed: those that 0.2.0 started. The test writer asked | 19174dcce3e6bb90 | bf6f67bf8c5d7a6d |

## Independent review

| ID | Finding | Outcome | Why |
|---|---|---|---|
| ST-1 | tools/check.py:912: no test of AC-1, AC-2, AC-3, AC-4, AC-5, AC-12, AC-13 notices when `'--ir-open' in args` becomes `'--ir-open' not in args` in `if "--ir-open" in args and not (ir or "").isdigit():` | not a problem | The same break was repeated in a copy and older tests notice it (test_next, test_trace, test_quick, test_go); --strength asks only the tests of this change's criteria |
| ST-2 | tools/current.py:203: no test of AC-1, AC-2, AC-3, AC-4, AC-5, AC-12, AC-13 notices when `ac in out` becomes `ac not in out` in `if ac in out and hash_now(node, syms, files, h) != h:` | not a problem | The same break was repeated in a copy and older tests notice it (test_next, test_trace, test_quick, test_go); --strength asks only the tests of this change's criteria |
| ST-3 | tools/graph.py:93: no test of AC-1, AC-2, AC-3, AC-4, AC-5, AC-12, AC-13 notices when `n['kind'] in ('symbol', 'test', 'file')` becomes `n['kind'] not in ('symbol', 'test', 'file')` in `if n["kind"] in ("symbol", "test", "file"):` | not a problem | The same break was repeated in a copy and older tests notice it (test_next, test_trace, test_quick, test_go); --strength asks only the tests of this change's criteria |
| ST-4 | tools/ledger.py:382: no test of AC-1, AC-2, AC-3, AC-4, AC-5, AC-12, AC-13 notices when `base is None` becomes `base is not None` in `if base is None or not spec_file.is_file():` | not a problem | The same break was repeated in a copy and older tests notice it (test_next, test_trace, test_quick, test_go); --strength asks only the tests of this change's criteria |
| ST-5 | tools/quick.py:95: no test of AC-1, AC-2, AC-3, AC-4, AC-5, AC-12, AC-13 notices when `files is None` becomes `files is not None` in `if files is None:` | not a problem | The same break was repeated in a copy and older tests notice it (test_next, test_trace, test_quick, test_go); --strength asks only the tests of this change's criteria |
| ST-6 | tools/quick.py:54: no test of AC-1, AC-2, AC-3, AC-4, AC-5, AC-12, AC-13 notices when `data is None` becomes `data is not None` in `if data is None or b"\0" in data:` | not a problem | The same break was repeated in a copy and older tests notice it (test_next, test_trace, test_quick, test_go); --strength asks only the tests of this change's criteria |
| ST-7 | tools/steps.py:75: no test of AC-6, AC-7, AC-8, AC-9, AC-10, AC-11 notices when `'::' in t` becomes `'::' not in t` in `if "::" in t or ops[ac] != "ADDED" or ac not in mentions:` | not a problem | The same break was repeated in a copy and older tests notice it (test_next, test_trace, test_quick, test_go); --strength asks only the tests of this change's criteria |
| ST-8 | tools/symbols.py:207: no test of AC-6, AC-7, AC-8, AC-9, AC-10, AC-11 notices when `s[end:end + 1] in ('(', '[')` becomes `s[end:end + 1] not in ('(', '[')` in `if s[end:end + 1] in ("(", "["):` | fixed | a later check: the tests notice it, or the code is gone |
| ST-9 | tools/symbols.py:23: no test of AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9, AC-10, AC-11, AC-12, AC-13 notices when `2` becomes `3` in `VERSION = 2            # raise it when a resolver gives other symbols or hashes: files that are cached already are then read again` | not a problem | Any new number has the same effect: cached files are read again |
| ST-10 | tools/symbols.py:189: no test of AC-6, AC-7, AC-8, AC-9, AC-10, AC-11 notices when `4` becomes `5` in `line = line.expandtabs(4)` | not a problem | The width of a tab matters only when one block mixes tabs and spaces; an edit still changes an entry (AC-10) |
| IR-1 | tools/links.py:241 and tools/ledger.py:415: the first archive of any change in the same capability (nothing edited), or the first reconfirm, replaces the whole-class hash of a 0.2.0 link by the hash of the class without its members and links no member, against FR-3: with a TypeScript class that 0.2.0 linked only as '@export class Cart {', archiving an unrelated change and then editing the body of Cart.remove gives an audit without drift and exit 0, so its rules are never asked about again. | fixed | T-3 |
| IR-2 | tools/links.py:243: a C# file that 0.2.0 linked as '@{' and '@namespace Shop' loses the '@{' link without any message when a change of the same capability is archived before an audit was run: the archive exits 0 and prints nothing about it, and later edits of the methods are not reported, while ASM-2 promises that such a link is reported once. | fixed | T-3 |
| IR-3 | tools/symbols.py:288 with tools/links.py:112: a criterion number that stands in the describe and not in the it, such as describe('AC1 total') with it('keeps 100') inside, links only the describe, whose hash no longer holds its tests: changing toBe(100) to toBeDefined() inside gives an audit without drift where 0.2.0 reported DRIFT-TEST, and for a MODIFIED AC-1 steps.test_work goes on saying that its tests are as they were after the inner test was rewritten. | fixed | T-3 |
| IR-4 | tools/symbols.py:307: a top-level C++ class with 'public:' or 'private:' in column 0, a common style, gets no entry for its members, against FR-2: 'class Cart {' is a block of one line and what follows becomes one block '@public:', because _ACCESS is used only inside types. | fixed | T-3 |
| IR-5 | tools/symbols.py:314: a C# file with a byte order mark, as Visual Studio writes it, whose first line is 'namespace Shop' or 'public class Cart' stays one block without any member, against FR-2, because the mark in front of the word keeps _DECLARES from matching. | fixed | T-3 |
| IR-6 | tools/symbols.py:237: a Kotlin test whose name stands in backticks, 'AC1 keeps 100', becomes 'CartTest.100' (the last word of the name), so the number of the criterion is lost, against D-5, and the criterion is linked to the whole test file. | fixed | T-3 |
| IR-7 | tools/current.py:138: a task that was started with 0.2.0 and is finished after the update records every member of every TypeScript or Java class among the code files as touched, although nothing was edited, because the snapshot does not know the new names and carries no version as symcache does. | fixed | T-3 |
| IR-8 | tools/test_symbols.py:278: AC-12 checks D-2 only through the audit: all 306 tests still pass when the recorded hash is no longer passed to hash_now in graph.py:96, in quick.py:135-143, in steps.py:84, in check.py:976 or in current.py:203 (each tried in a copy), so the trace, the quick lane, the next step, the archive and the stale runs could treat an unedited 0.2.0 class link as changed and no test would notice. | fixed | T-3 |

## Skipped checks

| Date | What was skipped | Why (the developer's words) |
|---|---|---|
