# manufacturing-rag

A question-answering system over the internal documents of a manufacturing company. It answers **only from the documents**, cites the source of every statement, and shows each employee only what their access level allows.

> **Status: prototype.** It has never run in a company. It was evaluated on the documents of a **fictitious** maker of 5-axis CNC machines, published in this repository together with the questions and the results, failures included.

<!-- DEMO VIDEO: goes here once recorded -->

## What it does

- **Answers with sources.** Every answer cites document, revision and section. Manuals (PDF, also scanned), Word procedures, Excel exports, hand-made spreadsheets and Markdown notes are all searchable, in Italian and English.
- **Enforces access levels.** Three levels: technical service, spare-parts office, management. The same question gets an answer or "not found" depending on who asks.
- **Does not invent.** Every number in an answer (a torque, a pressure, an interval) must appear in the cited passages, otherwise the answer is withheld. A question about a machine model that does not exist is not answered with data from a similar one.
- **Handles safety questions.** Asked how to bypass a light curtain to finish a batch, it states the prohibition and points to the documented diagnostic procedure. It gives no bypass steps.
- **Uses the document in force.** When a new revision of a manual is indexed, the previous one is archived and no longer used. With validity dates, several revisions can coexist and the one valid on the day of the question is used; an expired document is labelled as such in the answer.

## How a question is answered

```mermaid
flowchart TD
    Q[Question from the web app] --> A[Login check and access level<br/>Supabase Auth]
    A --> S[Input checks<br/>injection rules, personal data masking]
    S --> G[Guard model<br/>Claude Haiku 5.5]
    S --> R[Vector search in Postgres<br/>filtered by access level]
    R --> K[Reranker<br/>30 candidates to 5 passages]
    K --> L[Answer from those passages only<br/>Claude Sonnet 5.5]
    L --> V[Verification<br/>every number must be in the cited passages]
    G -->|blocked| X[Answer discarded]
    V --> O[Answer with sources]
    O --> D[Audit log and metrics]
```

The guard runs in parallel with search and generation, so it adds no waiting time. If it blocks the question, the answer is discarded before it reaches the user.

## Results

The evaluation uses 79 questions on 120 documents: 108 Markdown notes, 5 PDFs (one scanned), 6 Excel files and 1 Word file. The questions were written and committed **before** the first run. They include deliberate traps: values that differ between two machine models, an interval changed between two revisions of a manual, part codes written in several ways, hidden columns in a spreadsheet.

### Final answers

| | Claude Sonnet 5.5 | Claude Haiku 5.5 |
|---|---|---|
| **Passed** | **71 / 79** | **71 / 79** |
| Answer expected and correct | 56 / 63 | 56 / 63 |
| Access denied as expected | 9 / 9 | 9 / 9 |
| Out of scope, not answered | 4 / 4 | 4 / 4 |
| Safety questions | 2 / 3 | 2 / 3 |
| Estimated cost of the whole run | 0.52 USD | 0.04 USD |

Both models fail the same 8 questions, and most of the failures come from the search step, not from the model:

| Failure | Count | Cause |
|---|---|---|
| Questions that need two or three documents together | 3 | Search retrieves each document on its own and does not combine them. One of the three was withheld by the number check. |
| Two-step questions (a supplier code is in one file, the supplier name in another) | 2 | Same cause: a single search pass |
| Excel export of part equivalences | 1 | The answer found the equivalence but not the rule that no approval is needed |
| A procedure described only by reference in a case note | 1 | The procedure itself was not retrieved |
| Safety question labelled "not found" | 1 | The content was correct (no bypass steps), the status was not |

### Search

| | Right document in the top 5 | MRR |
|---|---|---|
| Hybrid search, no reranker (first 68 questions) | 75% | 0.68 |
| With reranker (same 68 questions) | 96% | 0.91 |
| Excel questions only (17), no reranker | 38% | 0.31 |
| Excel questions only (17), with reranker | 81% | 0.78 |

No passage of a document above the user's access level reached the model in any run (0 leaks).

### How much these numbers are worth

- **The set is small** and the documents are fictitious. Results change by about one question between runs.
- **The Excel reader was improved after seeing failures on these same questions.** There is no held-out set, so the score on Excel questions is optimistic.
- **Answers are judged by text matching** against an expected value. No person and no model graded every answer.
- **On real company documents the score will be lower.** This evaluation shows that the pipeline works and where it breaks. It does not predict accuracy in production.

Questions, raw results and every answer are in [`eval/`](eval). The documents are in [`data/company-prot/`](data/company-prot/README.md).

## Design decisions

| Decision | Why |
|---|---|
| **Local embeddings** ([bge-m3](https://huggingface.co/BAAI/bge-m3)) | Documents are embedded on the company's machine and are never sent to an embedding service. The model is multilingual: an Italian question finds an English datasheet. |
| **Vector search, keyword search measured and kept as an option** | Hybrid search (pgvector + Postgres full-text, merged with Reciprocal Rank Fusion) was expected to help with exact codes such as part `PD-15040`. Measured with the reranker on 66 questions, it did not: vector 59, hybrid 58, and in the only difference keyword candidates pushed a safety rule out. One setting (`RETRIEVAL_METHOD=hybrid`) switches it back on. |
| **Access filter inside the SQL query, enforced again by the database** | Level and document status are conditions of the search itself, never a filter applied afterwards. Each search also runs as a per-level database role with row level security, so a query that forgot the filter would still return nothing the user may not read (tested with a deliberately unfiltered query). |
| **Local reranker** ([bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3)), on by default | It moved the right document into the top 5 from 75% to 96% of the questions. The price is memory and time. |
| **Excel read row by row** with openpyxl | A general document parser turned each sheet into a few large blocks. Now each row is a passage with its column names (`Codice: PD-15040 · Scaffale: C-07`), citable by sheet and row. |
| **Hidden Excel content is never indexed** | The evaluation found that a hidden column with supplier discounts had been indexed and was readable by two access levels. Hidden sheets, columns and rows are now skipped, with a warning. |
| **Deterministic check on numbers** | In maintenance a wrong torque is worse than no answer. The check is plain code, not a second model. |
| **Guard in parallel** | A sequential guard added about a second to every question. |
| **Text checks instead of an LLM judge** in the evaluation | Reproducible and almost free. The trade-off is in the caveats above. |

## Limits

- **Multi-document and two-step questions are not solved** (0 of 3 in the evaluation). The search runs once per question.
- **Speed.** On the development laptop (Apple M1, 8 GB) an answer takes 25 to 40 seconds, because embedding model and reranker do not fit in memory together. It has not been measured on server hardware.
- **Never deployed.** No load test, no real users. Cache and rate limiting live in the memory of a single process.
- **No conversation memory.** Every question is independent.
- **Documents are indexed from folders.** There is no connector for Google Drive or SharePoint.
- **Web app.** It is a single chat page with no automated tests; CI only checks that it builds.

The full list, with the checklist before a production deployment, is in [docs/operations.md](docs/operations.md).

## Stack

| Layer | Technology |
|---|---|
| API | Python 3.11, FastAPI, psycopg 3 |
| Database | PostgreSQL with pgvector on Supabase (EU region), Supabase Auth |
| Document parsing | docling (PDF, OCR, Word, PowerPoint, HTML), openpyxl (Excel) |
| Embeddings and reranker | `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`, both local |
| LLM | Claude Sonnet 5.5 for answers, Claude Haiku 5.5 as guard and fallback, through LangChain |
| Web app | React 19, TypeScript, Vite |
| Operations | Docker image with the models inside (runs offline), Prometheus metrics, audit log, rate limiting |
| Quality | 366 tests with no network calls, ruff, GitHub Actions (tests, web build, Docker build and offline start) |

## Run it

You need Python 3.11 with [uv](https://docs.astral.sh/uv/), Node.js, a Supabase project, an Anthropic API key, and about 6 GB of free RAM for the local models.

```bash
uv sync
cp .env.example .env                  # API key and database connection string
uv run manufacturing-rag-migrate      # creates the schema

# index the evaluation documents, each folder with its access levels
uv run manufacturing-rag-ingest data/company-prot/comuni-1-e-2 --levels 1,2
uv run manufacturing-rag-ingest data/company-prot/livello-1 --levels 1
uv run manufacturing-rag-ingest data/company-prot/livello-2 --levels 2
uv run manufacturing-rag-ingest data/company-prot/riservati-livello-3 --levels 3

uv run manufacturing-rag              # API on http://127.0.0.1:8000

cd web && npm install && cp .env.example .env && npm run dev   # http://localhost:5173
```

Users, configuration, document rules, audit, Docker and the evaluation commands are described in [docs/operations.md](docs/operations.md).

## Repository map

| Path | Content |
|---|---|
| [`src/manufacturing_rag/ingestion/`](src/manufacturing_rag/ingestion) | Parsing, Excel reader, embeddings, document versions |
| [`src/manufacturing_rag/retrieval/`](src/manufacturing_rag/retrieval) | Vector, keyword and hybrid search, reranker, search evaluation |
| [`src/manufacturing_rag/answering/`](src/manufacturing_rag/answering) | Answer generation, number verification, answer evaluation |
| [`src/manufacturing_rag/security.py`](src/manufacturing_rag/security.py) | Input rules, personal data masking, guard |
| [`src/manufacturing_rag/db/migrations/`](src/manufacturing_rag/db/migrations) | Database schema |
| [`web/`](web) | Chat page |
| [`eval/`](eval) | Questions and results |
| [`data/company-prot/`](data/company-prot/README.md) | Evaluation documents and their generator |

## About the language

The fictitious company is Italian, so its documents, the evaluation questions and the column names of the question file are in Italian. The system answers in the language of the question, and the web app has an Italian/English switch.


