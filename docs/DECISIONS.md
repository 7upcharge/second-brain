# Architecture Decisions

A short log of decisions and why they were made. Add a new entry instead of editing an old
one; if a decision is reversed, mark the old one **Superseded** and link the new one.

Format: context → decision → consequences.

---

## ADR-001 — Plain Python, standard library first

**Status:** Accepted

**Context:** Hardware is limited (8 GB RAM) and the project is meant to be understood and
maintained by me. Frameworks hide what is happening and add many dependencies.

**Decision:** Use plain Python. Add a third-party package only when it clearly saves work
(expected: `numpy`, one embedding client, `python-dotenv`). No LangChain,
LlamaIndex, or similar frameworks.

**Consequences:** Slightly more code to write; much easier to debug, test, and reason about.

---

## ADR-002 — SQLite + NumPy instead of a vector database

**Status:** Proposed (confirm in Phase 3)

**Context:** The knowledge base will hold hundreds to low tens of thousands of chunks.

**Decision:** Store chunks, metadata, and vectors in SQLite (vectors as float32 BLOBs).
Search by loading vectors into NumPy and computing dot products on normalized vectors.

**Consequences:** One file, no server, easy to inspect and back up. Brute-force search stays
in milliseconds at this scale. Revisit only if search becomes measurably slow.

---

## ADR-003 — Embedding provider

**Status:** Superseded by ADR-011 (no embedding provider for now)

**Context:** The data is my personal life: background, goals, decisions. Two realistic options:

| Option                     | Pros                                           | Cons                                                         |
|----------------------------|------------------------------------------------|--------------------------------------------------------------|
| Gemini API (free tier)     | strong quality, no local compute                | data leaves my machine; free-tier terms may allow Google to use it; rate limits; needs internet |
| Local via Ollama (e.g. `nomic-embed-text`, `embeddinggemma`) | private, free, offline, small (< 1 GB RAM) | somewhat lower quality; slower on large batches |

Small embedding models run comfortably on CPU with my hardware — "local is not practical"
applies to large LLMs, not to embedding models.

**Decision:** _pending_. Before deciding: read the current Gemini API data-use terms for the
free tier, and confirm the current model names and supported dimensions for both options.

**Consequences (either way):** The provider sits behind `EmbeddingProvider`; switching later
means re-embedding all chunks, which is cheap at this scale.

---

## ADR-004 — Every vector records the model that produced it

**Status:** Accepted

**Context:** Vectors from different models or dimensions cannot be compared. Mixing them gives
plausible-looking but meaningless results.

**Decision:** Store `embedding_model` and `dimensions` with every vector. Retrieval only
compares a query against vectors from the same model; otherwise it fails loudly.

**Consequences:** Provider swaps are safe; the system can tell which chunks need re-embedding.

---

## ADR-005 — Stable chunk IDs and content hashes

**Status:** Accepted

**Context:** If chunk IDs change on every run, stored vectors become orphaned and everything is
re-embedded. Later phases (updates, duplicates, conflicts) also need to track chunks over time.

**Decision:** `chunk_id` is derived from document ID + heading path + index. `content_hash`
is SHA-256 of the chunk text. Same ID + same hash ⇒ skip embedding.

**Consequences:** Incremental updates and duplicate detection come almost for free.

---

## ADR-006 — Retrieval quality is measured, not eyeballed

**Status:** Accepted

**Context:** Without a benchmark there is no way to know whether a chunking or model change
improved or harmed retrieval.

**Decision:** Maintain an evaluation set of real questions with expected chunk IDs, and report
hit rate @5 after every relevant change.

**Consequences:** Small upfront effort; all later tuning becomes evidence-based.

---

## ADR-007 — Chunk ID index counts within the section

**Status:** Accepted (refines ADR-005)

**Context:** ADR-005 derives `chunk_id` from document ID + heading path + index. If the index
counted across the whole document, adding one section at the top would change every later ID
and force needless re-embedding.

**Decision:** The index counts chunks within a section; sections with the same heading share one
counter. The ID is the file stem plus 16 hex characters of the SHA-256 of
`[source path, section, index]`. Until `heading_path` exists, the nearest heading is the section.

**Consequences:** Editing one section leaves the IDs of other sections unchanged, unless they
share its heading. Moving or renaming a file, or renaming a heading, gives new IDs. Adding
`heading_path` will change IDs once; that must happen before vectors are stored.

---

## ADR-008 — Chunk IDs use the full heading path

**Status:** Accepted (completes ADR-007)

**Context:** ADR-007 used the nearest heading as the section, so every "Goals" heading in a
document shared one counter. Adding a "Goals" section under one parent could shift the IDs of
"Goals" chunks under another parent.

**Decision:** Each chunk carries `heading_path`, the list of enclosing headings from the top
level down (empty before the first heading). The ID key is `[source path, heading_path, index]`
and the index counts within that path. `section` stays as the nearest heading for display.

**Consequences:** Same-named headings under different parents no longer affect each other's IDs.
All chunk IDs changed once with this change; no vectors were stored yet, so nothing was orphaned.
Renaming a parent heading changes the IDs of every chunk beneath it.

---

## ADR-009 — Heading-only sections are skipped, not merged

**Status:** Accepted

**Context:** A heading followed directly by a sub-heading (or by nothing) produced a chunk
whose whole text was the heading line. Such chunks carry no knowledge, waste an embedding, and
can match short queries by accident.

**Decision:** Skip a section that has no text besides its heading line. Merging it into the next
chunk is not needed: since ADR-008 the parent heading is kept in the child's `heading_path`, and
invariant 5 (embed text with its heading path) puts it back into the embedded text.

**Consequences:** Fewer, more useful chunks. A document made only of headings gives no chunks.
Fenced code counts as body text, so a section holding only a code block is kept.

---

## ADR-010 — Processed JSON mirrors the document folder layout

**Status:** Accepted

**Context:** Output was named `<file stem>.json` in one flat folder, so `work/notes.md` and
`home/notes.md` wrote to the same `notes.json` and the second silently replaced the first.

**Decision:** The output path is the document's path under `docs_dir` with the suffix changed to
`.json` (`work/notes.md` → `processed/work/notes.json`). Top-level files keep their old output path.

**Consequences:** No name collisions are possible, and no name-mangling scheme is needed.
Old flat output for documents that sit in sub-folders becomes stale and can be deleted.

---

## ADR-011 — Keyword search now, Claude Code as the brain

**Status:** Accepted (supersedes ADR-003; the number 010 was already taken by the folder-layout decision)

**Context:** ADR-003 asked which embedding provider to use. I do not want a local model or an
embedding API for now. Claude Code, which I already use in this folder, can read text and write
answers, so the code does not need to call any LLM.

**Decision:**
- Search is keyword search with BM25 (Okapi, standard library only) over the processed chunks.
  The heading path is indexed together with the content.
- Claude Code turns a question into several keyword queries (synonyms, related words). The
  rankings of those queries are combined with reciprocal rank fusion.
- Claude Code reads the top chunks and writes the answer with sources. The code makes no LLM
  call and needs no API key.
- The embedding interface, fake provider, SQLite store and cosine search stay in the repository.
  They are the slot for real embeddings later (for example a hosted provider), which will need
  its own decision.

**Consequences:** No model download, no key, no network, nothing private leaves the machine
except what Claude Code itself reads. Recall depends on word overlap, so query expansion by
Claude Code matters. The old Phase 4 (RAG with an LLM client) becomes a Claude Code skill.

---

## ADR-012 — Strict matching when Claude sends several queries

**Status:** Accepted (19 Dec 2026)

**Context:** The first evaluation showed that BM25 returns a chunk as soon as one query word
appears in it. "What's my blood group?" matched two unrelated chunks through the words "group"
and "type", although "blood" appears nowhere. Claude Code could then answer from the wrong note.

**Decision:** When the search gets several queries (the way the skill searches), a chunk counts
for a query only if its matched words carry at least half of that query's IDF weight. Rare words
weigh more, so a missing important word blocks the match. A single plain query stays lenient,
because a natural question usually contains words the notes never use. The skill always adds one
or two single-word queries, which cover themselves fully, so exact topics still get through.

**Consequences:** On the private evaluation set, Claude-style queries went from 19/20 to 20/20,
and all questions without an answer now return nothing. Plain questions stay at 15/20. The rule
lives in `app/retrieval/keyword.py` (`MIN_COVERAGE`) with tests.

---

## ADR-013 — Memory as dated Markdown, reviewed by Claude Code

**Status:** Accepted (19 Dec 2026)

**Context:** Facts change: a career plan, a skill, a college detail. The system needs to save
new facts from conversations, know which fact is newer, and notice duplicates and conflicts,
without a database server or an LLM call in the code.

**Decision:** New facts are saved as bullets under a dated heading in a monthly Markdown file
(`data/documents/memories/YYYY-MM.md`), so they go through the same ingestion as every other
note and stay readable and editable by hand. Each chunk gets an `as_of` date from its heading
or file name. `run_review.py` lists duplicates (same hash, or 80% shared words) and chunks from
different files whose headings share a topic word. The code only finds candidates; Claude Code
reads them and decides which fact is current, preferring the latest `as_of`.

**Consequences:** History is kept, never overwritten. Undated old notes count as older than any
dated fact. Topic matching by heading words is simple and can miss conflicts under unrelated
headings; the review is a helper, not a guarantee.

---

## ADR-014 — Claude Code is the conversational interface

**Status:** Accepted (19 Dec 2026)

**Context:** Phase 5 planned a multi-turn chat interface. Claude Code already is a multi-turn
chat with tools, running in the project folder with the user's plan.

**Decision:** No separate chat app. The `ask-second-brain` skill handles follow-up questions by
searching again with keywords informed by the conversation so far.

**Consequences:** Nothing new to host or maintain. A web or phone UI stays an optional later
item.

---

## ADR-015 — Every source becomes Markdown first

**Status:** Accepted (19 Dec 2026)

**Context:** Phase 7 adds PDFs, text files and chat exports. Each new type could have needed its
own chunker.

**Decision:** A loader turns each file into Markdown with headings (a title, then one section
per PDF page or per chat day). Cleaning, chunking, `as_of` dates and search stay exactly as they
are. pypdf is added as the one new dependency: pure Python, works on Python 3.14, and reads text
PDFs without system libraries. Scanned PDFs without a text layer give no text and a warning.

**Consequences:** Adding a type later means one new loader function. Chat days become headings,
so each day's messages are searchable as one piece.

---

## ADR-016 — The assistant is skills over a knowledge map

**Status:** Accepted (19 Dec 2026)

**Context:** Phase 8 asks for progress and goal tracking, decision recall, idea linking, gap
detection and recommendations. Each could be its own subsystem.

**Decision:** The code provides one new measurement, the knowledge map (`run_topics.py`: topics,
size, date, thin topics). Everything else is Claude Code skills (`review-me`, `what-next`) that
combine the map with keyword search and the dated facts, and must cite the notes they use.

**Consequences:** No new storage or models. The quality of reviews depends on the notes: undated
or thin notes give weaker reviews, and the skills say so instead of guessing.

---

## ADR-017 — Extra source folders, and pruning stale outputs

**Status:** Accepted (20 Dec 2026)

**Context:** The user keeps other Markdown notes outside `data/documents` (a personal
operating-system folder with project and internship notes). Copying them would go stale.
Separately, deleting a document left its processed JSON behind, so deleted notes stayed
searchable.

**Decision:** The pipeline also reads folders listed in `data/sources.txt` or given with
`--include-dir`, in place, skipping hidden and tool folders. Their chunks get the source
`<folder name>/<path>` and are saved under `data/processed/_extra/<folder name>/`. After a run,
processed files whose document no longer exists are deleted, but only inside folders that were
read in that run, and nothing is deleted if a listed folder is missing.

**Consequences:** One search covers all notes. A run without the extra folders leaves their
outputs alone.

---

## ADR-018 — Automatic capture from conversations

**Status:** Accepted (20 Dec 2026)

**Context:** Facts only reach the Second Brain when the user says "remember". The user wants
what they do every day to be captured without asking.

**Decision:** `run_digest.py` turns recent Claude Code conversation files
(`~/.claude/projects/*/*.jsonl`) into a short digest: user messages and Claude's written replies
only, shortened, with key-, token-, password- and code-like strings masked; automated job
conversations are skipped. A daily job on the user's laptop gives Claude Code the digest plus
calendar and git history; Claude Code saves only lasting facts (decisions, goals, finished work,
new skills, interviews) with `run_remember.py --auto`, into `memories/auto/` so they are easy
to check. No code here calls a model or sends data anywhere.

**Consequences:** The memory grows daily without effort. What counts as "lasting" is a judgement
by Claude Code; the user checks the daily list and corrects it. Gmail and Slack are left out
for now because they mostly hold other people's messages.

---

## ADR-019 — Skip copied notes in search; a match must carry more than half

**Status:** Accepted (20 Dec 2026)

**Context:** After adding an extra notes folder, the evaluation fell from 20/20 to 17/20. The
extra folder held a copy of a main note, so every fact appeared twice and pushed other answers
out of the top 5. And "favourite car colour" matched two unrelated notes, one containing "car"
and one "color": each word carried exactly half of the query's weight, which passed the
"at least half" rule of ADR-012.

**Decision:** Search loads main documents first and skips any later chunk with the same content
hash. With several queries, a chunk must now carry more than half of a query's IDF weight, so of
two equally rare words both must match. Answers from project READMEs in the extra folder were
added to the evaluation set as correct.

**Consequences:** Evaluation is back to 20/20 with skill-style queries across both folders, and
plain questions went from 15/20 to 16/20. Duplicates still exist on disk; only search ignores
them.


---

## ADR-020 — Word and saved web pages with the standard library only

**Status:** Accepted (19 Dec 2026)

**Context:** Notes and drafts often live in Word files. A `.docx` is a zip archive holding
XML, so no new package is needed (ADR-015 added pypdf only because PDF cannot be read by hand).

**Decision:** `docx_to_markdown` in `app/ingestion/loaders.py` reads `word/document.xml` with
`zipfile` and `xml.etree`. Paragraph styles Title and Heading 1-6 become `#` headings, list
paragraphs become `-` bullets, and table rows become `- a | b` lines. If the file does not start
with a heading, its name becomes the title. A `#` at the start of plain text is escaped. Files
or text parts over 30 MB are refused; a broken file raises `LoaderError` and the run continues.
Only Heading styles with the standard English ids are recognised; text boxes, headers, footnotes
and old `.doc` files are not read.

**Consequences:** Cleaning, chunking, dates and search are unchanged. Word files with custom
heading styles are read as plain paragraphs: still searchable, just in one larger section.

**Addition — saved web pages:** `.html` / `.htm` files are read with `html.parser`. h1-h6 become
headings, list items become bullets, `script`, `style`, `head` and similar tags are dropped, and
the page `<title>` is the document title when the page has no leading heading. Files are read
from disk only; links are never followed (no network access from code). UTF-8 is tried first,
then Windows-1252. Pages built by JavaScript after loading have little text in a saved file and
give a warning.

---

## ADR-021 — Related notes by shared rare words

**Status:** Accepted (19 Dec 2026)

**Context:** The `review-me` skill should name connections between notes, but without
embeddings (ADR-011) there is no similarity between two chunks.

**Decision:** `KeywordIndex.related(chunk_id)` takes the chunk's eight terms with the highest
term frequency x IDF and ranks the other chunks with BM25 on those terms. A result must share at
least two of them, and exact copies (same content hash) are skipped. `run_related.py` prints the
result, with the shared words, as text or `--json`. The skill reads it; no model runs in code.

**Consequences:** Related means "uses the same rare words", not "means the same": notes that
say the same thing in different words are not linked. Good enough to suggest connections, which
the skill must still justify from the two named notes.
