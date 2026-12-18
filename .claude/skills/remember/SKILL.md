---
name: remember
description: Use when the user tells a new fact about themselves to keep (a decision, goal, plan, preference, skill, project update, or a correction such as "actually I now..."), or says "remember this" / "save this". Saves it as a dated memory in the Second Brain.
---

# Remember a fact

Save new facts about the user as dated memories, so later answers use the newest
information. On the user's Windows laptop run Python as `.venv\Scripts\python.exe`.

## Steps

1. Split what the user said into separate facts. Write each as one short sentence in the
   first person, in the user's meaning, for example "I want to pursue an MBA." Do not add
   facts the user did not say. If something is unclear, ask before saving.
2. Pick a short topic for each fact, one or two words, reusing the words of existing headings
   where they fit: Career, Education, Skills, Projects, Learning, Health, Preferences, Goals.
3. Save each fact:

   ```
   python run_remember.py --topic "<Topic>" "<fact>"
   ```

   It writes `data/documents/memories/YYYY-MM.md` with today's date in the heading, skips a
   fact that is already in the notes, and refreshes the processed notes.
4. If a fact replaces an older one (the user changed their mind), say so in one line. The
   older note stays as history; the dated new one wins in answers.
5. Tell the user in one or two lines what was saved, under which topic.

## Rules

- Never save passwords, one-time codes, API keys, bank or ID numbers, or health details the
  user did not clearly ask to keep.
- Never save facts about other people beyond what the user needs (a name and a role is fine).
- Do not edit or delete existing notes in `data/documents/` unless the user asks.
