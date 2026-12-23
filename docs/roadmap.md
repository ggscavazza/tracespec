# Roadmap

What we work on, what waits for someone to need it, and what we decided against. No dates and no promises: open an issue to argue for
something, above all if you need it.

## Now

1. **Measure the benefit, and lower the cost.** [`bench/`](../bench/README.md) compares Claude Code with and without TraceSpec on small tasks
   with hidden tests. There is no result yet, only two trial runs of two tasks each: both ways solved nearly all of them, and a TraceSpec session
   cost four to seven times as much. The bookkeeping has moved from the agent to the tool since then. The next run has to show what that
   saves, and on which kind of change the rest is worth paying.
2. **Languages other than Python.** The test commands for vitest, jest, .NET, Maven and Go have been run on small real projects, by hand; Gradle has
   not, and CI runs only Python. `--strength` breaks Python code only.
3. **TraceSpec on TraceSpec.** This repository's own changes go through the process. It is the only test of what a benchmark of single tasks
   cannot show: whether living specs and drift checks still help after the tenth change.
4. **The callers of changed code, for the reviewer.** It is asked to look for harm to existing callers and has to find them itself.

## When someone needs it

- **A GitHub Action** for `--audit`. The [steps for your pipeline](team-workflow.md#ci) work today; an action would make them one line.
- **Other agent hosts.** The agents and the guard use Claude Code features. The tools themselves do not.
- **More export formats** for the matrix. There is Markdown (`--export`), JSON and Mermaid (`--trace`).

## Decided against

- **Telemetry or network access** in the tools.
- **Dependencies.** The tools stay standard-library only, so no parser library such as tree-sitter either.
- **Letting a model decide coverage.** Checks derive their verdicts from files, git and a real test run.
- **Committing, pushing or deploying for you.**
- **Warnings that follow the call graph.** `--audit` runs the whole test suite, so a caller that breaks fails a test. A warning for each caller of
  each changed function would mostly be noise.
- **Executable criteria** such as Gherkin steps. They tie the process to a test framework. Tests that have to fail first, `--strength` and the
  independent review look for weak tests instead.
- **Watching lockfiles.** Every update of a dependency would flag every rule. Run the tests instead: `--audit` does.
