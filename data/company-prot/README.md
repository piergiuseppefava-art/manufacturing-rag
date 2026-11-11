# Documenti di valutazione

Documenti di un'**azienda inventata** che costruisce centri di lavoro CNC a 5 assi (modelli DX400 e DX600). Servono a misurare il sistema: nomi, codici, valori e clienti sono di fantasia.

Le domande sono in [`eval/domande-golden.csv`](../../eval/domande-golden.csv), i risultati in [`eval/`](../../eval).

## Cartelle e livelli di accesso

| Cartella | Chi la vede | Contenuto |
|---|---|---|
| `livello-1/` | livelli 1 e 3 (Service tecnico) | procedure, allarmi, casi risolti, FAQ diagnostiche, manuale allarmi (PDF), checklist scansionata, pianificazione interventi (Excel fatto a mano) |
| `livello-2/` | livelli 2 e 3 (Ufficio ricambi) | distinta ricambi ed equivalenze (export Excel), procedura ricambi (Word), inventario di magazzino (Excel fatto a mano) |
| `comuni-1-e-2/` | tutti | macchine, componenti, glossario, FAQ, manuali DX400 e DX600 (PDF), scheda tecnica in inglese, listino fornitori (Excel con una colonna e un foglio nascosti) |
| `riservati-livello-3/` | solo livello 3 | perimetro del pilot, export dei ticket |
| `versioni-precedenti/` | non indicizzata | Rev02 del manuale DX400, per la prova di sostituzione di una revisione |
| `esclusi/` | non indicizzata | note di servizio lasciate fuori di proposito |

Le trappole sono volute: valori diversi tra DX400 e DX600, un intervallo cambiato tra Rev02 e Rev03 del manuale, codici scritti in modi diversi, dati nascosti negli Excel.

## Rifare la valutazione

Dalla cartella principale del progetto, con il database configurato:

```bash
uv run manufacturing-rag-ingest data/company-prot/comuni-1-e-2 --levels 1,2
uv run manufacturing-rag-ingest data/company-prot/livello-1 --levels 1
uv run manufacturing-rag-ingest data/company-prot/livello-2 --levels 2
uv run manufacturing-rag-ingest data/company-prot/riservati-livello-3 --levels 3

uv run manufacturing-rag-eval eval/domande-golden.csv           # ricerca, con e senza reranker
uv run manufacturing-rag-eval-answers eval/domande-golden.csv   # risposte: chiama l'LLM, costa
```

Ogni cartella va indicizzata con i suoi livelli: indicizzare `data/company-prot` in un colpo solo darebbe a tutti i documenti lo stesso livello.

Le risposte possono cambiare di una o due domande tra un'esecuzione e l'altra, perché il modello non risponde sempre con le stesse parole.

## Da dove vengono i file

- Le note Markdown sono scritte a mano.
- PDF, Word, Excel, la scansione e la scheda in inglese sono prodotti da `_generatore/genera_documenti.py` a partire dalle note e dai valori in `_generatore/fatti.json`, con un seme fisso. Lo script usa i font di macOS.
- I file sono già generati: rilanciare lo script non serve, e cambierebbe le date interne dei file, che verrebbero indicizzati di nuovo.
