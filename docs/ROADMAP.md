# Roadmap

Status legend: `[ ]` not started · `[~]` in progress · `[x]` done and tested

Update this file at the end of every step — it is the source of truth for what exists.
Items are worked on from top to bottom.

---

## Phase 1 — Foundation  `[x]`

- [x] Folder structure and virtual environment (`.venv`)
- [x] `.gitignore` protecting `data/`, `.env`, `.venv`
- [x] Automated tests running with `unittest`
- [x] Git repository

## Phase 2 — Knowledge ingestion  `[x]`

Goal: Markdown documents become clean, meaningful chunks with metadata.

- [x] `cleaner.py` — normalize text, keep headings and paragraphs
- [x] `chunker.py` — split by headings, split large sections by size
- [x] `pipeline.py` + `run_ingestion.py` — write `data/processed/<doc>.json`
- [x] Basic tests with made-up content
- [x] Stable `chunk_id` — same source, section and position give the same ID on every run
- [x] `content_hash` per chunk (SHA-256 of the content)
- [x] `heading_path` per chunk; chunk IDs now use the full path (ADR-008)
- [x] Ignore `#` lines inside fenced code blocks when detecting headings
- [x] Skip chunks that contain only a heading (ADR-009)
- [x] Two documents with the same file name in different folders must not overwrite each other (output mirrors the folder layout)
- [x] Replace `print` with `logging` in `app/`; clear errors for unreadable files (bad files are reported and skipped; CLI exits 1)
- [x] Edge-case tests: empty file, no headings, very long paragraph (found and fixed: a single long line was never split)
- [x] Bring field names in `docs/ARCHITECTURE.md` in line with the code

**Done when:** re-running ingestion on an unchanged document gives identical chunk IDs and hashes.

## Phase 3 — Search  `[x]`

Goal: `python3 run_search.py "What are my career goals?"` returns the right chunks with scores.

- [x] Decide the search approach: keyword search (BM25) with Claude Code as the brain (ADR-011,
      supersedes ADR-003)
- [x] `retrieval/keyword.py` — BM25 over chunks, several queries combined with reciprocal rank fusion
- [x] `embeddings/base.py` — provider interface; fake provider for tests
- [x] `storage/store.py` — SQLite: chunks, vectors, model ID, hashes
- [x] Incremental embedding: only new or changed chunks
- [x] `retrieval/search.py` — normalized cosine, top-K, minimum score
- [x] `run_search.py` CLI — prints rank, score, heading, source, text preview; `--json` for Claude Code
- [x] Hit-rate script: `run_eval.py` + `retrieval/evaluate.py` (hit rate @K; irrelevant questions must return nothing)
- [x] Evaluation set in `data/eval/questions.json` (private): 20 real questions, 3 of them with no
      answer in the notes. First result (19 Dec 2026), hit rate @5:
      - with keyword queries written the way the skill writes them: 19/20 (95%)
      - with the plain question only: 15/20 (75%)
      The queries were written by someone who knew the note headings, so 95% is optimistic.
- [x] Irrelevant questions return nothing (ADR-012): with several queries a chunk must carry at
      least half of a query's IDF weight, so one common word is no longer enough. A single plain
      query stays lenient. Result (19 Dec 2026), hit rate @5: Claude-style queries 20/20 (100%),
      including all 3 questions the notes cannot answer; plain questions 15/20 (75%).
- [x] Tests (no network)
- [ ] Later, optional: real embedding provider (batching, retries, clear errors) — needs a new
      decision, API key and approval; the interface, fake provider, store and cosine search are ready

**Done when:** evaluation hit rate @5 is measured and acceptable, and irrelevant questions
return nothing.

## Phase 4 — Claude Code skill  `[x]`

Goal: Claude Code answers questions about me from my notes, with sources, using `run_search.py`.
No LLM call in the code (ADR-011).

- [x] `.claude/skills/ask-second-brain/SKILL.md` — expand the question into keyword queries, run
      `run_search.py --json`, answer only from the results, cite headings, admit gaps
- [x] "Ask your Second Brain" section in `README.md`
- [x] Try it on real questions and tune the skill text: always add single-word queries
      (ADR-012), prefer the newest `as_of` fact, handle follow-up questions

## Phase 5 — Conversational interface  `[x]`

- [x] Claude Code is the chat interface (ADR-014): the `ask-second-brain` skill handles
      follow-up questions in the same chat and searches again for each new fact.
- [ ] Later, optional: a separate web or phone UI — not needed while Claude Code is the brain.

## Phase 6 — Advanced memory  `[x]`

- [x] Temporal facts: every chunk has `as_of`, taken from a date in its heading or file name
      (`app/ingestion/dates.py`); search results show it (ADR-013)
- [x] Writing new memories from conversations: `run_remember.py` and the `remember` skill save
      dated facts to `data/documents/memories/YYYY-MM.md`, skipping facts already saved
- [x] Duplicate detection and conflict candidates: `run_review.py` and the `review-memory` skill
- [x] Command tests for `run_remember.py` (save, duplicate, `--no-ingest`, `--auto`) and `run_review.py`
- [x] Newer facts win: the `ask-second-brain` skill answers with the latest `as_of` fact first
- [x] Relationships between memories: `run_related.py <chunk_id>` lists the most related other
      chunks (BM25 with the chunk's rarest words; copies skipped; `--json`); the `review-me`
      skill uses it for connections (ADR-021)
- [ ] Later, optional: automatic consolidation

## Phase 7 — Multi-source ingestion  `[x]`

- [x] Loaders turn every file into Markdown first (`app/ingestion/loaders.py`, ADR-015), so the
      rest of the pipeline is unchanged
- [x] PDFs: one "Page N" section per page (pypdf, text-based PDFs only, 30 MB limit)
- [x] Text files and meeting transcripts saved as `.txt`
- [x] Chat exports: WhatsApp `.txt` exports become one section per day; Markdown chat exports
      work as they are
- [x] Word files (`.docx`): read with `zipfile` + `xml.etree` only; Title and Heading 1-6
      styles become Markdown headings, list items become bullets, table rows become
      `a | b` lines (ADR-020)
- [x] Saved web pages (`.html` / `.htm`): `html.parser` only; h1-h6 become headings, scripts and
      styles are dropped; local files only, links are never followed (ADR-020)
- [x] Notes in `.md` / `.markdown`; one output file per source, so `notes.md` and `notes.pdf` do
      not collide
- [x] Keyword search (BM25) is the search (Phase 3)
- [ ] Later, optional: fetching web pages from the network, project repositories, scanned PDFs (OCR)

## Phase 8 — Intelligent personal assistant  `[x]`

- [x] Knowledge map: `run_topics.py` lists every topic with size, `as_of` date and thin
      topics; `--since` shows what changed recently (ADR-016)
- [x] Progress and goal tracking, decision recall, idea linking, knowledge gaps, learning
      summaries: the `review-me` skill
- [x] Context-aware recommendations and project help: the `what-next` skill
- [ ] Later, optional: scheduled weekly reviews saved as memories

---

## v1.0 — 19 Dec 2026

All eight phases are done in a simple, tested form. Optional extras left for later: real
embeddings (Voyage AI or similar), a web or phone UI, web pages and repositories as sources,
OCR for scanned PDFs, scheduled reviews.

---

## v1.1 — Automatic capture  `[x]`

Goal: Second Brain stays up to date without the user typing "remember" (ADR-017, ADR-018).

- [x] Extra source folders: `data/sources.txt` (private) or `run_ingestion.py --include-dir`;
      outputs under `data/processed/_extra/<folder>/`; hidden and tool folders skipped
- [x] Outputs of deleted documents are removed on every run (never for a folder that was not
      read, and never when a folder is missing)
- [x] All commands work from any folder (defaults point inside the project)
- [x] `run_digest.py`: a redacted digest of Claude Code conversations (user messages and
      written replies only; tool output, thinking and system text dropped; secrets masked)
- [x] `run_remember.py --auto`: captured facts go to `data/documents/memories/auto/`
- [x] A daily job on the laptop reads the digest, calendar and git history, and saves only
      lasting facts (set up outside this repository)
- [x] Command tests for `run_digest.py` (date parsing, bad `--since`, empty folder) and `run_topics.py`
      (text output, thin marker, empty folder); `run_digest.py` now sets UTF-8 output in its
      `__main__` block like the other commands, so `main()` can be tested
