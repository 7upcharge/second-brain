# Architecture

This describes the **target** design. `docs/ROADMAP.md` says which parts exist today.

## Two paths

The system has a write path (adding knowledge) and a read path (answering questions).
Keeping them separate keeps each one simple.

**Write path** — runs when documents are added or changed:

```
data/documents/*.md
  → ingestion.pipeline   read file (UTF-8), report unreadable files
  → ingestion.cleaner    normalize text, keep headings and paragraphs
  → ingestion.chunker    split by section into coherent chunks + metadata
  → embeddings.<provider>  embed chunks that are new or changed (batched)
  → storage              save chunk text + vector + metadata
```

**Read path** — runs on every question (ADR-011):

```
question
  → Claude Code          turns it into 3-5 keyword queries (synonyms, related words)
  → retrieval.keyword    BM25 over data/processed chunks, one ranking per query,
                         combined with reciprocal rank fusion; no match = no result
  → run_search.py        prints the top chunks (text or --json)
  → Claude Code          reads the chunks, answers with sources, admits gaps
```

The semantic path below (embeddings, SQLite vectors, cosine search) is built and tested but
not on the read path. It is the slot for real embeddings later.

```
question → embeddings.<provider> → retrieval.search (cosine, top-K, minimum score)
```

## Project layout

```
second-brain/
├── app/
│   ├── config.py          settings from environment variables
│   ├── models.py          shared data records (Chunk, SearchResult)
│   ├── ingestion/         cleaner.py, chunker.py, pipeline.py (file reading lives in pipeline.py)
│   ├── embeddings/        base.py (interface), one file per provider
│   ├── storage/           store.py (SQLite)
│   ├── retrieval/         keyword.py (BM25, used today), search.py (cosine, later)
├── data/                  personal data — git-ignored
│   ├── documents/         source files I write
│   ├── processed/         chunk JSON (inspectable, reproducible)
│   └── store/             SQLite database
├── .claude/skills/        ask-second-brain (Phase 4)
├── docs/
├── tests/
├── run_ingestion.py
├── run_search.py
└── run_eval.py
```

## Data contracts

Modules exchange these plain records. Changing a field here is an architectural change —
record it in `docs/DECISIONS.md`.

### Chunk (produced by ingestion)

These are the field names the code writes today (`app/ingestion/chunker.py`).

| Field          | Type        | Notes                                                        |
|----------------|-------------|--------------------------------------------------------------|
| `chunk_id`     | str         | **stable**: file stem + 16 hex chars of SHA-256 of `[source, heading_path, index within that path]` (ADR-007, ADR-008) |
| `source`       | str         | path of the source document, with `/` separators             |
| `file_name`    | str         | e.g. `notes.md`                                              |
| `file_type`    | str         | `"markdown"` for now                                         |
| `section`      | str         | nearest heading, for display (`"General"` before the first heading) |
| `heading_path` | list[str]   | enclosing headings, top level first, e.g. `["Career", "Goals"]`; `[]` before the first heading |
| `chunk_index`  | int         | order within the document                                    |
| `created_at`   | str (ISO)   | when this chunk was produced (UTC); not the date the source was written |
| `content`      | str         | cleaned chunk text                                           |
| `content_hash` | str         | SHA-256 of `content` — detects changes, avoids re-embedding  |

There is no separate `document_id` yet: the `source` path identifies the document. Add one
(and record it in `DECISIONS.md`) if storage needs it. The earlier draft names `source_path`,
`text` and `processed_at` were renamed to `source`, `content` and `created_at`.

### Stored vector (owned by storage)

| Field             | Notes                                                       |
|-------------------|-------------------------------------------------------------|
| `chunk_id`        | links to the chunk                                          |
| `content_hash`    | hash of the text that was embedded                          |
| `embedding_model` | provider + model name, e.g. `provider/model-name`             |
| `dimensions`      | vector length                                               |
| `vector`          | float32, L2-normalized                                      |

### SearchResult (produced by retrieval)

`chunk` + `score` (cosine similarity) + `rank`.

## Invariants

These rules prevent silent, hard-to-debug failures:

1. **Never compare vectors from different models.** Every vector records its model and
   dimension. A query is only compared against vectors from the same model. Changing the model
   means re-embedding everything — the system refuses to mix.
2. **Vectors are normalized on write.** Cosine similarity then becomes a dot product.
3. **Unchanged chunks are not re-embedded.** Same `chunk_id` + same `content_hash` = skip.
4. **Retrieval has a minimum score.** Top-K alone always returns something, even for questions
   the knowledge base cannot answer. Below the threshold, return nothing.
5. **Embedded text includes its heading path.** A chunk like "I chose it because of cost"
   is meaningless without its heading.
6. **Documents and queries are embedded differently** when the provider supports it
   (e.g. task types or prefixes for retrieval documents vs. queries).

## Embedding provider interface

```python
class EmbeddingProvider(Protocol):
    model_id: str      # e.g. "provider/model-name"
    dimensions: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...
```

One file per provider in `app/embeddings/`. Choosing a provider is a config value, not a code
change. Tests use a deterministic fake provider and never hit a network.

## Why no vector database

At hundreds or even tens of thousands of chunks, loading all vectors into a NumPy array and
computing dot products takes milliseconds and a few MB of RAM. SQLite (built into Python)
handles persistence, updates, and inspection. A vector database would add dependencies and a
running process for no benefit at this scale. Revisit only if search becomes measurably slow.

## Retrieval evaluation

`data/eval/questions.json` (private, git-ignored) holds real questions paired with the chunk IDs that should be
returned. A script reports how often the right chunk appears in the top 5. Every change to
chunking, embedding model, or retrieval is judged against this — not by "it looks right".

## v1.0 additions

- **Loaders** (`app/ingestion/loaders.py`): `.md`, `.txt` (WhatsApp exports grouped by day),
  `.pdf` (one section per page), `.docx` (Word headings kept), `.html` / `.htm` (saved web pages) all become Markdown before cleaning and chunking (ADR-015).
- **`as_of`** on every chunk: date from the deepest dated heading or the file name (ADR-013).
- **Memory** (`app/memory/`): `remember.py` appends dated facts to
  `data/documents/memories/YYYY-MM.md`; `review.py` finds duplicates and same-topic pairs.
- **Assistant** (`app/assistant/topics.py`): knowledge map of topics, sizes and dates (ADR-016).
- **Skills** (`.claude/skills/`): `ask-second-brain`, `remember`, `review-memory`, `review-me`,
  `what-next`. Claude Code is the chat interface (ADR-014).

