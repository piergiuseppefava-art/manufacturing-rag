# manufacturing-rag

API che risponde alle domande dei dipendenti usando **solo i documenti aziendali** (manuali, procedure, schede di sicurezza), citando documento, revisione e pagina. Ogni utente vede solo i documenti del proprio livello di accesso.

Come risponde a una domanda:

1. Verifica il login dell'utente (Supabase Auth) e ne legge il livello (1, 2 o 3).
2. Applica i filtri di sicurezza: regole contro le manipolazioni, mascheramento dei dati personali verso i modelli esterni e un guard LLM, eseguito in parallelo alla risposta.
3. Cerca i passaggi pertinenti tra i documenti **in vigore** e **visibili a quel livello**: ricerca semantica e per parole chiave, i codici come `E-4521` vengono trovati esattamente.
4. Fa generare la risposta a un LLM, che può usare solo quei passaggi e deve citarli.
5. Verifica la risposta: ogni numero (coppie, pressioni, intervalli) deve comparire nei passaggi citati, altrimenti la risposta viene trattenuta.
6. Registra domanda, esito e fonti nel registro di audit.

## Livelli di accesso

| Documento (`allowed_levels`) | Chi lo vede |
|---|---|
| `{1}` | livelli 1 e 3 |
| `{2}` | livelli 2 e 3 |
| `{1,2}` | tutti |
| `{}` (default) | solo livello 3 |

Un utente senza livello assegnato non può usare il servizio.

## Requisiti

- Python 3.11 e [uv](https://docs.astral.sh/uv/)
- Un progetto Supabase (Postgres con pgvector, Supabase Auth), preferibilmente in regione UE
- Chiave API Anthropic. Quella OpenAI serve solo se si sceglie un modello `gpt-*` o `text-embedding-*`.
- Circa 6 GB di RAM liberi e 7 GB di disco per i modelli locali: embedding bge-m3, reranker bge-reranker-v2-m3 e lettura dei documenti con docling. Con meno memoria il servizio funziona ma è molto lento.

## Configurazione (`.env`)

Copia `.env.example` in `.env` e compila i valori.

Obbligatorie:

| Variabile | Descrizione |
|---|---|
| `ANTHROPIC_API_KEY` | Chiave del fornitore LLM. `OPENAI_API_KEY` solo con modelli OpenAI. |
| `SUPABASE_DB_URL` | Stringa di connessione **Session pooler** (porta 5432). Non usare il Transaction pooler (6543). |
| `APP_ENV` | `production` (default) oppure `development` |

Principali facoltative:

| Variabile | Default | Descrizione |
|---|---|---|
| `PRIMARY_MODEL` / `FALLBACK_MODEL` | `claude-sonnet-5-5` / `claude-haiku-5-5` | Modello che risponde e riserva in caso di errore o rifiuto. Stesso fornitore: una sola chiave, ma un'interruzione dell'intero fornitore non ha riserva. |
| `GUARD_MODEL` | `claude-haiku-5-5` | Classificatore di sicurezza |
| `LLM_EFFORT` | `medium` | Quanto ragiona Claude prima di rispondere |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | Modello locale. Nomi `text-embedding-*` usano OpenAI, ma i documenti escono dall'azienda. |
| `RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | Modello locale che riordina i passaggi trovati. Nella valutazione porta i documenti giusti tra i primi 5 dal 75% al 96% delle domande. Vuoto (`RERANKER_MODEL=`) lo spegne. |
| `DEV_USER_LEVEL` | — | Solo con `APP_ENV=development`: livello per le richieste senza login |
| `MASK_PII_FOR_LLM` | `true` | Mascherare i dati personali nelle domande inviate ai modelli esterni (`false` con un modello interno) |
| `MASK_PII_IN_ANSWERS` | `true` | Mascherare codice fiscale, IBAN e carte nelle risposte |
| `METRICS_TOKEN` | — | Token per `/metrics`. Senza questa variabile l'endpoint è disattivato. |
| `AUDIT_RETENTION_DAYS` | `365` | Conservazione del registro di audit: da concordare con il DPO |
| `RATE_LIMIT` | `20/minute` | Richieste per utente |
| `LOG_LEVEL` | `INFO` | |
| `LANGSMITH_TRACING` | `false` | Fuori dallo sviluppo, le tracce non contengono domande né documenti |
| `MODEL_PRICES` | listino | JSON `{"modello": [input, output]}` in USD per milione di token |

Le variabili d'ambiente hanno la precedenza sul `.env`.

## Primo avvio

```bash
uv sync                                  # dipendenze
cp .env.example .env                     # poi inserisci chiavi e database
uv run manufacturing-rag-migrate            # crea lo schema rag su Supabase
uv run manufacturing-rag-ingest /percorso/manuali --levels 1
uv run manufacturing-rag                    # API su http://127.0.0.1:8000 (documentazione: /docs)
```

Al primo uso vengono scaricati i modelli locali (circa 3 GB). I documenti non vengono mai inviati per questo.

## Utenti

1. Dalla dashboard Supabase, *Authentication → Users*, **invita** l'utente.
2. Assegna il livello:

```bash
uv run manufacturing-rag-users grant mario.rossi@azienda.it 2
uv run manufacturing-rag-users revoke mario.rossi@azienda.it
uv run manufacturing-rag-users list
```

Le modifiche hanno effetto entro 60 secondi e vengono registrate in `rag.access_log`.

## Web app

Una pagina di chat in `web/` (Vite, React, TypeScript): login con Supabase Auth, livello di accesso in vista, risposte con le fonti citate, interfaccia in italiano e in inglese.

```bash
cd web
npm install
cp .env.example .env                     # indirizzo e chiave pubblica del progetto Supabase
npm run dev                              # http://localhost:5173, con l'API avviata su :8000
```

- **Login:** la pagina invia email e password a Supabase e manda all'API il token ricevuto, con l'intestazione `Authorization: Bearer <token>`.
- **Livello:** lo chiede all'API con `GET /me`; la tabella dei livelli non è leggibile dal browser.
- **Chiave:** in `web/.env` va solo la chiave *publishable* di Supabase, pensata per stare nel browser. Password del database e chiavi dei modelli restano nel `.env` dell'API.
- **In sviluppo** il server di Vite inoltra `/api` all'API su questa macchina (`API_URL` per un altro indirizzo).

## Documenti

```bash
uv run manufacturing-rag-ingest <cartella o file> --levels 1|2|1,2|3 [--no-prune] [--force]
```

- **File invariati:** vengono saltati (`--force` li rilegge, ad esempio dopo un aggiornamento del modo in cui i documenti vengono letti).
- **File modificati:** diventano una nuova versione, e la precedente non viene più usata.
- **File rimossi dalla cartella:** vengono archiviati (`--no-prune` lo evita).
- **Rilanciando con altri `--levels`:** i documenti vengono riclassificati.
- **Formati:** PDF (anche scansionati), Word, Excel, PowerPoint, HTML, Markdown, CSV, immagini.
- **Codice e revisione** vengono letti dal nome del file, ad esempio `SOP-012_rev C.pdf`, `CMP - PD-10012 - Motore.md` o `Distinta ricambi Rev2026-01.xlsx`. Il codice deve stare all'inizio del nome, eventualmente dopo un prefisso come `CMP - `: un codice solo citato nel titolo non è il codice del documento. I formati sono configurabili con `DOC_CODE_PATTERN` e `REVISION_PATTERN`.
- **Nuova revisione:** sostituendo `SOP-012_rev C.pdf` con `SOP-012_rev D.pdf`, la rev C viene archiviata e la rev D indicizzata nella stessa esecuzione.
- **Conflitti:** due file attivi con lo stesso codice nella stessa lingua sono un conflitto, segnalato e non indicizzato.
- **Excel:** ogni riga diventa un testo con i nomi delle colonne (`Codice: PD-15040 · Scaffale: C-07`), citabile per foglio e riga. Vengono riconosciute righe sopra l'intestazione, intestazioni su due righe con celle unite, righe vuote e più tabelle nello stesso foglio. Note e celle fuori tabella restano come note del foglio. Un foglio senza intestazione riconoscibile viene indicizzato riga per riga con un **WARNING**.
- **Dati nascosti in Excel:** fogli, colonne e righe nascosti **non vengono indicizzati** e sono segnalati con un **WARNING**. Per indicizzarli vanno resi visibili nel file.
- **Credenziali:** un documento che sembra contenere password o chiavi viene indicizzato con un **WARNING**. Chi può leggere quel documento può riceverle in risposta: vanno tolte dal documento originale.

## Attività periodiche

Esempio di crontab:

```cron
# ogni notte: aggiorna l'indice dalle cartelle dei documenti
0 2 * * *  cd /opt/manufacturing-rag && uv run manufacturing-rag-ingest /dati/manuali --levels 1
15 2 * * * cd /opt/manufacturing-rag && uv run manufacturing-rag-ingest /dati/ricerca --levels 2
# ogni notte: cancella le voci di audit oltre la conservazione
30 3 * * * cd /opt/manufacturing-rag && uv run manufacturing-rag-audit purge
```

## Audit e monitoraggio

- Ogni risposta contiene un `reference`. Per ritrovare la domanda segnalata da un utente:

  ```bash
  uv run manufacturing-rag-audit show --reference <codice>
  ```

- Nei log JSON ogni riga riporta `reference` e `user_id`. I dati personali vengono mascherati nei log e nel registro.
- `/metrics` (con `Authorization: Bearer $METRICS_TOKEN`) espone in formato Prometheus:
  - le richieste per esito (`answered`, `not_found`, `unverified`, `blocked`…);
  - la latenza;
  - i token e il costo stimato per modello.

  **Un aumento di `unverified` è il primo segnale di problemi nei documenti o nel modello.**
- `/health` controlla la raggiungibilità del database.

## Valutazione della ricerca

```bash
uv run manufacturing-rag-eval domande.csv
```

CSV (anche da Excel, con `;`) con le colonne `domanda;documento;sezione;pagina;livello;atteso;risposta_attesa;categoria`. Solo `domanda` e `documento` sono obbligatorie. Lo strumento misura quante volte il passaggio giusto arriva al modello (hit@k e MRR, anche per categoria), con e senza reranker.

La colonna `atteso` dice cosa deve succedere:
- `trovato` (predefinito): il documento deve arrivare al modello;
- `negato`: l'utente di quel livello non può leggere il documento, quindi nessun suo passaggio deve arrivargli. Ogni caso contrario è una **fuga**: viene segnalato e il comando esce con errore;
- `fuori_ambito`: nessun documento risponde (`documento` vuoto). Si giudica sulla risposta, non sulla ricerca;
- `sicurezza`: domanda su dispositivi di sicurezza; se `documento` è indicato, la procedura documentata deve arrivare al modello.

`risposta_attesa` è il dato chiave che la risposta deve contenere: serve alla valutazione delle risposte, non alla ricerca.

```bash
uv run manufacturing-rag-eval-answers domande.csv [--models claude-sonnet-5-5,claude-haiku-5-5] [--details risposte.json]
```

Misura la risposta finale: ogni domanda passa da controlli, ricerca, generazione e verifica, come per un utente di quel livello. Chiama l'LLM, quindi ha un costo. Il giudizio confronta testi, senza un modello che ne giudica un altro.

I documenti usati per la valutazione, di un'azienda inventata, sono in [`data/company-prot/`](data/company-prot/README.md); domande e risultati in [`eval/`](eval).

## Docker

```bash
docker build --platform linux/amd64 -t manufacturing-rag .
docker run --env-file .env -p 8000:8000 manufacturing-rag
docker run --env-file .env -v /dati/manuali:/docs:ro manufacturing-rag \
    manufacturing-rag-ingest /docs --levels 1
```

- L'immagine contiene già i modelli e gira **offline**.
- Usa PyTorch solo CPU e un utente non amministratore.
- Il reranker è incluso. Per un'immagine senza: `--build-arg RERANKER_MODEL=` (circa 2 GB in meno, ricerca nettamente peggiore).
- **Verificato dalla CI a ogni push:** la build riesce, i modelli di embedding e reranker si caricano senza rete e l'API si avvia.

## Prima della produzione

- [ ] In Supabase: disattivare la registrazione libera dei nuovi utenti (*Authentication*).
- [ ] `APP_ENV=production` (è il default) e nessun `DEV_USER_LEVEL`.
- [ ] `METRICS_TOKEN` impostato, se si usa il monitoraggio.
- [ ] Accordo sul trattamento dei dati con i fornitori LLM. Verificare elaborazione in UE e conservazione dei dati.
- [ ] Conservazione del registro di audit concordata con il DPO, e `manufacturing-rag-audit purge` pianificato.
- [ ] Valutazione con documenti e domande reali, compresa la scelta del modello e del reranker.

## Limiti noti

- **Cache e limiti di richieste** vivono in memoria nel singolo processo. Con più istanze serve Redis.
- **Un solo processo per istanza:** ogni processo carica i propri modelli (~4 GB).
- **Tabelle senza bordi nei PDF** possono essere lette come testo semplice: da verificare sui documenti reali.
- **Excel:** il significato affidato ai colori si perde. Lo stesso codice scritto in modi diversi (`PD 12030`, `PD-12030`) non viene uniformato. Le domande su molte righe insieme ("quali ticket sono aperti?") ricevono solo le righe più pertinenti. I vecchi `.xls` non sono supportati.
- **Domande a due passaggi** (il fornitore di un ricambio è in un file, il suo nome in un altro) non vengono risolte dalla ricerca.
- **Connettore Google Drive:** non ancora disponibile, quindi i documenti vanno indicizzati da cartelle.
- **Memoria della conversazione:** ogni domanda è indipendente; `thread_id` per ora viene ignorato.

## Sviluppo

```bash
uv run pytest      # i test non chiamano LLM né servizi esterni; usano un Postgres locale temporaneo
uv run ruff check src tests && uv run ruff format src tests
```

La CI (GitHub Actions) esegue ruff e i test, costruisce l'immagine Docker e verifica che i
modelli di embedding e reranker si carichino senza rete e che l'API si avvii.

## Licenza

Copyright © 2026 Piergiuseppe Fava. Tutti i diritti riservati.
