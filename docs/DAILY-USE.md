# Using Second Brain every day

How Second Brain fits into a normal day: one home folder for Claude Code, memory that fills
itself, and access from a phone. Everything here runs on your own laptop; your notes never
leave `data/` except when Claude reads them in a session.

## 1. One home folder

Keep a private folder (for example `my-os/`) as the place where you open Claude Code every day.
Its `CLAUDE.md` says who you are, where your notes live, and which skills to use. Add it to
Second Brain's search by listing it in `data/sources.txt`:

```
C:/Users/you/my-os
```

Copy a small skill into that folder (for example `.claude/skills/second-brain/SKILL.md`) that
calls Second Brain with full paths, so it works from there:

```
C:\path\to\second-brain\.venv\Scripts\python.exe C:\path\to\second-brain\run_search.py --json "<query>" "<word>"
C:\path\to\second-brain\.venv\Scripts\python.exe C:\path\to\second-brain\run_remember.py --topic Career "<fact>"
```

All commands default to the project's own `data/` folder, so they work from any folder.

## 2. Three habits

| When | Say to Claude Code | What happens |
|---|---|---|
| You need context about yourself | "What did I decide about my career?" | searches all notes, newest dated fact first |
| Something changes | "Remember that I finished my exams." | saves a dated memory |
| Once a week | "Review where I stand." / "What should I do next?" | goals, progress, gaps, next steps |

## 3. Automatic capture (no typing "remember")

A scheduled Claude Code task on the laptop (for example every morning) can:

1. run `run_digest.py --since <last run>`: your recent Claude Code conversations, redacted
   (only your messages and Claude's written replies; tool output dropped; secrets masked);
2. look at finished calendar events and recent git commits;
3. pick only lasting facts that **you** said, did or confirmed (not Claude's suggestions);
4. check each with `run_search.py` and save new ones with
   `run_remember.py --auto --no-ingest --topic <Topic> "<fact>"`;
5. run `run_ingestion.py` once and record the time in `data/capture/last-capture.txt`;
6. list what it remembered in its report, so you can correct it.

Auto facts are saved under `data/documents/memories/auto/`, apart from the ones you save by
hand, so they are easy to check and delete. See ADR-018.

## 4. From a phone

- **Full access:** turn on Remote Control in the Claude desktop app (Settings → Code), start a
  session in your home folder, and continue it from the Claude mobile app. The laptop must be
  on, awake and online.
- **Morning report:** the scheduled task can email its report to your own address, so you read
  the day's plan and what was remembered on your phone.
- **Laptop off:** a normal mobile chat has your connected apps but not your notes; facts told
  there are not captured until you repeat them in a Claude Code session.

## 5. Keep it healthy

- Read the daily "remembered" list in the first weeks and say what to stop saving.
- Run `run_review.py` now and then for duplicates and out-of-date facts.
- Add questions to `data/eval/questions.json` and run `run_eval.py` after changes to search.
