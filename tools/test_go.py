"""Tests of --go: whole changes driven by nothing but what it prints, and the commands that record findings, skips and checks.
Run: python -m unittest test_go   (from the tools folder)"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import records  # noqa: E402
import test_flow  # noqa: E402
import test_kit  # noqa: E402
import test_next  # noqa: E402

HALF = "def total(items):\n    return sum(items) * 0.8\n"
RIGHT = "def total(items):\n    result = sum(items)\n    return result * 0.8 if result > 100 else result\n"
TESTS = test_next.TESTS_2.replace("    assert total([100]) == 100\n", "    assert total([100]) == 100\n    assert total([101]) < 90\n")
NO_LIMIT = test_next.TESTS_2.replace("    assert total([100]) == 100\n", "    assert total([200]) == 160\n")


class GoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.env = test_kit.RealEnv(self.tmp.name)
        self.commands = 0

    def go(self, *args, rc=0):
        """What the coordinator does: one command, and it goes as far as it can."""
        self.commands += 1
        got, out = self.env.run(*args, "--go")
        self.assertEqual(got, rc, out)
        return out

    def ran(self, out):
        return re.findall(r"^> (\S+)", out, re.M)

    def start(self, **kw):
        """A second change on a project with one archived change, up to the approval."""
        self.env.archived_change()
        self.go("--new", "add-discount", "--title", "Discount")
        d = self.env.root / ".tracespec/changes/add-discount"
        (d / "specs/checkout").mkdir(parents=True)
        (d / "proposal.md").write_text(test_flow.PROPOSAL.format(name="add-discount"))
        (d / "design.md").write_text(test_flow.DESIGN)
        (d / "tasks.md").write_text(kw.get("tasks", "- [ ] T-1 Discount (serves D-1, FR-1, FR-3, AC-1, AC-3, FR-2, AC-2)\n"))
        (d / "specs/checkout/spec.md").write_text(test_flow.DELTA_2.replace("135", "120"))
        return d

    def approve(self):
        return self.go("--approve", "change", "--by", "Kim", "--words", "yes, go")

    def built(self):
        """The same change with its tests and code in place, just before the review."""
        d = self.start()
        self.approve()
        self.env.write("tests/test_cart.py", TESTS)
        self.go()
        self.env.write("shop/cart.py", RIGHT)
        return d, self.go()


class GoTests(GoCase):
    def test_a_number_that_only_stood_in_a_test_file_before_the_change_is_not_a_test(self):
        self.env.write("tests/test_samples.py", "SAMPLE = 'def test_AC3_x(): pass'\n\n\ndef test_other():\n    assert SAMPLE\n")
        self.start()
        self.assertIn("write new tests for AC-3", self.approve())
        self.env.write("tests/test_cart.py", TESTS)
        self.assertNotIn("write new tests for", self.go())

    def test_a_whole_change_in_seven_commands(self):
        env = self.env
        env.git_init()
        self.start()
        out = self.go()
        for text in ('ask the one question: "Approve the proposal v1.0?"', "+ FR-3 Orders over 100 get 10% off", "+ AC-3 total([150]) is 120",
                     "was: Total is the sum of items", "- FR-2 Gift cards are accepted (goes away: Gift cards are dropped)", "ASM-1 Integers only",
                     "Files: shop/cart.py (changed)", "FR-3 has the limit 100"):
            self.assertIn(text, out)
        out = self.approve()
        self.assertIn("start the agent tracespec-test-writer", out)
        self.assertIn("write new tests for AC-3; change the tests of AC-1 to the new behaviour; delete the tests of AC-2", out)
        self.assertIn(f"Project: {env.root.resolve().as_posix()}", out)

        env.write("tests/test_cart.py", TESTS)
        out = self.go()
        self.assertEqual(self.ran(out), ["--gate", "--task-start"])
        self.assertIn("Criteria before this attempt: AC-1 fail, AC-3 fail", out)
        self.assertIn(".tracespec/specs/checkout/spec.md", out)
        self.assertEqual(self.ran(self.go()), [])                          # the coder was not started: the same step, and no new attempt

        env.write("shop/cart.py", RIGHT)
        out = self.go()
        self.assertEqual(self.ran(out), ["--task-done", "--gate", "--strength", "--overview"])
        self.assertIn("start the agent tracespec-reviewer", out)
        self.assertIn("while it works, write docs/features/add-discount.md", out)

        self.assertEqual(env.run("--review", "none")[0], 0)                # the reviewer itself
        env.write_overview("add-discount")
        out = self.go()
        self.assertEqual(self.ran(out), ["--archive"])
        for text in ("REPORT", "added FR-3, AC-3; changed FR-1, AC-1; withdrawn FR-2, AC-2", "2 of 2 criteria pass", "coding attempts: T-1 1",
                     "findings: none", "files: shop/cart.py, tests/test_cart.py", '"TraceSpec: add-discount (FR-1, FR-2, FR-3)"'):
            self.assertIn(text, out)
        self.assertRegex(out, r"noticed (\d+) of \1 deliberate breaks")
        self.assertEqual(self.commands, 7)

    def test_a_failed_attempt_needs_an_idea_and_leaves_a_record(self):
        env, d = self.env, self.start()
        self.approve()
        env.write("tests/test_cart.py", TESTS)
        self.go()
        env.write("shop/cart.py", HALF)
        out = self.go()
        self.assertIn("NOT DONE: no passing test for AC-1", out)
        self.assertIn("NEXT: T-1: attempt 1 of 3 did not finish it", out)
        self.assertIn("This attempt: only above 100", self.go("--task-start", "T-1", "--note", "only above 100"))
        env.write("shop/cart.py", RIGHT)
        self.assertIn("T-1 done", self.go())
        rows = [r[1:4] for r in records.attempts(d / "build_loop.md", "T-1")]
        self.assertEqual(rows, [["AC-1 fail, AC-3 fail", "", "no passing test for AC-1"], ["AC-1 fail, AC-3 pass", "only above 100", "done"]])

    def test_a_corrected_test_is_judged_without_a_new_attempt(self):
        env = self.env
        self.start()
        self.approve()
        env.write("tests/test_cart.py", TESTS.replace("== 120", "== 121"))
        self.go()
        env.write("shop/cart.py", RIGHT)
        self.assertIn("did not finish it", self.go())
        env.write("tests/test_cart.py", TESTS)
        self.assertIn("T-1 done", self.go())

    def test_a_task_that_breaks_another_test_is_not_done(self):
        env = self.env
        env.write("tests/test_old.py", "from shop.cart import total\n\n\ndef test_old():\n    assert total([1, 1]) == 2\n")
        self.start()
        self.approve()
        env.write("tests/test_cart.py", TESTS)
        self.go()
        env.write("shop/cart.py", RIGHT.replace("    return", "    if len(items) == 2 and result == 2:\n        return 0\n    return"))
        out = self.go()
        self.assertIn("NOT DONE: 1 other test(s) fail", out)
        self.assertIn("FAIL test_old::test_old", out)

    def test_tests_that_do_not_count_stop_it(self):
        self.start()
        self.approve()
        self.env.write("tests/test_cart.py", TESTS + "\n\ndef test_more():\n    pass\n")
        out = self.go(rc=1)
        self.assertIn("TEST005 error", out)
        self.assertIn("STOPPED: check the tests before any code is written", out)
        self.assertIn("goes back to tracespec-test-writer", out)

    def test_a_break_that_no_test_notices_has_to_be_settled(self):
        env, d = self.env, self.start()
        self.approve()
        env.write("tests/test_cart.py", NO_LIMIT)
        self.go()
        env.write("shop/cart.py", RIGHT)
        out = self.go()
        self.assertRegex(out, r"NEXT: settle ST-1(, ST-\d+)*: no test notices when this code breaks")
        self.assertIn("`100` becomes `101`", out)
        env.write_overview("add-discount")
        self.assertIn("NOT ARCHIVED: 2 review finding(s) still open: ST-1, ST-2", env.run("--archive")[1])      # nobody gets around it
        env.write("tests/test_cart.py", TESTS)
        self.assertIn("NEXT: the independent review", self.go())
        self.assertEqual({f["outcome"] for f in records.findings((d / "review_log.md").read_text())}, {"fixed"})

    def test_tests_that_passed_too_early_are_shown_to_the_reviewer(self):
        env = self.env
        self.start()
        self.approve()
        env.write("tests/test_cart.py", TESTS.replace("== 120", "> 1"))
        self.assertIn("TEST006 warning [agent] AC-3", self.go())
        env.write("shop/cart.py", RIGHT)
        out = self.go()
        self.assertIn("NEXT: settle ST-1", out)
        out = self.go("--settle", *re.findall(r"^ +(ST-\d+) shop", out, re.M), "--as", "not-a-problem", "--note", "only for this test")
        self.assertIn("Look at these first, their tests passed before the code was written: AC-3", out)

    def test_findings_and_who_may_settle_them(self):
        env = self.env
        d, out = self.built()
        env.write_overview("add-discount")
        self.assertIn("recorded: IR-1, IR-2, IR-3", env.run("--review", "slow | cart", "odd name", "no limit")[1])
        self.assertIn("NEXT: settle IR-1, IR-2, IR-3", self.go())
        for args in (["--settle", "IR-1"], ["--settle", "IR-1", "--as", "fine", "--note", "x"], ["--settle", "IR-1", "--as", "fixed"],
                     ["--settle", "IR-9", "--as", "not-a-problem", "--note", "x"], ["--settle", "IR-1", "--as", "follow-up", "--note", "later"], ["--review"]):
            self.assertEqual(env.run(*args)[0], 2, args)
        rc, out = env.run("--settle", "IR-1", "--as", "fixed", "--note", "T-2")
        self.assertEqual(rc, 1)
        self.assertIn("neither the code nor the tests changed since IR-1", out)
        env.write("shop/cart.py", '"""The cart."""\n' + RIGHT)
        self.assertEqual(env.run("--settle", "IR-1", "--as", "fixed", "--note", "T-2")[0], 0)
        self.assertIn("NEXT: settle IR-2, IR-3", self.go())
        self.go("--settle", "IR-2", "--as", "not-a-problem", "--note", "the project's style")
        out = self.go("--settle", "IR-3", "--as", "follow-up", "--by", "Kim", "--words", "next month")
        self.assertIn("findings: 1 fixed, 1 not a problem, 1 follow-up", out)
        self.assertIn("left for later: IR-3 no limit (Kim: next month)", out)

    def test_only_some_checks_can_be_skipped_and_the_report_says_so(self):
        env = self.env
        d, out = self.built()
        env.write_overview("add-discount")
        for args in (["--skip", "review"], ["--skip", "tests", "--by", "Kim", "--words", "x"], ["--skip", "review", "--by", "Kim"]):
            self.assertEqual(env.run(*args)[0], 2, args)
        out = self.go("--skip", "review", "--by", "Kim", "--words", "I read it myself")
        self.assertEqual(self.ran(out), ["--archive"])
        self.assertIn("skipped: review: Kim: I read it myself", out)

    def test_the_checks_of_the_project(self):
        env = self.env
        env.write("lint.py", "import sys\nbad = 'tab' in open('shop/cart.py').read()\nprint('tab found' if bad else 'clean')\nsys.exit(bad)\n")
        env.state["checks"] = [{"name": "lint", "cmd": f'"{sys.executable}" lint.py'}, {"name": "list", "cmd": [sys.executable, "lint.py"]}]
        env.save()
        self.start()
        self.approve()
        env.write("tests/test_cart.py", TESTS)
        self.go()
        env.write("shop/cart.py", RIGHT + "# tab\n")
        out = self.go(rc=1)
        self.assertIn("FAIL lint\n  tab found", out)
        self.assertIn("STOPPED: the project's own checks", out)
        env.write("shop/cart.py", RIGHT)
        out = self.go()
        self.assertEqual(self.ran(out), ["--gate", "--checks", "--strength", "--overview"])
        self.assertIn("ok   lint\nok   list", out)

    def test_no_checks_and_one_that_cannot_start(self):
        env = self.env
        self.assertIn("no checks are configured", env.run("--checks")[1])
        env.state["checks"] = [{"name": "gone", "cmd": ["no-such-program-here"]}]
        env.save()
        rc, out = env.run("--checks")
        self.assertEqual(rc, 1)
        self.assertIn("FAIL gone", out)

    def test_a_build_that_somebody_has_to_approve(self):
        env = self.env
        env.state["approveBuild"] = True
        env.save()
        d = self.start_with_build_approval()
        out = self.go()
        self.assertIn("NEXT: ask the developer to approve the build", out)
        rc, out = env.run("--archive")
        self.assertEqual(rc, 1)
        self.assertIn("nobody approved this build", out)
        out = self.go("--approve", "build", "--by", "Kim", "--words", "looks right")
        self.assertEqual(self.ran(out), ["--archive"])
        self.assertFalse(d.exists())

    def start_with_build_approval(self):
        env = self.env
        env.built_change()
        self.assertEqual(env.run("--approve", "build", "--by", "Kim", "--words", "yes")[0], 0)
        rc, out = env.run("--archive", "--ir-open", "0")
        self.assertEqual(rc, 0, out)
        env.archived_change = lambda: None                                 # it is there already
        d, _out = self.built()
        env.write_overview("add-discount")
        self.assertEqual(env.run("--review", "none")[0], 0)
        return d

    def test_a_command_that_fails_is_not_followed_by_anything(self):
        self.start()
        self.go("--approve", "change", rc=2)
        self.assertIn("ask the developer for the approval", self.env.run("--next")[1])

    def test_tests_that_cannot_run_stop_it_at_once(self):
        env = self.env
        env.state["layout"]["testCmd"] = [sys.executable, "-c", "raise SystemExit('no such runner')"]
        env.save()
        rc, out = env.run("--new", "one", "--go")
        self.assertEqual(rc, 2)
        out = self.go(rc=1)
        self.assertIn("STOPPED: record the tests that exist before the change", out)
        self.assertIn("no such runner", out)

    def test_no_active_change(self):
        self.env.archived_change()
        self.assertIn("NEXT: start a change", self.go())

    def test_from_the_command_line(self):
        self.env.archived_change()
        check = Path(__file__).resolve().parent / "check.py"
        p = subprocess.run([sys.executable, str(check), str(self.env.root), "--new", "b", "--tier", "small", "--go"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("next free IDs: FR-3, NFR-1, AC-3, NG-1", p.stdout)
        self.assertTrue(p.stdout.isascii())
        folder = re.search(r"from (\S+/templates/)", p.stdout).group(1)
        self.assertTrue((Path(folder) / "small_proposal.md").is_file())


if __name__ == "__main__":
    unittest.main()
