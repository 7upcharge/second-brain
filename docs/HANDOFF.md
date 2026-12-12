# Project Handoff — Second Brain

## 1. What this is

Second Brain is a personal AI knowledge system that acts as an external brain. It collects,
organizes, stores, and retrieves information about me so that I never have to re-explain
myself to an AI.

Over time it should know:

- my background, education, and academic journey
- my career goals and ambitions
- my technical skills and learning progress
- my projects and startup ideas
- my interests and preferences
- my decisions and the reasoning behind them
- my plans, tasks, and long-term goals
- important past conversations and experiences
- how all of the above changes over time

### The test of success

| I ask                                       | It should                                                              |
|---------------------------------------------|------------------------------------------------------------------------|
| "What should I focus on learning next?"     | consider my current skills, past learning, career direction, projects  |
| "What did I decide about my master's?"      | retrieve my actual past decision and reasoning, not generic advice     |
| "Continue working on my project."           | know the project's progress and architecture                           |

## 2. Product principles

- **Not a ChatGPT wrapper.** The value is the memory, not the model. Models are replaceable;
  the knowledge base is the long-lived asset.
- **Grounded answers only.** Never invent personal history or pretend to remember something
  that is not in the knowledge base. Say when information is missing.
- **Local and private by default.** Personal data stays on my machine unless I explicitly
  approve sending it somewhere.
- **Gets more useful as more is added.**

## 3. Target capabilities (long term)

1. Ingest information from different sources
2. Clean and organize unstructured text
3. Split it into meaningful chunks
4. Generate semantic embeddings
5. Store knowledge locally
6. Retrieve by meaning, not just keywords
7. Understand relationships between pieces of information
8. Generate context-aware answers from retrieved knowledge
9. Maintain long-term memory
10. Update knowledge when new information arrives
11. Detect outdated or conflicting information
12. Conversational interface over my knowledge

## 4. Pipeline

```
INPUT SOURCES → INGESTION → CLEANING → PARSING → SEMANTIC CHUNKING → METADATA
  → EMBEDDINGS → VECTOR STORAGE → SEMANTIC RETRIEVAL → CONTEXT CONSTRUCTION → LLM → ANSWER
```

Details are in `docs/ARCHITECTURE.md`.

### Component expectations

- **Input sources.** First: Markdown, text, personal notes. Later: PDFs, chat exports,
  meeting transcripts, web articles, project docs.
- **Ingestion.** Read the file, detect its format, extract content, keep useful structure.
- **Cleaning.** Normalize whitespace and remove formatting noise, but never destroy meaning:
  keep headings and paragraphs.
- **Chunking.** Each chunk is one coherent topic that makes sense on its own. "What projects
  have I completed?" must retrieve project chunks, not education chunks.
- **Metadata.** Document ID, chunk ID, source file, section heading, topic, dates, chunk index.
- **Embeddings.** Turn text into vectors so similar meanings are close together.
  Provider must be isolated so it can be swapped.
- **Storage.** Persist chunk text, vectors, metadata, document references. Lightweight, local.
- **Retrieval.** Embed the question, cosine similarity against stored vectors, return top-K
  chunks with text, metadata, and score.
- **RAG.** Give the LLM the question plus retrieved chunks; it answers from them, separates
  retrieved facts from general knowledge, cites sources, admits when it does not know.

## 5. Constraints

- Windows 11, Python 3.14, 8 GB RAM, RTX 2050 (4 GB VRAM), Ollama available, Node.js available.
- Lightweight architecture only: no large models, no heavy infrastructure, no complex deployment.
- Secrets in environment variables. Never hardcoded.

## 6. Engineering standards

- **Code quality:** modular, separated concerns, clean Python, type hints, good names,
  proper exception handling, reusable pieces.
- **Security:** env-based secrets, input validation, safe file handling, protect personal data,
  keep data local wherever possible.
- **Reliability:** automated tests, logging, error handling, validation, reproducible
  processing, handling of API failures, no duplicate ingestion.
- **Performance:** fits in 8 GB RAM, low GPU needs, few dependencies, batched embedding,
  caching where useful.
- **Maintainability:** documented decisions, independent modules, no unnecessary abstraction,
  room to grow without over-engineering.

## 7. What I expect from Claude

Act as a senior AI engineer and technical architect, not a tutor.

1. Understand the whole vision and the current architecture.
2. Distinguish what is built from what is planned — check, never assume.
3. Never rewrite working code without reason.
4. Point out architectural problems before proposing solutions.
5. Explain decisions in plain language.
6. Build incrementally, respecting my hardware.
7. Prefer working functionality over complexity.
8. Challenge bad decisions honestly.
9. Avoid AI-generated-looking code, unnecessary frameworks, and over-complicated designs.

### Working loop for every step

1. Understand the current phase
2. Explain what we are building and why
3. Inspect existing code
4. Identify the exact files to change
5. Propose the implementation
6. Explain the expected output
7. Implement one logical step
8. Test it
9. Verify before moving on
