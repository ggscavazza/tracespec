# A class stands for its own text, and other languages get one entry per method

> Developer overview: read this to understand the feature without opening the agent files in `.tracespec/`. Keep it short.

## Purpose

TraceSpec links each rule to the pieces of code that serve it, and asks you to look at the rule again when one of them changes. A class used to
count as one piece together with all its methods, so an edit in one method also flagged the rules of the others. Now a method is a piece of its
own, in Python, with universal-ctags, and in other languages without it.

## Design

`symbols.resolve` cuts a file into entries: Python through `ast`, other languages through universal-ctags when it is installed, and by
indentation when it is not. All three end in the same helper, `_own_text`. It gives a type the hash of only those of its lines that no member
covers: the header, the fields, the braces. Every line still belongs to an entry, so no edit goes unnoticed.

```mermaid
flowchart LR
  F["source file"] --> R["resolver:<br/>ast, ctags or indentation"]
  R --> O["_own_text:<br/>type without its members"]
  O --> C["cache"]
  C --> H["hash_now(entry, recorded hash)"]
  H --> D["audit, trace, archive, quick lane"]
```

Projects that 0.2.0 archived hold the hash of the whole class, and in files split by indentation the ids of its larger blocks. Nothing is
converted: an entry keeps the hash of all its lines as `whole`, the blocks of 0.2.0 stay known next to today's entries, and
`current.hash_now` returns the recorded hash as long as one of them fits. An archive keeps such a link as it is recorded. Once the old block
is edited, the audit reports it, and the next archive or `--reconfirm` replaces it by links to every entry in its lines. Converting every
baseline at the first run was rejected: it would write protected files without anybody asking for it.

The splitting by indentation reads only headers (`class`, `namespace`, `describe(` and so on), not the grammar of each language. That is as good as
the formatting of the file, and when it finds nothing to split, the block stays whole, as before.

A criterion number in the name of a test class or a `describe` block counts for every test inside it that has no number of its own.

## Key components

| Component | Path | Responsibility |
|---|---|---|
| Resolvers | `tools/symbols.py` | Cut a file into entries with a name, a range of lines and a hash; `VERSION` makes older cached entries be read again |
| Live layer | `tools/current.py` | Keep the entries up to date, and compare a recorded hash with the code as it is now |
| Test work | `tools/steps.py` | Tell whether the tests of a changed criterion are still the old ones |
