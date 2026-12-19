---
name: review-me
description: Use when the user asks for a review of themselves or their progress, a weekly or monthly review, how they are doing on their goals, what changed recently, what they decided about something, how their projects or ideas connect, or what is missing from their notes.
---

# Review me

A short, honest review of the user's goals, progress, decisions and gaps, built only from
their Second Brain notes. On the user's Windows laptop run Python as `.venv\Scripts\python.exe`.

## Steps

1. Get the map: `python run_topics.py --json`. It lists every topic with its word count, `as_of`
   date and a `thin` flag. For "what changed recently", add `--since <date>` (for example the
   first day of this month).
2. Search the areas the review needs, with the `ask-second-brain` way of searching
   (`python run_search.py --json` with 3 to 5 queries, including single-word ones):
   - goals and plans: `"goals"`, `"plan"`, `"career"`, `"want"`
   - projects and progress: `"project"`, `"built"`, `"status"`, `"phase"`
   - learning: `"learning"`, `"skills"`, `"study"`
   - decisions: `"decided"`, `"decision"`, `"chose"`, `"switch"`
   Use `--top-k 8` for these broad searches.
   For **Connections**, take the chunk ids of two or three important notes from the searches
   and run `python run_related.py <chunk_id> --json --top-k 3` for each. A related note from
   another file or topic, with its shared words, is a connection worth naming; a related note
   from the same heading is not.
3. Write the review in very simple language, under 15 lines, with these parts:
   - **Where you stand**: current goals, newest first (use `as_of`; a dated fact beats an
     undated one).
   - **Progress and decisions**: what the notes show was done or decided, with dates.
   - **Connections**: one or two links between projects, skills and goals that the user may
     not have noticed, each based on two named notes.
   - **Gaps**: important topics that are thin, undated or missing, for example a goal with no
     plan. Short dated facts are not gaps by themselves.
   - **Next 3 steps**: small and concrete, each tied to a note.
4. Name the source heading for every fact. End by offering to save the review's key points
   with the `remember` skill (topic "Review").

## Rules

- Only facts from the notes; mark any general advice as advice, not as a fact about the user.
- If the notes disagree, say which is newer.
- Be honest: if progress is not visible in the notes, say "not in your notes", do not guess.
