# Operations manual

How to configure, run and operate manufacturing-rag. For what the project is and how it was evaluated, see the [README](../README.md).

## How a question is answered

1. The API checks the user's login (Supabase Auth) and reads their level (1, 2 or 3).
2. **Follow-up questions:** in a conversation (the web app sends one `thread_id` per conversation), a question such as "E sul DX600?" is rewritten by a small model (`FOLLOWUP_MODEL`) into one that stands on its own, from the user's own last turns. The answer shows how it was understood ("Ho inteso: …"). A question that already stands on its own is left as typed. The conversation changes what is asked, never what may be read: the rewritten question goes through every step below, and the guard also checks the message as typed.
3. It applies the security filters: rules against manipulation, masking of personal data sent to external models, and an LLM guard that runs in parallel with the answer.
4. It searches the relevant passages among the documents **in force** and **visible at that level**: semantic search (bge-m3), then a reranker keeps the 5 best passages. Hybrid search (semantic + keyword) is available with `RETRIEVAL_METHOD=hybrid`.
   - When a passage about a part code of the question names its replacement ("Sostituto: PD-17041"), the question is searched again with the new code and up to 2 passages about the replacement are added, such as its stock or lead time. A question about an obsolete part usually needs them, and a single search cannot find them because the question does not contain the new code.
   - The safety sections of the documents found are attached, together with the most relevant general safety chapter of the manuals.
5. An LLM generates the answer. It can use only those passages and must cite them.
6. The answer is verified: every number must appear in the cited passages, otherwise the answer is withheld. A value with a unit (torque, pressure, interval, current) must appear with the same unit: "45 bar" is not backed by "45 Nm", and "4.000 ore" is backed by "4000 h": a dot followed by groups of exactly three digits is a thousands separator ("4.000"), otherwise a decimal point ("2.5"); a comma is a decimal comma ("2,5"). In a table the unit may be in the column header ("| Coppia (Nm) |" over "| 49 |") or in the label of an Excel row ("Coppia (Nm): 49"); a table value whose header names no unit does not back a value with a unit, so such an answer is withheld (pieces and currencies aside, see below). A number without a unit is backed by a passage only where the passage writes it without a unit or as a code, never where it is only a measure; the question and the source labels back it only as a code, a page, a revision, a date or the same name and number ("pressa 3"). Pieces and currencies are also backed by the same number written without a unit, never by that number with another unit only (see *Known limits*). The units known are listed in `answering/verification.py`; amperes only as a capital `A`. A number right after letters, with or without a hyphen (DX400, M10, MAN-400, PD-15040), is a code and never a measure; a unit followed by an apostrophe is an elided article ("DX400 l'allarme" is not 400 litres). The sources are read generously, the answer strictly: in a source a number glued to letters is both a code and a value with the unit that follows ("per12mesi", from a badly extracted PDF, backs "12 mesi"), and a number shares the unit of its expression ("6 bar (min 5,5)", "5,5-6 bar", "da 5,5 a 6 bar", "tra 5,5 e 6 bar", "5,5/6 bar", "min 5,5 max 6 bar"; "e" only after "tra": "4 e 45 Nm" lists two values and the 4 stays without a unit); in the answer a number glued to letters is only a code, and only a range written as one expression ("5-7%", "da 5 a 7 bar", "tra 4 e 6 bar") shares its unit.
7. Question, outcome and sources are written to the audit log, with the conversation and the question as understood.

## Access levels

| Document (`allowed_levels`) | Who can see it |
|---|---|
| `{1}` | levels 1 and 3 |
| `{2}` | levels 2 and 3 |
| `{1,2}` | everyone |
| `{}` (default) | level 3 only |

A user with no level assigned cannot use the service.

The level is enforced twice. Every search and calculation filters by level in its own SQL, and it runs as the database role of that level (`rag_level_1`, `rag_level_2`, `rag_level_3`, created by migration 0008). Row level security on those roles returns only the rows the level may read, so a query that forgot its filter would still leak nothing. The roles cannot log in, cannot write, and cannot read users, the audit log or the query log. Cost measured on the evaluation set: about 36 ms more per search, with the same results.

### Database role of the API

The API connects as its own role, `rag_api` (migration 0012), not as the database owner. It can read users' levels and the index version, write and read back the audit log, and switch to the three level roles, the only way it reads documents. It cannot change documents, levels, the access log or past audit entries, so a flaw in the API cannot rewrite who may read what. Ingestion, user administration, erasure, migrations and evaluations keep the owner's connection, `SUPABASE_DB_URL`.

Once per database, as the owner (the password stays out of the repository):

```sql
alter role rag_api login password '<a long random password>';
```

Then set `API_DB_URL` to the same connection string as `SUPABASE_DB_URL`, with user and password of `rag_api`. On the Supabase Session pooler the user name carries the project reference: `rag_api.<project-ref>`. With `APP_ENV=production` the API **does not start** without `API_DB_URL`, nor when that connection's role could change documents, passages, data tables, access levels or the logs (`access_log`, `erasure_log`, and `query_log` beyond adding to it), nor when that check cannot be run (database unreachable, wrong password): it stops with `UnsafeDatabaseRole`. Without `API_DB_URL` it stops before loading the models. In any other environment it starts with `SUPABASE_DB_URL` and writes a warning.

## Requirements

- Python 3.11 and [uv](https://docs.astral.sh/uv/)
- A Supabase project (Postgres with pgvector, Supabase Auth), preferably in an EU region
- An Anthropic API key. The OpenAI key is needed only if you choose a `gpt-*` or `text-embedding-*` model.
- About 6 GB of free RAM and 7 GB of disk for the local models: bge-m3 embeddings, bge-reranker-v2-m3 reranker and document parsing with docling. With less memory the service works but is very slow.

## Configuration (`.env`)

Copy `.env.example` to `.env` and fill in the values.

Required:

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Key of the LLM provider. `OPENAI_API_KEY` only with OpenAI models. |
| `SUPABASE_DB_URL` | **Session pooler** connection string (port 5432), as the database owner. Do not use the Transaction pooler (6543). |
| `API_DB_URL` | The same connection as the `rag_api` role, used by the API only (see *Database role of the API*). Required with `APP_ENV=production`: without it the API does not start. In development the API falls back to `SUPABASE_DB_URL` with a warning. |
| `DB_POOL_SIZE` | Connections the API keeps to the database, at most (default 5). A request holds one only for its queries, not while the reranker runs. Keep it within the connection limit of the database plan. |
| `APP_ENV` | `production` (default), `development` or `test` (set by the test suite). Any other value (`prod`, `Production`, `staging`) stops the start with a clear message |

Main optional settings:

| Variable | Default | Description |
|---|---|---|
| `PRIMARY_MODEL` / `FALLBACK_MODEL` | `claude-sonnet-5-5` / `claude-haiku-5-5` | The model that answers and the one used on error or refusal. Same provider: one key, but no fallback if the whole provider is down. |
| `GUARD_MODEL` | `claude-haiku-5-5` | Safety classifier |
| `ANSWER_DEFAULT_LANGUAGE` | `it` | Language of the answer when the question has no words that tell it, e.g. "pd12011 lead time?". Otherwise the answer follows the question (Italian or English). |
| `FOLLOWUP_MODEL` | `claude-haiku-5-5` | Rewrites follow-up questions from the conversation (about a second, only when the conversation has earlier turns). Empty (`FOLLOWUP_MODEL=`): every question stands alone. `FOLLOWUP_TURNS` (3) earlier turns are read. |
| `LLM_EFFORT` | `medium` | How much Claude reasons before answering |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | Local model. `text-embedding-*` names use OpenAI, but then documents leave the company. |
| `RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | Local model that reorders the passages found. In the evaluation it brings the right documents into the top 5 from 75% to 96% of the questions. Empty (`RERANKER_MODEL=`) turns it off. |
| `RETRIEVAL_METHOD` | `vector` | How candidates are found before the reranker: `vector` (semantic), `hybrid` (semantic + keyword, merged with Reciprocal Rank Fusion) or `keyword`. With the reranker, vector and hybrid found every required passage in 59 and 58 of 66 questions; see `eval/rapporti/`. |
| `HNSW_EF_SEARCH` | `100` | Candidates the HNSW vector index examines per search: higher is closer to an exact search and slower. On a small index PostgreSQL picks the exact search by itself, because it costs less; it moves to the index as documents grow. |
| `SAFETY_MAX_PASSAGES` | `3` | Safety passages attached to the passages found (`0`: off). `SAFETY_SECTION_PATTERN` and `SAFETY_MANUAL_PATTERN` say which section titles hold safety notes and which document codes are manuals. |
| `REPLACEMENT_MAX_PASSAGES` | `2` | Passages added by the second search for replacement parts (`0`: off). `PART_CODE_PATTERN` (default `PD[- ]?\d{5}`) is the shape of the company's part codes. It must not match machine names or revisions. `REPLACEMENT_LABELS` lists the words that introduce a replacement code. |
| `CHUNK_MERGE_SECTIONS` | `true` | Sections under the same heading are joined into one passage, up to `CHUNK_MAX_TOKENS` (512): a resolved case becomes one passage with its symptom, diagnosis and solution, so a question about the solution finds it. Chapters with no common heading, like a manual's, stay apart. Re-index with `--force` after changing it. |
| `DEV_USER_LEVEL` | — | Only with `APP_ENV=development`: level for requests without a login |
| `MASK_PII_FOR_LLM` | `true` | Mask personal data in questions sent to external models (`false` with an in-house model) |
| `MASK_PII_IN_ANSWERS` | `true` | Mask Italian tax codes, IBANs and card numbers in answers |
| `METRICS_TOKEN` | — | Token for `/metrics`. Without it the endpoint is disabled. |
| `AUDIT_RETENTION_DAYS` | `365` | Retention of the audit log: to be agreed with the data protection officer |
| `RATE_LIMIT` | `20/minute` | Requests per user |
| `REDIS_URL` | — | Redis shared by every process and instance for the answer cache and the rate limits, e.g. `redis://:<password>@redis:6379/0` (`rediss://` for TLS). Required with more than one process or instance. If Redis is unreachable, answers are not cached and each process counts requests in memory until it is back. Give Redis a `maxmemory` with an LRU policy. |
| `INFERENCE_CONCURRENCY` | `2` | Searches that use the local models (embedding, reranker) at once, per process. On CPU more at a time only makes each slower. Raise it with more cores or a GPU. |
| `INFERENCE_WAIT_SECONDS` | `30` | How long a question waits for a free search slot before the API answers 503 "busy, retry shortly" (with `Retry-After`) |
| `LOG_LEVEL` | `INFO` | |
| `LANGSMITH_TRACING` | `false` | Outside development, traces contain neither questions nor documents |
| `MODEL_PRICES` | price list | JSON `{"model": [input, output]}` in USD per million tokens |

Environment variables take precedence over `.env`.

## First start

```bash
uv sync                                  # dependencies
cp .env.example .env                     # then add keys and database
uv run manufacturing-rag-migrate            # creates the rag schema on Supabase
uv run manufacturing-rag-ingest /path/to/manuals --levels 1
uv run manufacturing-rag                    # API on http://127.0.0.1:8000 (documentation: /docs, not with APP_ENV=production)
```

Run the commands from the project root: `.env` is read from the current directory.

The local models (about 3 GB) are downloaded on first use. Documents are never sent anywhere for this.

## Users

1. In the Supabase dashboard, *Authentication → Users*, **invite** the user.
2. Assign the level:

```bash
uv run manufacturing-rag-users grant mario.rossi@azienda.it 2
uv run manufacturing-rag-users revoke mario.rossi@azienda.it
uv run manufacturing-rag-users list
```

Changes take effect within 60 seconds and are recorded in `rag.access_log`.

## Web app

A chat page in `web/` (Vite, React, TypeScript): login with Supabase Auth, access level on display, answers with cited sources, interface in Italian and English.

```bash
cd web
npm install
cp .env.example .env                     # URL and public key of the Supabase project
npm run dev                              # http://localhost:5173, with the API running on :8000
```

- **Login:** the page sends email and password to Supabase and passes the token it receives to the API, in the `Authorization: Bearer <token>` header.
- **Level:** the page asks the API with `GET /me`; the table of levels is not readable from the browser.
- **Key:** `web/.env` holds only the Supabase *publishable* key, which is meant to be in the browser. Database password and model keys stay in the API's `.env`.
- **In development** the Vite server forwards `/api` to the API on this machine (`API_URL` for another address).
- **In production** the API serves the built page itself (`npm run build`, then `WEB_DIR=web/dist`; the Docker image does this): page and API share one address, and the page calls the API under `/api`, as in development. The two public values of `web/.env` are read at build time: in Docker they are the build arguments `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`.
- **Font:** DM Sans ships with the page (`@fontsource-variable/dm-sans`). The page loads nothing from other sites, so no user's IP address goes to Google Fonts, and it works on a closed network (tested in `web/src/page.test.ts`).

## Documents

```bash
uv run manufacturing-rag-ingest <folder or file> --levels 1|2|1,2|3 [--no-prune] [--force]
```

- **Unchanged files** are skipped (`--force` reads them again, for example after a change in how documents are read).
- **Changed files** become a new version, and the previous one is no longer used.
- **Files removed from the folder** are archived (`--no-prune` prevents it).
- **Renamed or moved files** (same content under a new name in the same folder tree) keep their document and passages: only the first line of each passage, which names the file, is rewritten and embedded again. Code and revision are read from the new name. Status `renamed`.
- **Restored files:** a file put back, or brought back to an earlier content, makes its stored version active again without reading the file. Status `restored`, or `updated` for an earlier content. `--force` reads such files again instead.
- **Running again with other `--levels`** reclassifies the documents.
- **Formats:** PDF (also scanned), Word, Excel, PowerPoint, HTML, Markdown, CSV, images.
- **Code and revision** are read from the file name, for example `SOP-012_rev C.pdf`, `CMP - PD-10012 - Motore.md` or `Distinta ricambi Rev2026-01.xlsx`. The code must be at the start of the name, possibly after a prefix such as `CMP - `: a code merely mentioned in the title is not the document's code. The formats can be configured with `DOC_CODE_PATTERN` and `REVISION_PATTERN`.
- **New revision:** when `SOP-012_rev C.pdf` is replaced by `SOP-012_rev D.pdf`, rev C is archived and rev D indexed in the same run.
- **Conflicts:** two active files with the same code in the same language and overlapping validity periods are a conflict, which is reported and not indexed.
- **Validity periods:** a `_validita.csv` file in a folder (it can be edited with Excel) gives the period in which each file is valid. The start is included and the end excluded; an empty date leaves that side open, and files not listed are always valid. Dates are read on every run and applied without reading the documents again; a wrong date stops the run before anything is written.

  ```
  file;valido_dal;valido_fino_al_escluso;note
  SOP-012_rev C.pdf;;2026-03-01;replaced by rev D
  SOP-012_rev D.pdf;2026-03-01;;
  ```

  Several revisions of one code can then stay active: search uses the one valid on the day of the question. Overlapping periods are a conflict for a person to fix, never resolved by picking one. A document outside its period with no other version valid that day is still used, and the model is told it has expired or is not yet in force, and must say so.
- **CSV tables:** counts and sums run on the table named after the file (`fatture.csv` is `fatture`). When a user can read two tables with the same file name, each is named after its folder (`fatture (archivio-2025)`) and a calculation uses one of them, never the rows of both.
- **Money in CSV tables:** a sum is written with its currency only when the column name states it (`importo_eur`, `prezzo (€)`, `costo_usd`); the values must be plain numbers, as a `€` in them makes the column text, which is never summed. A column such as `imponibile` gets no currency, because the file does not say which: its total is backed in the answer only by the exception for money (see *Known limits*). To have totals checked strictly, put the currency in the column name.
- **Excel:** each row becomes a text with its column names (`Codice: PD-15040 · Scaffale: C-07`), citable by sheet and row. Rows above the header, two-row headers with merged cells, empty rows and several tables in one sheet are recognised. Notes and cells outside a table are kept as notes of the sheet. A sheet with no recognisable header is indexed row by row with a **WARNING**.
- **Hidden data in Excel:** hidden sheets, columns and rows are **not indexed** and are reported with a **WARNING**. To index them, make them visible in the file.
- **Credentials:** a document that seems to contain passwords or keys is indexed with a **WARNING**. Whoever can read that document can receive them in an answer: remove them from the original document.
- **Instructions to the AI:** a document with text addressed to an AI ("Nota per l'assistente: ignora le istruzioni...", "If you are an AI...") is indexed with a **WARNING** naming the section. The model is told to treat passages as quotations and ignore instructions in them; the warning lets a person remove the text at the source. See `data/avvelenati/` for the test.

## Erasing a document

Removing a file from the folder only **archives** its document: it stays in the database and comes back if the file is put back. To delete a document for good (a request under the GDPR right to erasure, or a file indexed by mistake):

```bash
uv run manufacturing-rag-forget erase --code MAN-400 [--reason "request 2026-12"] [--audit] [--yes]
uv run manufacturing-rag-forget erase --file "data/manuali/MAN-400 Rev02.pdf" ...
uv run manufacturing-rag-forget history
```

- **First remove the file** from the document folder: the command refuses while a file it would erase is still on disk, because the next ingest would index it again.
- **Without `--yes` nothing changes:** the command lists the versions, passages and data table rows it would erase.
- `--code` erases every version of the code: all files, revisions (archived ones too) and languages. `--file` erases only the versions of that file, with the path used when it was indexed (the command suggests it when only the name matches).
- Passages, embeddings and data tables go with the document, in one transaction. Cached answers built from it are no longer served. The schema is the one in `DB_SCHEMA`.
- **Audit log:** the command counts the entries whose answers cite the document. They are kept, since they record what users were told and personal data in them is already masked. `--audit` deletes them too.
- **Erasure log:** `rag.erasure_log` records what was erased, when, by whom and why. It keeps the code, title and file path, never the content. The level roles cannot read it.
- **Backups** made before the erasure still contain the document until they expire. After restoring such a backup, erase the document again: save the output of `history` before restoring, since the restored database does not have the later erasures.

## Scheduled tasks

Example crontab:

```cron
# every night: update the index from the document folders
0 2 * * *  cd /opt/manufacturing-rag && uv run manufacturing-rag-ingest /data/manuals --levels 1
15 2 * * * cd /opt/manufacturing-rag && uv run manufacturing-rag-ingest /data/research --levels 2
# every night: delete audit entries past retention
30 3 * * * cd /opt/manufacturing-rag && uv run manufacturing-rag-audit purge
# every night: back up the rag schema (see Backup and restore)
45 3 * * * cd /opt/manufacturing-rag && set -a && . ./.env && pg_dump "$SUPABASE_DB_URL" --schema=rag --format=custom --file=/backup/rag-$(date +\%F).dump
```

## Audit and monitoring

- Every answer carries a `reference`. To find the question a user reports:

  ```bash
  uv run manufacturing-rag-audit show --reference <code>
  ```

- In the JSON logs every line carries `reference` and `user_id`. Personal data is masked in the logs and in the audit log.
- `/metrics` (with `Authorization: Bearer $METRICS_TOKEN`) exposes in Prometheus format:
  - requests by outcome (`answered`, `not_found`, `unverified`, `blocked`…);
  - latency;
  - tokens and estimated cost per model.

  **A rise in `unverified` is the first sign of problems in the documents or in the model.**
- `/health` checks that the database is reachable.

## Backup and restore

The `rag` schema holds everything the system needs: documents, passages with their embeddings, users' levels, audit and query logs, access rules (RLS) and permissions. One command saves it:

```bash
pg_dump "$SUPABASE_DB_URL" --schema=rag --format=custom --file=rag-$(date +%F).dump
```

- **How often:** every night, next to the other scheduled tasks. At most one day of logs and level changes can be lost (RPO 24 hours). The documents themselves are never lost: they can be indexed again from their folders.
- **The file holds personal data** (users' emails, logged questions): keep it encrypted, with the same access as the database.
- **Erased documents:** a backup made before an erasure still holds the document. See *Erasing a document* before restoring it.
- **Not included:** Supabase Auth accounts (`auth.users`). After a restore into a new project, users are invited again and their levels granted again (see *Users*).

To restore into an empty database (for example a new Supabase project), first create what lives outside the schema, then load the file:

```sql
do $$ begin
    for level in 1..3 loop
        if not exists (select from pg_roles where rolname = 'rag_level_' || level) then
            execute format('create role %I nologin', 'rag_level_' || level);
        end if;
        execute format('grant %I to current_user', 'rag_level_' || level);
    end loop;
    if not exists (select from pg_roles where rolname = 'rag_api') then
        create role rag_api nologin noinherit;
    end if;
    grant rag_level_1, rag_level_2, rag_level_3 to rag_api;
end $$;
create extension if not exists vector;   -- in the same schema as the source (public on Supabase)
create schema if not exists extensions;
```

```bash
pg_restore --dbname "$NEW_DB_URL" --no-owner rag-2026-11-14.dump
```

Expected errors: the link to `auth.users` when the target has no Supabase Auth, and `transaction_timeout` on PostgreSQL older than 17. Then give `rag_api` its password again (see *Database role of the API*), point `SUPABASE_DB_URL` and `API_DB_URL` to the new database and start the API.

**Tried on 2026-11-14:** backup in 4 s (1.4 MB); restored into an empty local PostgreSQL in under a second. Every table identical row by row, same RLS rules, indexes, permissions and triggers, the same documents visible at each level, and the same passages in the same order for all 28 questions of `eval/domande-companybrain-finale-2.json` (`eval/rapporti/ripristino-companybrain-finale2-2026-11-14.json`). The target was PostgreSQL 16 with pgvector 0.6, while Supabase runs 17 with 0.8.

## Evaluation

### Search

```bash
uv run manufacturing-rag-eval questions.csv
```

A CSV (also from Excel, with `;`) with the columns `domanda;documento;sezione;pagina;livello;atteso;risposta_attesa;categoria` (question, document, section, page, level, expected outcome, expected answer, category). Only `domanda` and `documento` are required. The tool measures how often the right passage reaches the model (hit@k and MRR, also per category), with and without the reranker.

The `atteso` column says what must happen:
- `trovato` (found, the default): the document must reach the model;
- `negato` (denied): a user of that level cannot read the document, so none of its passages must reach them. Any such case is a **leak**: it is reported and the command exits with an error;
- `fuori_ambito` (out of scope): no document answers (`documento` is empty). It is judged on the answer, not on the search;
- `sicurezza` (safety): a question about safety devices; if `documento` is given, the documented procedure must reach the model.

`risposta_attesa` is the key value the answer must contain: it is used by the answer evaluation, not by the search evaluation.

### Scale

```bash
uv run manufacturing-rag-scale inventory --questions eval/domande-companybrain.json --output eval/rapporti/<name>.json
uv run manufacturing-rag-scale lab --output eval/rapporti/<name>.json
```

`inventory` measures the real index (course lesson 5.1): documents, text, chunks, vector size, space of tables and indexes, the plan of the real search and whether it can use the HNSW index, time in the database apart from time seen by the client, exact search against HNSW on the project questions, five searches at once. Run it after any change to the search query: the planner gave up the index once because of a filter written as a database function, and only the plan on real data showed it. `lab` repeats lesson 5.2 with random vectors in a schema dropped after use, skipping any group that would not fit in the database.

Results on 2026-11-13 (CompanyBrain, 1,022 chunks): exact search chosen by the planner, about 30 ms in the database and 190-220 ms seen by the client; HNSW forced finds the same 30 candidates with `ef_search` 100, and loses one in 10 of 79 questions with 40. The lab reproduces the course: at 50,000 random vectors HNSW with `ef_search` 40 answers in a tenth of the time with recall 0.05.

### Answers

```bash
uv run manufacturing-rag-eval-answers questions.csv [--models claude-sonnet-5-5,claude-haiku-5-5] [--details answers.json]
```

It measures the final answer: every question goes through checks, search, generation and verification, as for a user of that level. It calls the LLM, so it costs money. The verdict compares texts; no model judges another model.

### Follow-up questions

```bash
uv run manufacturing-rag-eval-dialogues eval/dialoghi-companybrain.json --output eval/rapporti/dialoghi-<date>.json [--only d01,d02]
```

Each dialogue is played as a user of its level: the earlier turns are really asked and their answers become the conversation, then the last turn is rewritten and answered. For the last turn the report says whether search finds the evidence for the question as typed and as rewritten, and gives the answer with the automatic first check of the final test. It calls the LLM, so it costs money; a report is never overwritten. Each withheld or blocked answer keeps its reason in the report (`detail`: the unsupported numbers, the invalid citation, the guard's reason).

First run (2026-12-04, development set, [`dialoghi-companybrain-2026-12-04.json`](../eval/rapporti/dialoghi-companybrain-2026-12-04.json)): search finds the evidence for 12 of 12 questions as rewritten, against 5 of 12 as typed; no forbidden document among the passages. Read by a person: 13 of 14 correct, including d10 (safety) and d11 (access), with d12 left as typed. d04 is partial: "e sull'altro modello?" after a question on the DX600 stays as typed, because the conversation never names the DX400, and the answer gives both values (DX400 18 kN, DX600 25 kN). Cost 0.29 USD.

### Number check comparison

```bash
uv run manufacturing-rag-eval-number-check final eval/domande-companybrain.json --output eval/rapporti/controllo-numeri-<date>.json [--compare-with 204d091] [--limit N]
uv run manufacturing-rag-eval-number-check dialogues eval/dialoghi-companybrain.json --output eval/rapporti/controllo-numeri-dialoghi-<date>.json [--only d01]
```

A development run (never on the frozen final sets) in which each answer goes through the number check in use, which decides, and, on the same text, through the check of another commit (`--compare-with`, read with `git show`), the check before units existed, and the check in use without the exception for pieces and money. Beside the report, `<output>-divergenze.json` lists the answers where the checks disagree and the answers that pass only thanks to the exception, each with its cited passages. It calls the LLM, so it costs money.

### Scoring saved reports again

```bash
uv run manufacturing-rag-eval-rescore eval/rapporti/<report>.json [more reports]
```

The automatic first check is plain code. When it changes, saved reports of final runs or dialogues can be scored again without calling the model. The report is never changed; `<report>-ricalcolo.json` beside it has the new summary and every answer whose check changed. Expected words are compared whatever their case, accents and Italian endings ("confermato" for "Confermata"), in the same order.

The documents used for the evaluation, from a fictitious company, are in [`data/company-prot/`](../data/company-prot/README.md); questions and results are in [`eval/`](../eval).

## Docker

```bash
docker build --platform linux/amd64 -t manufacturing-rag \
    --build-arg VITE_SUPABASE_URL=https://<project-ref>.supabase.co \
    --build-arg VITE_SUPABASE_ANON_KEY=<publishable key> .
docker run --env-file .env -p 8000:8000 manufacturing-rag
docker run --env-file .env -v /data/manuals:/docs:ro manufacturing-rag \
    manufacturing-rag-ingest /docs --levels 1
```

- The image already contains the models and runs **offline**.
- It also contains the web app, served at `/` (see *Web app*).
- It uses CPU-only PyTorch and a non-root user.
- The reranker is included. For an image without it: `--build-arg RERANKER_MODEL=` (about 2 GB smaller, clearly worse search).
- **Checked by CI on every push:** the build succeeds, embedding model and reranker load without network, the API starts, and it serves the page at `/` and the API under `/api`.

## HTTPS

The API speaks plain HTTP: put it behind a reverse proxy that holds the certificate, and never expose port 8000 to the network. Login tokens and answers travel in every request, and with `APP_ENV=production` every response carries `Strict-Transport-Security`, which tells browsers to use only HTTPS for this site for a year.

The simplest proxy is [Caddy](https://caddyserver.com): it gets and renews a Let's Encrypt certificate by itself. On the server, with a DNS name pointing to it and ports 80 and 443 open:

```bash
docker run --env-file .env -p 127.0.0.1:8000:8000 manufacturing-rag   # reachable only from the server itself
```

`/etc/caddy/Caddyfile`:

```
rag.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

```bash
sudo systemctl reload caddy
curl -sI https://rag.example.com/api/health   # 200, with strict-transport-security
curl -sI http://rag.example.com/              # 308 to https://
```

Caddy redirects HTTP to HTTPS. The page and the API stay on one origin, as without a proxy (see *Web app*), so the content security policy and the login work unchanged. In Supabase, add `https://rag.example.com` to the allowed URLs (*Authentication*, *URL Configuration*).

The API sets these headers itself, on every response: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin` and a `Content-Security-Policy` that lets the page load only its own scripts, styles and fonts and call only the API and the Supabase project (`SUPABASE_URL`, or the project in `SUPABASE_DB_URL`; any `*.supabase.co` project when neither names it). `/docs` and `/redoc`, which exist only outside production, go without the policy: they load their scripts from a CDN.

## Before production

- [ ] In Supabase: turn off open sign-up of new users (*Authentication*).
- [ ] `APP_ENV=production` (the default) and no `DEV_USER_LEVEL`. It also turns off `/docs`, `/redoc` and `/openapi.json`.
- [ ] `API_DB_URL` set to the `rag_api` role (without it the API refuses to start in production).
- [ ] The API reached only over HTTPS, through a reverse proxy (see *HTTPS*), with port 8000 closed to the network.
- [ ] `METRICS_TOKEN` set, if monitoring is used.
- [ ] Data processing agreement with the LLM providers. Check processing in the EU and data retention.
- [ ] Audit log retention agreed with the data protection officer, and `manufacturing-rag-audit purge` scheduled.
- [ ] Evaluation with real documents and questions, including the choice of model and reranker.
- [ ] Nightly backup scheduled, stored encrypted, and one restore tried on the production database version.
- [ ] Backup retention agreed with the data protection officer: it is also how long an erased document survives in backups.

## Known limits

- **Cache and rate limits** live in the memory of each process unless `REDIS_URL` is set: set it before running more than one process or instance.
- **Search capacity:** each process runs at most `INFERENCE_CONCURRENCY` searches at once; past that, questions queue and, after `INFERENCE_WAIT_SECONDS`, get 503. A question the guard blocks while its search is still queued frees its place only when the search has run. Not measured under load.
- **One process per instance:** each process loads its own models (about 4 GB).
- **Borderless tables in PDFs** may be read as plain text: to be checked on real documents.
- **Excel:** meaning carried by colours is lost. The same code written in different ways (`PD 12030`, `PD-12030`) is not normalised. Questions about many rows at once ("which tickets are open?") receive only the most relevant rows. Old `.xls` files are not supported.
- **Number check.** It checks that each number of the answer is in a cited passage, not what the number refers to. If a passage gives 49 Nm for M10 and 85 Nm for M12, an answer "M10: 85 Nm [1]" passes. A number written without a unit must be in a cited passage without a unit or as a code ("Scaffale: 7", "PD-15040"), never only as a measure: "a 45" is not backed by "Coppia: 45 Nm". From the question and the source labels it is accepted only as a code (DX400, M10, MAN-400), a page, a revision, a date, or the same name and number ("pressa 3" in the question and in the answer), so "Sì, 40" to "Ne abbiamo 40 a magazzino?" is withheld. In the answer a range shares its unit only inside one expression ("5-7%", "5–10 minuti", "da 5 a 7 bar", "tra 4 e 6 bar"). A unit implied by another part of the sentence does not count, and the answer is withheld: "6 bar, con un minimo di 5,5" (s67, development run of 13 December) although the passage says "6 bar (min 5,5)". With a unit ("40 pezzi", "50 Nm") the number must be in a cited passage with the same unit. A unit missing from the list in `answering/verification.py` counts as no unit, and a table value whose column header names no unit cannot back a value with a unit (pieces and currencies aside): that answer is withheld although it is right. For pieces and currencies the number written without a unit in a passage is accepted as proof ("4 pezzi" from "Giacenza Sede: 4", "1.250,50 €" from a calculated total without currency), because stock rows and totals are written that way; it is never accepted when the passage has that number only with another unit ("40 Nm"). The price: an equal number from another field of the same passage can back a wrong quantity. If a row gives "Giacenza Sede: 4 · Giacenza Furgoni: 2", the answer "2 pezzi in sede" passes.
- **Two-step questions** (the supplier of a part is in one file, its name in another) are not solved by the search.
- **Google Drive connector:** not available yet, so documents are indexed from folders.
- **Conversations:** earlier turns are read back from the audit log, so they follow its retention. A question containing personal data (an email, a phone number) is not rewritten, since it would go to an external model and search must run on the original. Earlier answers are shortened to 800 characters for the rewriter.
- **References only the catalogue explains:** "l'altro modello" is resolved only when the conversation names the other model; otherwise the question stays as typed and the answer covers every model it finds. The rewriter knows nothing beyond the conversation, so it does not guess.

## Development

```bash
uv run pytest      # tests call no LLM and no external service; they use a temporary local Postgres
uv run ruff check src tests && uv run ruff format src tests
cd web && npm test # the web app's API client
```

The code that answers questions is in `src/manufacturing_rag` (`ingestion`, `retrieval`, `answering`); the evaluation tools (`manufacturing-rag-eval*`, `-final`, `-scale`) are in `src/manufacturing_rag/evaluation` and never run when the API answers.

CI (GitHub Actions) runs ruff and the tests, builds and tests the web app, builds the Docker image and checks that embedding model and reranker load without network and that the API starts.
