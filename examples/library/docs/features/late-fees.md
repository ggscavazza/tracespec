# Fees for late books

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
