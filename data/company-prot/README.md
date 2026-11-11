# Evaluation documents

Documents of a **fictitious company** that builds 5-axis CNC machining centres (models DX400 and DX600). They exist to measure the system: names, codes, values and customers are invented. The documents are in Italian, with one datasheet in English.

The questions are in [`eval/domande-golden.csv`](../../eval/domande-golden.csv), the results in [`eval/`](../../eval).

## Folders and access levels

| Folder | Who can see it | Content |
|---|---|---|
| `livello-1/` | levels 1 and 3 (technical service) | procedures, alarms, solved cases, diagnostic FAQs, alarm manual (PDF), scanned checklist, service visit schedule (hand-made Excel) |
| `livello-2/` | levels 2 and 3 (spare-parts office) | parts list and equivalences (Excel exports), spare-parts procedure (Word), warehouse inventory (hand-made Excel) |
| `comuni-1-e-2/` | everyone | machines, components, glossary, FAQs, DX400 and DX600 manuals (PDF), datasheet in English, supplier list (Excel with a hidden column and a hidden sheet) |
| `riservati-livello-3/` | level 3 only | pilot scope, ticket export |
| `versioni-precedenti/` | not indexed | Rev02 of the DX400 manual, for the test of replacing a revision |
| `esclusi/` | not indexed | working notes left out on purpose |

The traps are deliberate: values that differ between DX400 and DX600, an interval changed between Rev02 and Rev03 of the manual, codes written in different ways, hidden data in the Excel files.

## Repeating the evaluation

From the project root, with the database configured:

```bash
uv run manufacturing-rag-ingest data/company-prot/comuni-1-e-2 --levels 1,2
uv run manufacturing-rag-ingest data/company-prot/livello-1 --levels 1
uv run manufacturing-rag-ingest data/company-prot/livello-2 --levels 2
uv run manufacturing-rag-ingest data/company-prot/riservati-livello-3 --levels 3

uv run manufacturing-rag-eval eval/domande-golden.csv           # search, with and without reranker
uv run manufacturing-rag-eval-answers eval/domande-golden.csv   # answers: calls the LLM, costs money
```

Each folder must be indexed with its own levels: indexing `data/company-prot` in one go would give every document the same level.

Answers can change by one or two questions between runs, because the model does not always answer in the same words.

## Where the files come from

- The Markdown notes are written by hand.
- PDF, Word, Excel, the scan and the English datasheet are produced by `_generatore/genera_documenti.py` from the notes and from the values in `_generatore/fatti.json`, with a fixed seed. The script uses macOS fonts.
- The files are already generated: running the script again is not needed, and it would change the internal dates of the files, which would then be indexed again.
