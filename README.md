# Second Brain

A personal knowledge system that reads my notes, so an AI can answer questions about me from
real context instead of guessing. It runs on a laptop with 8 GB RAM: plain Python, no vector
database, no AI model or API key in the code. **Claude Code is the brain**: it turns questions
into searches, reads the matching notes, and answers with sources and dates.

> Status: **v1.0**. All eight roadmap phases are done in a simple, tested form.
> See [docs/ROADMAP.md](docs/ROADMAP.md) for details and the optional extras left.

## What it can do

| Ask Claude Code | What happens |
|---|---|
| "What are my career goals?" | searches the notes and answers, naming each source heading and date |
| "Remember that I want to learn Rust." | saves a dated memory; newer facts win over older ones |
| "Is anything in my notes out of date?" | lists duplicates and topics that may disagree |
| "Give me a review of where I stand." | goals, progress, decisions, connections, gaps, next 3 steps |
| "What should I learn next?" | up to 3 recommendations based on my goals, skills and constraints |

## How it works

```
documents (.md .txt .pdf .docx .html, WhatsApp exports)
  → loaders (everything becomes Markdown)  → clean → chunk by heading
  → metadata: stable id, content hash, heading path, "as of" date
  → data/processed/*.json

question → Claude Code skill → 3-5 keyword queries
  → BM25 search (strict when several queries) → top chunks with dates
  → Claude Code answers only from them, citing headings
```

Search quality is measured, not guessed: on 20 private questions about me (3 of them with no
answer in the notes), the skill-style search finds the right note in the top 5 for 20/20 and
returns nothing for all 3 unanswerable questions. Plain one-line questions score 15/20, which
is why Claude rewrites the question first.

## Setup (Windows, PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Put your notes in `data/documents/`. To also search notes kept elsewhere, list those
folders in `data/sources.txt`, one per line. Then:

```powershell
python run_ingestion.py        # process documents into searchable pieces
claude                         # open Claude Code here and ask
```

## Commands

| Command | Purpose |
|---|---|
| `python run_ingestion.py` | read `data/documents/` into `data/processed/` |
| `python run_search.py "career goals" "career"` | keyword search; `--json` for Claude Code |
| `python run_remember.py --topic Career "fact"` | save a dated memory and refresh the notes |
| `python run_review.py` | duplicates and topics that may disagree |
| `python run_related.py <chunk_id>` | notes most related to one chunk (shared rare words); `--json` |
| `python run_topics.py` | knowledge map: every topic, size, date, thin topics |
| `python run_eval.py` | hit rate @5 on `data/eval/questions.json` (private) |
| `python run_digest.py --since 2026-12-18` | redacted digest of Claude Code conversations, for automatic capture |
| `python run_remember.py --auto "fact"` | save an automatically captured fact under `memories/auto/` |
| `python -m unittest discover -s tests` | run the tests (no network needed) |

Claude Code skills in `.claude/skills/`: `ask-second-brain`, `remember`, `review-memory`,
`review-me`, `what-next`.

## Project layout

```
app/
  ingestion/   loaders.py, cleaner.py, chunker.py, dates.py, pipeline.py
  retrieval/   keyword.py (BM25), evaluate.py, search.py (cosine, for later embeddings)
  embeddings/  base.py (interface), fake.py (tests)
  storage/     store.py (SQLite, for later embeddings)
  memory/      remember.py, review.py
  assistant/   topics.py
.claude/skills/  the five Claude Code skills
docs/          roadmap, architecture, decisions (ADRs), handoff
tests/         unittest suite with made-up content
data/          personal notes, processed chunks, evaluation set — git-ignored, never committed
```

## Privacy

Everything under `data/` is personal and git-ignored. The code sends nothing anywhere. When
you ask Claude Code a question, the matching note pieces are read by Claude, like any other
file in a Claude Code session.

## Docs

- [docs/DAILY-USE.md](docs/DAILY-USE.md): daily habits, automatic capture, phone use
- [docs/ROADMAP.md](docs/ROADMAP.md): phases and status
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): design and data contracts
- [docs/DECISIONS.md](docs/DECISIONS.md): every architectural decision and why
- [docs/HANDOFF.md](docs/HANDOFF.md): vision and working agreement
