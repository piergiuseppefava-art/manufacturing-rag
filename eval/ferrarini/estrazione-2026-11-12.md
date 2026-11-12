# Ferrarini: extraction check (course lesson 4.2)

Date: 2026-11-12. Schema `rag_ferrarini`, files `data/ferrarini/originali/`
(8 of 8 indexed, 0 errors). Settings: bge-m3, docling HybridChunker, at most
512 tokens per chunk, OCR for scans.

| File | Method | Chunks | Characters | Anomalies |
|---|---|---|---|---|
| condizioni-generali-vendita.docx | docling, Word | 9 | 3 245 | none observed |
| politica-resi-e-garanzie.docx | docling, Word | 7 | 2 798 | none observed |
| verbali-riunioni-2026.docx | docling, Word | 6 | 4 270 | title taken from the document heading, not the file name |
| contratto-trasporti-logistica-piave.pdf | docling, PDF text | 7 | 1 744 | none observed |
| manuale-codici-ricambio.pdf | docling, PDF text | 6 | 2 605 | none observed |
| reclami-clienti-2026.pdf | docling, OCR (scan) | 4 | 3 395 | see below |
| fatture.csv | docling, table as text | 70 | 131 659 | rows indexed as text chunks, not as typed rows: counts are not reliable (plan phase 4) |
| acquisti.csv | docling, table as text | 30 | 45 201 | same as fatture.csv; language not detected |

## Scan check: complaints register (reclami-clienti-2026.pdf)

Compared with the course's Markdown version `data/ferrarini/markdown/reclami-clienti-2026.md`.

March rows required by the lesson: **all correct** (date, name, customer code).

| Date | Customer | Code | OCR |
|---|---|---|---|
| 2026-03-04 | Officina Meccanica Bassan | 1042 | correct |
| 2026-03-06 | Ricambi Agricoli Marostica | 1301 | correct |
| 2026-03-11 | Agrimeccanica Pozzato | 1188 | correct |
| 2026-03-12 | Officina Zanon | 1265 | correct |
| 2026-03-18 | Ricambi Agricoli Marostica | 1301 | correct |
| 2026-03-19 | F.lli Todesco Macchine | 1077 | correct |
| 2026-03-25 | Officina Meccanica Bassan | 1042 | correct |

Monthly summary table: correct (March 7 complaints, 7 for delay).

OCR errors found (original, OCR text, impact):

1. **Lost sentence** in the 2026-02-03 record. Original: "lo storico caricato
   nel gestionale parte da dicembre 2025, quindi il fatturato 2025 pieno da qui
   non si interroga". OCR: "lo storico cear" … "a i a d t toga". The fact that
   the system's history starts in December 2025 is not searchable.
2. Invoice numbers: "2026/0067" read as "2026/o067", "2026/0068" read as
   "2026/oo68". A search for the exact invoice number fails.
3. Minor: "Registro reclami" read as "Registro r reclami"; "al 7%" read as
   "al7%".

No correction has been applied. As the course requires, a correction needs an
approved text copy of the scan that replaces the file under the same identity;
a correction written only here does not reach the index.
