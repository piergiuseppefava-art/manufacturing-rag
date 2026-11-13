# Ferrarini Ricambi: the course benchmark

Ferrarini Ricambi Srl is the fictitious spare-parts distributor of the course
[RAG Academy](https://corso-rag.vercel.app). Its documents and questions are
used here as a second benchmark, next to the main evaluation company in
`data/company-prot/`. Because the documents and questions are the same as
the course's, results can be compared with the reference numbers the course
publishes.

The files are copied unchanged from the course kits (downloaded 2026-11-12):

| Folder / file | Source | Content |
|---|---|---|
| `originali/` | `/corpus/ferrarini-drive.zip` | The 8 original files: 3 Word, 2 PDF, 1 scanned PDF (complaints register, read with OCR), 2 CSV tables (`fatture.csv`, `acquisti.csv`) |
| `markdown/` | `/corpus/rag-kit.zip`, `documenti/` | The same 6 documents as Markdown, used in the course's first lessons |
| `domande-verifica.json` | `/corpus/rag-kit.zip` | 33 questions with expected answers and the passage that proves each one: 20 `sviluppo` (to tune the system), 10 `verifica` (regression), 3 `fuori_portata` (no answer in the documents) |

`originali/_validita.csv` is ours, not the course's: the validity periods
written in the documents themselves (the sales conditions in force from
1 January 2026, the transport contract from 1 March 2026). The contract
renews tacitly, so it has no certain end.

The course's frozen final set `verifica-finale-v2.json` is kept out of the
repository and is not opened until the final test, as the course requires.

The documents live in their own database schema, so they never mix with the
company documents:

```bash
DB_SCHEMA=rag_ferrarini uv run manufacturing-rag-migrate
DB_SCHEMA=rag_ferrarini uv run manufacturing-rag-ingest data/ferrarini/originali --levels 3
```

The course has no access levels for Ferrarini: every file is readable by
level 3 only. Access control is evaluated on the main company.
