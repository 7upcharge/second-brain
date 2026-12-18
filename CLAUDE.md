# Second Brain — instructions for Claude

Second Brain is a personal knowledge system: it ingests my documents, splits them into
meaningful chunks, embeds them, stores them locally, and retrieves the relevant ones so an
LLM can answer questions about me with real context instead of guessing.

Read these before doing any non-trivial work:

- `docs/HANDOFF.md` — product vision and what I expect from you
- `docs/ROADMAP.md` — phases and **current status** (source of truth for what is done)
- `docs/ARCHITECTURE.md` — modules, data flow, data contracts
- `docs/DECISIONS.md` — decisions already made, and open ones

## Current phase

**v1.0 done** (all eight phases; see docs/ROADMAP.md for optional extras).
(Update this line whenever the phase changes.)

## Environment

- Windows 11, PowerShell
- Python 3.14 — check that a dependency has wheels for 3.14 before adding it
- 8 GB RAM, NVIDIA RTX 2050 with 4 GB VRAM
- Ollama is installed but not used: no local model, no embedding API for now (ADR-011)
- Hardware is limited: no heavy models, no servers that must stay running, no Docker

## How we work

1. One logical step at a time. Do not build several phases at once.
2. Before coding: explain what we are building, why, which files change, and the expected output.
3. Inspect existing code before changing it. Never assume something exists — check.
4. Do not rewrite working code without a stated reason.
5. After each step: run the tests and show the real output.
6. If a decision of mine is technically wrong, say so and explain the better alternative.
   Do not agree just to be agreeable.
7. When a phase or step is finished, update `docs/ROADMAP.md`. When we make an architectural
   choice, add it to `docs/DECISIONS.md`.

## Engineering rules

- Standard library first. Every new dependency needs a reason.
- No LLM frameworks (LangChain, LlamaIndex, etc.) and no vector database server.
  Plain Python, SQLite and NumPy are enough at this scale.
- Type hints everywhere; small functions; clear names. No clever abstractions.
- Use `logging` in library code, `print` only in CLI scripts.
- Raise specific exceptions; never silently swallow errors.
- Secrets only from environment variables (`.env` is git-ignored). Never hardcode or log a key.
- This repository is **public**. Code, tests, docs and commit messages must not contain
  personal information; tests use made-up content.
- `data/` contains my personal information: never commit it, never print whole documents
  in logs, never send it to a service I have not approved.
- Tests with the built-in `unittest`. Unit tests must not call external APIs — use a fake embedding provider.

## Module boundaries

| Module            | Responsibility                                   | Must not know about     |
|-------------------|--------------------------------------------------|-------------------------|
| `app/ingestion`   | read, clean, chunk, attach metadata               | embeddings, storage     |
| `app/embeddings`  | turn text into vectors (one provider per file)    | storage, retrieval      |
| `app/storage`     | persist chunks, vectors, metadata                 | which provider was used |
| `app/retrieval`   | query embedding + similarity + ranking            | how storage is built    |
| `app/memory`      | save dated memories, find duplicates/conflicts    | retrieval internals     |
| `app/assistant`   | knowledge map of topics                           | retrieval internals     |
| Claude Code skills| read retrieved chunks, answer, cite sources       | (no LLM call in code)   |

Modules talk through plain data records (see `docs/ARCHITECTURE.md`), not shared internals.

## Commands

```powershell
.\.venv\Scripts\Activate.ps1           # use the project's Python
python -m unittest discover -s tests  # run tests
python run_ingestion.py               # process data/documents/ (works today)
python run_search.py "your question"  # keyword search (BM25); add --json for Claude Code
python run_remember.py --topic Career "fact"  # save a dated memory
python run_review.py                 # duplicates and possible conflicts
python run_topics.py                 # knowledge map: topics, size, dates, thin topics
python run_digest.py --since YYYY-MM-DD  # redacted digest of recent Claude Code chats
python run_eval.py                   # retrieval hit rate on data/eval/questions.json
python run_eval.py                    # hit rate @5 from data/eval/questions.json
```
