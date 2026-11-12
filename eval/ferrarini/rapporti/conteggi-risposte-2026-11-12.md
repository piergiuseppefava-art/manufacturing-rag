# Ferrarini: counts in answers (course lessons 4.3-4.4)

Date: 2026-11-12. Schema `rag_ferrarini`, level 3, full answer path
(`RagService.ask`: guard, search without reranker, calculation planner, answer).
Planner `claude-haiku-5-5` (effort low), answers `claude-sonnet-5-5`.
Expected values are computed directly on the tables (`calculate`), or come
from the course.

| Question | Expected | Planner request | Answer | Outcome |
|---|---|---|---|---|
| q19 Quanti clienti hanno ordinato nel trimestre marzo-maggio? | 54 (course) | count_distinct codice_cliente, 2026-03-01 to 2026-06-01 | 54, on 277 rows | correct |
| q20 Di quanto sono calati i fornitori rispetto al trimestre precedente? | 60 -> 54, -10% (course) | two periods, current one first | first run: "da 60 a 54, variazione dell'11,1%" | **wrong**, fixed (see below) |
| same, after the fix | 60 -> 54, -10% | same | "da 60 a 54 ... differenza di -6, variazione del -10%" | correct |
| Quanti clienti abbiamo avuto ad aprile? (no year) | 50 | 2026-04-01 to 2026-05-01 | 50, on 89 rows, period stated | correct |
| Qual è l'imponibile totale fatturato da marzo a maggio 2026? | 221,781 (course) | sum imponibile | 221.781 | correct |
| Quanto dura la garanzia sui ricambi meccanici? | 24 months, no calculation | none | 24 months, cites the returns policy | correct |
| How many distinct suppliers did we buy from in March 2026? | 49 | count_distinct codice_fornitore, March 2026 | 49, in English | correct |

## The error found and fixed

The planner asked for the current period first and the previous one second.
The program compared the results in that order, so the source said
"from 54 to 60, +11.1%", and the answer reported a drop from 60 to 54 with a
change of 11.1%. Results of the same measure are now compared in time order,
earlier period first, whatever order the model asks in (unit test
`test_change_goes_from_earlier_to_later_whatever_the_order_asked`).

## Notes

- The answers describe what was counted ("valori distinti di codice_cliente")
  and the period, as the course asks (lesson 1.3).
- Cost: one extra Haiku call per question, only when the user can read at
  least one table. CompanyBrain has no tables: no extra call.
