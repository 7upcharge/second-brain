---
name: ask-second-brain
description: Use when the user asks about themselves, their past decisions, goals, projects or notes. Searches the user's Second Brain notes with keyword search and answers only from what it finds, with sources.
---

# Ask the Second Brain

Answer questions about the user from their own notes. The notes are processed into chunks
in `data/processed/`. Search is keyword-based (BM25), so you must supply good keywords.

## Steps

1. Turn the question into 3 to 5 short keyword queries: the main words, synonyms, related
   words, and likely headings. Always include one or two queries that are a single important
   word (for example `"subjects"` or `"coffee"`). With several queries, a note must match the
   important words of a query, so a one-word query is what lets an exact topic through. Example: "What are my career goals?" becomes
   `"career goals"`, `"job plans future"`, `"work ambition"`, `"become lead"`.
2. Run the search from the repository folder (on the user's Windows laptop use
   `.venv\Scripts\python.exe` instead of `python`):

   ```
   python run_search.py --json "<query 1>" "<query 2>" "<query 3>"
   ```

   Each argument is one query. Add `--top-k 8` if you need more results.
3. If the command says to run `run_ingestion.py` first, tell the user to run it and stop.
4. Read the results. If they look off-target, try one more round with different words.
5. Answer only from the results, in very simple language. For each fact, name the source
   heading (the `heading_path`) it came from.

## Rules

- Never invent facts about the user. If the notes do not say it, do not say it.
- If nothing relevant is found, say so plainly and suggest what note the user could add.
- If the notes disagree, show both and say which looks newer, if known.
- Never print more of the notes than needed: quote a short line at most, not whole chunks.
- Do not open or print files in `data/` directly; use `run_search.py`.
