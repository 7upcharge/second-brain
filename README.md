# Second Brain — Phase 2.2 Document Ingestion Pipeline

A lightweight, section-aware document ingestion pipeline for **Second Brain** built using pure Python standard library utilities.

---

## Features & Architecture

1. **Document Detection**: Scans `data/documents/` recursively for `.md` files.
2. **UTF-8 Reading & Cleaning**: Strips trailing whitespace, unprintable characters, and excessive blank line padding while preserving Markdown semantics (headings, list items, code blocks, blockquotes).
3. **Section-Aware Chunking**: Splits text into semantic chunks bounded by Markdown heading sections (`#`, `##`, `###`) with size thresholds.
4. **Rich Metadata Annotation**: Every chunk includes 7 standard metadata attributes:
   - `chunk_id`
   - `source`
   - `file_name`
   - `file_type`
   - `section`
   - `chunk_index`
   - `created_at`
5. **JSON Storage**: Output chunks are persisted to `data/processed/<file_name>.json`.

---

## Quick Start & Ingestion Command

### 1. Ingest Documents
To run the document ingestion pipeline on all `.md` files in `data/documents/`:

```bash
python run_ingestion.py
```

Optional arguments:
```bash
python run_ingestion.py --docs-dir data/documents --output-dir data/processed
```

---

## Ask your Second Brain

1. Put your notes (`.md` files) in `data/documents/` and run `python run_ingestion.py`.
2. Open Claude Code in this folder and ask a question about yourself, for example
   "What are my career goals?". The `ask-second-brain` skill turns the question into several
   keyword queries, searches your notes, and answers with the headings it used.
3. Or search directly. Each argument is one query; results from all queries are combined:

```bash
python run_search.py "career goals" "future plans"
python run_search.py --top-k 3 --json "career goals" "future plans"
```

Search is keyword-based (BM25). There is no AI model or API key in the code; Claude Code
reads the results and writes the answer (see ADR-011 in `docs/DECISIONS.md`).

To measure search quality, write questions with expected chunk IDs in `data/eval/questions.json`
(private) and run `python run_eval.py`. It prints the hit rate @5. A starting template is in
`docs/examples/eval-questions.example.json`; copy real chunk IDs from `python run_search.py --json "..."`.

---

## Verification & Testing

To run the automated test suite and confirm successful ingestion:

```bash
python -m unittest discover -s tests
```

or run the test file directly:

```bash
python tests/test_ingestion.py
```

---

## Directory Structure

```text
second-brain/
├── app/
│   └── ingestion/
│       ├── cleaner.py      # Markdown text cleaning
│       ├── chunker.py      # Section-aware chunking & metadata builder
│       └── pipeline.py     # Pipeline orchestrator
├── data/
│   ├── documents/          # Input Markdown files (e.g., my-notes.md)
│   └── processed/          # Ingested JSON chunk files (e.g., my-notes.json)
├── tests/
│   └── test_ingestion.py   # Test suite
├── README.md               # Documentation & CLI instructions
└── run_ingestion.py        # CLI entry point
```

---

## Project Docs & Privacy

- [docs/ROADMAP.md](docs/ROADMAP.md): phases and current status
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): target design
- [docs/DECISIONS.md](docs/DECISIONS.md): architecture decisions
- [docs/HANDOFF.md](docs/HANDOFF.md): vision and working agreement

`data/` holds personal documents and is git-ignored. Add your own `.md` files to
`data/documents/` to use the pipeline.
