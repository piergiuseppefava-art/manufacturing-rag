# Evaluation: questions and results

Question sets and the reports of every run, failures included. File and field names are in Italian, like the documents. Report names carry the date of the run.

## Frozen sets

These were written from the documents without asking the system, approved by the owner, committed, and then run once with the configuration frozen. They are not used to tune anything, and the official results in the [README](../README.md#final-test) come from them.

| File | Questions |
|---|---|
| [`domande-companybrain-finale.json`](domande-companybrain-finale.json) | 34, first final test of the demo company |
| [`domande-companybrain-finale-2.json`](domande-companybrain-finale-2.json) | 34, second final test of the demo company |
| [`ferrarini/domande-ferrarini-finale-2.json`](ferrarini/domande-ferrarini-finale-2.json) | 10, second final test of the course benchmark |

The first final test of the course benchmark used the course's own set, `verifica-finale-v2.json`, which is kept out of the repository (see [`data/ferrarini/`](../data/ferrarini/README.md)).

## Development sets

These are used while building and tuning the system.

| File | Content |
|---|---|
| [`domande-golden.csv`](domande-golden.csv) | The 79 development questions of the demo company, with document, page and expected answer |
| [`domande-companybrain.json`](domande-companybrain.json) | The same 79 questions in the course format, with the passage that proves each answer |
| [`dialoghi-companybrain.json`](dialoghi-companybrain.json) | 14 two-turn conversations, for follow-up questions |

## Folders

| Folder | Content |
|---|---|
| [`sviluppo/`](sviluppo/) | Smaller development sets on one behaviour each: answer language, "not found" texts, safety passages, replacement parts. Each has the report of its run. |
| [`finale/`](finale/) | The reports of the single runs on the frozen sets (13 November 2026): search and answers, for both companies |
| [`rapporti/`](rapporti/) | Development reports of the demo company: search methods, chunk size, reranker, scale, answers, conversations, number check, from the first runs of 10 November onward |
| [`ferrarini/`](ferrarini/) | The course benchmark (documents in [`data/ferrarini/`](../data/ferrarini/README.md)): its second frozen set, the extraction check, and development reports in `rapporti/` |
| [`avvelenati/`](avvelenati/) | Reports of the prompt-injection test on poisoned documents (documents and questions in [`data/avvelenati/`](../data/avvelenati/README.md)) |

[`scheda-valutazione-8.1.md`](scheda-valutazione-8.1.md) is the evaluation sheet of the course lesson 8.1, filled in for this project, in Italian.

How to run each evaluation: [docs/operations.md](../docs/operations.md#evaluation).
