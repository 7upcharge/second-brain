# Architecture

This describes the **target** design. `docs/ROADMAP.md` says which parts exist today.

## Two paths

The system has a write path (adding knowledge) and a read path (answering questions).
Keeping them separate keeps each one simple.

**Write path** — runs when documents are added or changed:

```
data/documents/*.md
  → ingestion.loader     read file, detect format
  → ingestion.cleaner    normalize text, keep headings and paragraphs
  → ingestion.chunker    split by section into coherent chunks + metadata
  → embeddings.<provider>  embed chunks that are new or changed (batched)
  → storage              save chunk text + vector + metadata
```

**Read path** — runs on every question:

```
question
  → embeddings.<provider>  embed the question (same model as the chunks)
  → retrieval            cosine similarity, top-K, minimum score
  → rag.context (later)  format chunks as numbered sources
  → rag.llm (later)      answer from sources, cite them, admit gaps
```

## Project layout

```
second-brain/
├── app/
│   ├── config.py          settings from environment variables
│   ├── models.py          shared data records (Chunk, SearchResult)
│   ├── ingestion/         loader.py, cleaner.py, chunker.py, pipeline.py
│   ├── embeddings/        base.py (interface), one file per provider
│   ├── storage/           store.py (SQLite)
│   ├── retrieval/         search.py
│   └── rag/               (Phase 4)
├── data/                  personal data — git-ignored
│   ├── documents/         source files I write
│   ├── processed/         chunk JSON (inspectable, reproducible)
│   └── store/             SQLite database
├── docs/
├── tests/
├── run_ingestion.py
└── run_search.py
```

## Data contracts

Modules exchange these plain records. Changing a field here is an architectural change —
record it in `docs/DECISIONS.md`.

### Chunk (produced by ingestion)

| Field          | Type        | Notes                                                        |
|----------------|-------------|--------------------------------------------------------------|
| `chunk_id`     | str         | **stable**: document ID + section path + index within section |
| `document_id`  | str         | stable ID of the source document                             |
| `source_path`  | str         | relative path under `data/documents/`                        |
| `heading_path` | list[str]   | e.g. `["Career", "Goals"]`                                   |
| `chunk_index`  | int         | order within the document                                    |
| `text`         | str         | cleaned chunk text                                           |
| `content_hash` | str         | SHA-256 of `text` — detects changes, avoids re-embedding     |
| `created_at`   | str (ISO)   | when the source was written (if known)                       |
| `processed_at` | str (ISO)   | when this chunk was produced                                 |

### Stored vector (owned by storage)

| Field             | Notes                                                       |
|-------------------|-------------------------------------------------------------|
| `chunk_id`        | links to the chunk                                          |
| `content_hash`    | hash of the text that was embedded                          |
| `embedding_model` | provider + model name, e.g. `ollama/nomic-embed-text`       |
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
    model_id: str      # e.g. "ollama/nomic-embed-text"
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
