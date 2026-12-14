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

## Phase 3 — Semantic memory  `[ ]`

Goal: `python run_search.py "What are my career goals?"` returns the right chunks with scores.

- [ ] **Decide embedding provider** (see DECISIONS.md, ADR-003) and verify model, dimensions,
      SDK support on Python 3.14, limits, and data-use terms
- [x] `embeddings/base.py` — provider interface; fake provider for tests
- [ ] Real provider implementation with batching, retries, and clear errors
- [x] `storage/store.py` — SQLite: chunks, vectors, model ID, hashes
- [ ] Incremental embedding: only new or changed chunks
- [ ] `retrieval/search.py` — normalized cosine, top-K, minimum score
- [ ] `run_search.py` CLI — prints rank, score, heading, source, text preview
- [ ] Evaluation set in `data/eval/` (private): 15–20 real questions with expected chunk IDs + hit-rate script
- [ ] Tests (no network)

**Done when:** evaluation hit rate @5 is measured and acceptable, and irrelevant questions
return nothing.

## Phase 4 — RAG  `[ ]`

Goal: answers in plain language, grounded in retrieved chunks, with sources.

- [ ] Choose LLM (small local model via Ollama vs hosted) — measure quality and speed
- [ ] Context builder: numbered sources, token budget
- [ ] Prompt: answer only from sources, cite them, say when unknown
- [ ] `run_ask.py` CLI
- [ ] Tests for "no relevant info" behavior

## Phase 5 — Conversational interface  `[ ]`

Multi-turn chat over the knowledge base (CLI first, simple UI later).

## Phase 6 — Advanced memory  `[ ]`

Long-term memory, updates, duplicate detection, conflict detection, temporal facts
("valid as of"), topics, relationships, consolidation. Also: writing new memories from
conversations.

## Phase 7 — Multi-source ingestion  `[ ]`

PDFs, chat exports, meeting transcripts, web pages, notes, project repositories.
Possibly keyword search (BM25) alongside semantic search.

## Phase 8 — Intelligent personal assistant  `[ ]`

Progress tracking, goal tracking, decision recall, idea linking, knowledge-gap detection,
learning summaries, project help, context-aware recommendations.
