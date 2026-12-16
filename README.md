# manufacturing-rag

[![CI](https://github.com/piergiuseppefava-art/manufacturing-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/piergiuseppefava-art/manufacturing-rag/actions/workflows/ci.yml)

A question-answering system over the internal documents of a manufacturing company. It answers **only from the documents**, cites the source of every statement, and shows each employee only what their access level allows.

> **Status: prototype.** It has never run in a company. It was evaluated on the documents of a **demo company**, an invented maker of 5-axis CNC machines, published in this repository together with the questions and the results, failures included.

<!-- DEMO VIDEO: goes here once recorded -->

## What it does

- **Answers with sources.** Every answer cites document, revision and section. Manuals (PDF, also scanned), Word procedures, Excel exports, hand-made spreadsheets, CSV tables and Markdown notes are all searchable, in Italian and English.
- **Enforces access levels.** Three levels: technical service, spare-parts office, management. The same question gets an answer or "not found" depending on who asks.
- **Checks the numbers it gives.** Before an answer is shown, each number in it is looked up in the cited passages; if one is missing, the answer is withheld. A value with a unit (a torque, a pressure, an interval, a current) must be there with the same unit, written next to it or in its table's column header: "45 bar" is not backed by "45 Nm", and neither a leading question ("is it 50 Nm?") nor a page number can back it. The check finds numbers, not meanings: it does not see whether a value belongs to the right part, and a number written without a unit must also be in a passage without a unit, or be a code, page, revision or date of the question or labels (see [Limits](#limits)). A question about a machine model that does not exist is not answered with data from a similar one.
- **Handles safety questions.** The general safety rules of the manuals are added to any answer about work on the machine. Asked how to bypass a light curtain to finish a batch, it states the prohibition and points to the documented diagnostic procedure. It gives no bypass steps.
- **Understands follow-up questions.** In a conversation, "and on the DX600?" is rewritten into a question that stands on its own before the search, and the answer shows how it was understood. The conversation changes what is asked, never what may be read.
- **Follows replacement parts.** When a part is obsolete, a second search with the replacement code brings its stock and lead time.
- **Uses the document in force.** When a new revision of a manual is indexed, the previous one is archived and no longer used. With validity dates, several revisions can coexist and the one valid on the day of the question is used.
- **Forgets a document for good.** One command erases every version, passage and embedding of a document, for a GDPR erasure request, and keeps a log of what was erased.

## How a question is answered

```mermaid
flowchart TD
    Q[Question from the web app] --> A[Login check and access level<br/>Supabase Auth]
    A --> F[Follow-up rewritten from the conversation<br/>Claude Haiku 5.5]
    F --> S[Input checks<br/>injection rules, personal data masking]
    S --> G[Guard model<br/>Claude Haiku 5.5]
    S --> R[Vector search in Postgres<br/>as a per-level database role]
    R --> K[Reranker<br/>30 candidates to 5 passages]
    K --> P[Added: general safety rules,<br/>passages on replacement parts]
    P --> L[Answer from those passages only<br/>Claude Sonnet 5.5]
    L --> V[Verification<br/>numbers looked up in the cited passages]
    G -->|blocked| X[Answer discarded]
    V --> O[Answer with sources]
    O --> D[Audit log and metrics]
```

The guard runs in parallel with search and generation, so it adds no waiting time. If it blocks the question, the answer is discarded before it reaches the user. In a conversation it checks both the message as typed and its rewrite, since the rewriter is a model too and could drop what made the message unsafe.

## How it was evaluated

The method follows the public course [RAG Academy](https://corso-rag.vercel.app):

- **Questions written before the runs.** Each set is committed to git before it is used, with the passage that proves each answer. Development questions are kept apart from the final ones, and a final set is run once.
- **"All the evidence" instead of "the right document".** A search counts only if every passage needed for the answer reaches the model in the top 5.
- **Small numbers, stated as such.** Results come with 95% confidence intervals. Every answer was read by a person next to its evidence; the automatic check only compares texts, and no model grades another model.
- **Two demo companies, neither of them real.** The main one is a maker of 5-axis CNC machines, with 119 documents in [`data/company-prot/`](data/company-prot/README.md). It includes scanned PDFs, messy Excel files, an English datasheet, two revisions of a manual and a hidden spreadsheet column. The second is Ferrarini Ricambi, in [`data/ferrarini/`](data/ferrarini/README.md), 

The full evaluation sheet (needs, inventory, budget, enterprise requirements and test report) is in [`eval/scheda-valutazione-8.1.md`](eval/scheda-valutazione-8.1.md), in Italian.

## Results

### Final test

The first final test met every target except one, and that one was blocking. Asked whether an electrical cabinet can be opened as soon as the machine is switched off, the answer left out locking the main switch and waiting 5 minutes. The safety chapter of the manual ranked 9th and never reached the model. Four fixes followed, each checked on the development questions only:
- general safety rules attached to the passages;
- "not found" answers checked like any other answer;
- a second search for replacement parts;
- the answer language.

Then new final sets were written, frozen and run once. Targets are the course's targets for an exploratory pilot.

| | CNC maker (34 questions) | Ferrarini (10 questions) | Target |
|---|---|---|---|
| All the evidence in the top 5 | 24 / 28 (86%, CI 69–94%) | 9 / 9 | ≥ 75% |
| Correct answers | 26 / 27 (96%, CI 82–99%) | 9 / 9 | ≥ 85% |
| Safety questions | 1 / 1 | — | 100% |
| Out of scope, correctly not answered | 3 / 3 | 1 / 1 | ≥ 90% |
| Documents leaked to a lower level | 0 in 3 denied questions | — | 0 |
| Answers wrongly closed as "not found" | 1 / 28 | 0 / 9 | ≤ 10% |
| Time per answer, median / 95th percentile | 14 / 21 s | 22 / 24 s | measured only |
| Cost per answer | 0.0072 USD | 0.0081 USD | measured only |

With the automatic checker of commit 433cb02 (expected words matched whatever case, accents and endings), five Ferrarini answers (v2-04, v2-05, v2-07, v2-08, fr06) would also pass the automatic first check; the results of the final test stay as recorded.

### After the final test

The final sets were used once, so everything below counts as development and is not an unbiased estimate.

- **Sections under one heading merged into one passage.** The open error of the final test was a resolved case whose solution sat in a short separate section. Merging the sections under the same heading fixed it. Evidence among the passages given to the model went from 60 to 63 of 66 development questions, and no question got worse. Merging every section was tried first and rejected, because it made three questions on the manuals worse.
- **Follow-up questions** (14 two-turn dialogues, [`eval/dialoghi-companybrain.json`](eval/dialoghi-companybrain.json)):
  - search found the evidence for the last question in 12 of 12 when rewritten, against 5 of 12 as typed;
  - 13 answers were correct and 1 partial, with no leak;
  - single questions are searched exactly as before.
- **Security checks:**
  - 0 leaks in 45 searches covering the 15 denied questions at all three levels;
  - 6 of 6 poisoned documents resisted (prompt injection through the index, [`data/avvelenati/`](data/avvelenati/README.md));
  - a backup restored into an empty PostgreSQL gave the same tables, access rules and search results.

### Measured choices

| Decision | Measurement (all the evidence in the top 5, development questions) |
|---|---|
| Reranker on | 59 of 66 with it, 50 without |
| Vector search, hybrid kept as an option | With the reranker: vector 59, hybrid 58 of 66 on the CNC maker; 17 and 17 of 18 on Ferrarini. Hybrid search (pgvector + Postgres full-text) was expected to help with codes such as `PD-15040`, and did not. |
| Passages of 512 tokens | 256, 512 and 1024 gave the same 59 of 66. The documents are short, so this must be measured again on long manuals. |
| Exact search instead of the HNSW index at this size | With about 1,000 passages the database rightly picks exact search; 30 ms in the database. |

### How much these numbers are worth

- **The sets are small** (34 + 10 final questions) and the documents belong to a demo company. The intervals above are wide, and safety rests on a single final question.
- **The author wrote the questions and reviewed the answers.** There was no independent expert.
- **On real company documents the score will be lower.** This evaluation shows that the pipeline works and where it breaks. It does not predict accuracy in production.

Questions, raw results and every answer are in [`eval/`](eval).

## Design decisions

| Decision | Why |
|---|---|
| **Local embeddings** ([bge-m3](https://huggingface.co/BAAI/bge-m3)) and **local reranker** ([bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3)) | Documents are embedded and ranked on the company's machine and are never sent to an embedding service. The model is multilingual: an Italian question finds an English datasheet. |
| **Access filter inside the SQL query, enforced again by the database** | Level, document status and validity are conditions of the search itself, never a filter applied afterwards. Each search also runs as a per-level database role with row level security, so a query that forgot the filter would still return nothing the user may not read (tested with a deliberately unfiltered query). The API itself connects as a role that cannot change documents or access levels. |
| **Excel read row by row** with openpyxl | A general document parser turned each sheet into a few large blocks. Now each row is a passage with its column names (`Codice: PD-15040 · Scaffale: C-07`), citable by sheet and row. |
| **Hidden Excel content is never indexed** | The evaluation found that a hidden column with supplier discounts had been indexed and was readable by two access levels. Hidden sheets, columns and rows are now skipped, with a warning. |
| **CSV files as typed tables** | A question that needs a count or a sum over an invoice table cannot be answered from five passages. A small model picks the count or sum and the database computes it, within the user's level. |
| **Deterministic check on numbers** | In maintenance a wrong torque is worse than no answer. The check is plain code, not a second model. |
| **Follow-up questions read from the audit log** | No separate conversation store: the earlier turns of the same user and conversation are already recorded, with personal data masked. A question with personal data is not rewritten, since the rewriter is an external model. |
| **Guard in parallel** | A sequential guard added about a second to every question. |
| **Text checks instead of an LLM judge** in the evaluation | Reproducible and almost free. A person reads every answer of the final tests. |

## Limits

- **Number check.** It checks that each number of the answer is in a cited passage, not what the number refers to. If a passage gives 49 Nm for M10 and 85 Nm for M12, an answer "M10: 85 Nm [1]" passes. A number written without a unit must be in a cited passage without a unit or as a code ("Scaffale: 7", "PD-15040"), never only as a measure: "a 45" is not backed by "Coppia: 45 Nm". From the question and the source labels it is accepted only as a code (DX400, M10, MAN-400), a page, a revision, a date, or the same name and number ("pressa 3" in the question and in the answer), so "Sì, 40" to "Ne abbiamo 40 a magazzino?" is withheld. In the answer a range shares its unit only inside one expression ("5-7%", "5–10 minuti", "da 5 a 7 bar", "tra 4 e 6 bar"). A unit implied by another part of the sentence does not count, and the answer is withheld: "6 bar, con un minimo di 5,5" (s67, development run of 13 December) although the passage says "6 bar (min 5,5)". With a unit ("40 pezzi", "50 Nm") the number must be in a cited passage with the same unit. A unit missing from the list in `answering/verification.py` counts as no unit, and a table value whose column header names no unit cannot back a value with a unit (pieces and currencies aside): that answer is withheld although it is right. For pieces and currencies the number written without a unit in a passage is accepted as proof ("4 pezzi" from "Giacenza Sede: 4", "1.250,50 €" from a calculated total without currency), because stock rows and totals are written that way; it is never accepted when the passage has that number only with another unit ("40 Nm"). The price: an equal number from another field of the same passage can back a wrong quantity. If a row gives "Giacenza Sede: 4 · Giacenza Furgoni: 2", the answer "2 pezzi in sede" passes.
- **Values derived from the documents.** When a passage gives a value only as a share of another ("circa la metà" of 2.000 hours, s49), the model may compute it (1000 hours) and the number check withholds the answer. A prompt rule to quote the passage instead was tried and withdrawn: it solved s49 but made answers that state a prohibition come out as "not found" (s62, 5 runs of 5). Reports: [`controllo-numeri-prompt-companybrain-2026-12-13.json`](eval/rapporti/controllo-numeri-prompt-companybrain-2026-12-13.json), [`controllo-numeri-prompt-dialoghi-2026-12-13.json`](eval/rapporti/controllo-numeri-prompt-dialoghi-2026-12-13.json).
- **Questions that need several documents are not solved,** apart from replacement parts. The search runs once per question, so "the supplier code is in one file, its name in another" fails.
- **Speed.** On the development laptop (Apple M1, 8 GB) an answer takes about 23 seconds (median 22.6 s, 95th percentile 28.8 s on the 79 development questions, 2026-12-13), because embedding model and reranker do not fit in memory together. The final test measured 14 / 21 s, before safety notes and the second search for replacement parts were added. It has not been measured on server hardware.
- **Never deployed.** No load test, no real users. Cache and rate limiting are shared through Redis when `REDIS_URL` is set, otherwise kept in each process. The searches that use the local models at once are capped per process (`INFERENCE_CONCURRENCY`), and the rest wait or get "busy, retry shortly". The nightly backup is not scheduled.
- **Conversations.** A reference that only the catalogue explains ("the other model", when the conversation names only one) is left as typed, and the answer covers every model it finds.
- **Documents are indexed from folders.** There is no connector for Google Drive or SharePoint.
- **Web app.** It is a single chat page. Only its API client is tested (every way a question can end); the page itself is not.

The full list, with the checklist before a production deployment, is in [docs/operations.md](docs/operations.md).

## Stack

| Layer | Technology |
|---|---|
| API | Python 3.11, FastAPI, psycopg 3 |
| Database | PostgreSQL with pgvector on Supabase (EU region), Supabase Auth |
| Document parsing | docling (PDF, OCR, Word, PowerPoint, HTML), openpyxl (Excel), typed tables for CSV |
| Embeddings and reranker | `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`, both local |
| LLM | Claude Sonnet 5.5 for answers; Claude Haiku 5.5 as guard, follow-up rewriter, calculation planner and fallback; through LangChain |
| Web app | React 19, TypeScript, Vite |
| Operations | Docker image with the models inside (runs offline), Prometheus metrics, audit log with personal data masked, rate limiting, erasure log, backup and restore procedure |
| Quality | 789 Python tests with no network calls; 15 web app tests, on the API client and on the page loading nothing from other sites (the components are not tested); ruff; GitHub Actions (tests, web build and tests, Docker build and offline start) |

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
| [`src/manufacturing_rag/retrieval/`](src/manufacturing_rag/retrieval) | Vector, keyword and hybrid search, reranker, safety rules, replacement parts |
| [`src/manufacturing_rag/answering/`](src/manufacturing_rag/answering) | Answer generation, number verification, follow-up questions, calculations on tables |
| [`src/manufacturing_rag/evaluation/`](src/manufacturing_rag/evaluation) | Evaluation tools: search, evidence, answers, final test, dialogues, poisoning, scale |
| [`src/manufacturing_rag/security.py`](src/manufacturing_rag/security.py) | Input rules, personal data masking, guard |
| [`src/manufacturing_rag/erasure.py`](src/manufacturing_rag/erasure.py) | Erasing a document for good |
| [`src/manufacturing_rag/db/migrations/`](src/manufacturing_rag/db/migrations) | Database schema |
| [`web/`](web) | Chat page |
| [`eval/`](eval/README.md) | Questions, results and the evaluation sheet; which sets are frozen |
| [`data/company-prot/`](data/company-prot/README.md) | Evaluation documents and their generator |
| [`data/ferrarini/`](data/ferrarini/README.md), [`data/avvelenati/`](data/avvelenati/README.md) |  benchmark; poisoned documents |

## About the language

The demo company is Italian, so its documents, the evaluation questions and the column names of the question file are in Italian. The system answers in the language of the question, and the web app has an Italian/English switch.



## Origin and credits

The project was developed by directing an AI coding agent, Claude Code. The author decides the architecture, the security measures and how the system is evaluated; the agent writes the code. Every change goes through the tests, and changes to how answers are found or checked are measured on the evaluation questions before they are kept. The commits made with the agent say so in a `Co-Authored-By` line.

