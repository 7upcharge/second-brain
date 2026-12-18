---
name: ask-second-brain
description: Use when the user asks about themselves, their past decisions, goals, plans, projects, skills, preferences or notes, including follow-up questions in the same chat. Searches the user's Second Brain notes with keyword search and answers only from what it finds, with sources and dates.
---

# Ask the Second Brain

Answer questions about the user from their own notes. The notes are processed into chunks
in `data/processed/`. Search is keyword-based (BM25), so you must supply good keywords.
On the user's Windows laptop run Python as `.venv\Scripts\python.exe`; elsewhere `python`.

## Steps

1. Turn the question into 3 to 5 short keyword queries: the main words, synonyms, related
   words, and likely headings. Always include one or two queries that are a single important
   word (for example `"subjects"` or `"coffee"`). With several queries, a note must match the
   important words of a query, so a one-word query is what lets an exact topic through.
   Example: "What are my career goals?" becomes `"career goals"`, `"future plans job"`,
   `"career"`, `"goals"`.
2. Run the search from the repository folder:

   ```
   python run_search.py --json "<query 1>" "<query 2>" "<query 3>"
   ```

   Each argument is one query. Add `--top-k 8` for broad questions ("everything about my
   projects").
3. If the command says to run `run_ingestion.py` first, tell the user to run it and stop.
4. Read the results. If they look off-target, try one more round with different words.
5. Answer only from the results, in very simple language. For each fact, name the source
   heading (the `heading_path`) it came from.

## Dates and newer facts

- Each result has `as_of`: the date the fact was written or confirmed, or null if unknown.
- When results disagree, the one with the latest `as_of` is the current fact; a dated fact
  is newer than an undated one. Say the newer fact first, then mention the older one and its
  date, for example: "Your newest note (19 Dec 2026) says MBA; an older note said AI engineer."
- If two facts disagree and neither has a date, show both and ask which is true.

## Follow-up questions

The chat itself is the conversation. For a follow-up ("and what about my projects?"), use
the earlier question and answer to pick better keywords, and search again: do not answer a
new fact from memory of an earlier result unless that result already contains it.

## Rules

- Never invent facts about the user. If the notes do not say it, do not say it.
- If nothing relevant is found, say so plainly and suggest what note the user could add, or
  offer to save it with the `remember` skill.
- Never print more of the notes than needed: quote a short line at most, not whole chunks.
- Do not open or print files in `data/` directly; use `run_search.py`.
