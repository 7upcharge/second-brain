---
name: what-next
description: Use when the user asks what to learn next, what to work on next, which project or skill to focus on, or asks for a recommendation or study plan that should fit them personally.
---

# What next

Personal recommendations that fit the user's goals, skills, projects, hardware and time,
grounded in their Second Brain notes. On the user's Windows laptop run Python as
`.venv\Scripts\python.exe`.

## Steps

1. Read the user's current situation with `python run_search.py --json --top-k 8` and 3 to 5
   queries per area, including single-word ones:
   - goals: `"goals"`, `"career"`, `"plan"`
   - current skills: `"skills"`, `"languages"`, `"knowledge"`
   - learning style and preferences: `"learning"`, `"style"`, `"preferences"`
   - projects in progress: `"project"`, `"phase"`, `"building"`
   - constraints: `"hardware"`, `"laptop"`, `"time"`, `"exams"`
2. Prefer the newest facts (`as_of`). If goals disagree (for example an older engineering goal
   and a newer MBA plan), say so and ask which one the recommendation should serve, or give
   one recommendation for each.
3. Give at most 3 recommendations. For each: what to do, why it fits this user (name the notes
   it is based on), the first small step for this week, and how they will know it worked.
4. Keep it in very simple language, under 15 lines. Mark general knowledge ("in general,
   recruiters look for...") as general, separate from facts about the user.
5. Offer to save the chosen plan with the `remember` skill (topic "Plan").

## Rules

- Never invent the user's skills, progress or goals.
- If the notes are too thin to recommend well, say what is missing and ask one or two short
  questions first.
