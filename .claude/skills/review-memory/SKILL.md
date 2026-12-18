---
name: review-memory
description: Use when the user asks to clean up, check or review their Second Brain notes, find duplicates or outdated facts, or asks "what in my notes is out of date?".
---

# Review the memory

Find duplicate notes and facts that may be outdated, and help the user settle them.
On the user's Windows laptop run Python as `.venv\Scripts\python.exe`.

## Steps

1. Run `python run_review.py --json`. It lists pairs of chunks: `duplicates` (same or almost
   the same text) and `same_topic` (the same topic in different files, which may disagree),
   each with heading, source file and `as_of` date.
2. For each `same_topic` pair, search both headings with `run_search.py --json` to read the
   two facts, and decide: they agree, the dated one replaces the older one, or they truly
   conflict.
3. Report in very simple language, at most 8 lines: what is duplicated, what is outdated and
   which fact is current, and what needs the user's decision.
4. Offer fixes, and make them only after the user agrees: save a confirming memory with the
   `remember` skill, or edit the old note if the user asks.

## Rules

- Never delete notes on your own.
- Quote at most a short line from each note.
