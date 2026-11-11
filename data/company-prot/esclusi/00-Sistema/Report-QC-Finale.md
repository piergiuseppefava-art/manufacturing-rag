---
tipo: sistema
stato: bozza
creato: 2026-07-25
---

# Report QC Finale — Audit Vault CompanyBrain-Demo

Audit di sola lettura, nessun file modificato. Perimetro: tutte le note del
vault escluse `00-Sistema/` e `00-Sistema/Template/` (113 note su 8
cartelle: 10-Macchine, 20-Componenti, 30-Procedure, 40-Allarmi,
50-Casi-Risolti, 60-FAQ, 90-Fonti, 99-Hub). Il file `CLAUDE.md` alla radice
è escluso in quanto istruzioni operative, non nota di contenuto del vault.

Verifiche eseguite programmaticamente (parsing frontmatter + estrazione
wikilink su tutti i 113 file, confronto con l'intero universo di 125 note
del vault incluso `00-Sistema/`), non a campione.

---

## 1. NAMING

**File controllati: 113 — Problemi trovati: 3**

Tutti i file rispettano lo schema `PREFISSO - ...` del proprio tipo
(MAC/CMP/PRO/ALL/CASO/FAQ/FONTE/HUB) e nessun file contiene i caratteri non
ammessi `/ \ : # ^ | [ ]`. L'unico problema riscontrato è il limite di
lunghezza (~80 caratteri, regola rigida in `01-Regole-Vault.md`):

| File | Cartella | Lunghezza | Nome corretto suggerito |
|---|---|---|---|
| `CASO - 2024 - Elettrovalvola pneumatica cambio utensile bloccata da impurità aria.md` | 50-Casi-Risolti | 81 car. | `CASO - 2024 - Elettrovalvola cambio utensile bloccata da impurità aria` |
| `CASO - 2025 - Mancata conferma serraggio utensile con lotto ricambio non originale.md` | 50-Casi-Risolti | 82 car. | `CASO - 2025 - Mancata conferma serraggio con lotto ricambio non originale` |
| `FAQ - Cosa significano le gravità bloccante degradante avviso negli allarmi CNC-GX.md` | 60-FAQ | 82 car. | `FAQ - Cosa significano le gravità degli allarmi CNC-GX` |

Nessun nome solo numerico, nessuna violazione di prefisso/tipo.

---

## 2. FRONTMATTER

**Note controllate: 113 — Problemi trovati: 0**

- Tutti i campi obbligatori per tipo (per`01-Regole-Vault.md`, blocco
  comune + campi aggiuntivi per tipo) sono presenti e non vuoti, ad
  eccezione di `verificato_da`/`verificato_il`, correttamente vuoti su
  tutte le 113 note.
- Il campo `tipo` corrisponde sempre alla cartella in cui la nota si trova
  (macchina→10-Macchine, componente→20-Componenti, ecc.).
- `stato: bozza` su tutte le 113 note, nessuna nota risulta
  `in-revisione` o `verificato`.
- Tutti i valori di `affidabilita`, `sottosistema`, `gravita`, `esito`,
  `attivita`, `competenza`, `lingua`, `riservatezza` rientrano nei
  vocabolari controllati (inclusi quelli documentati come commento nei
  blocchi frontmatter di `01-Regole-Vault.md`, non solo nella sezione
  "Vocabolari controllati").
- `obsoleto` è sempre booleano `true`/`false` (verificato a campione via
  grep, mai stringa).

**Nota informativa (non un errore)**: il campo `piattaforma` (usato su
tutte le 29 note Allarme + 2 Macchine, sempre `CNC-GX`, valore coerente)
non può essere formalmente validato contro un vocabolario controllato
perché `02-Glossario.md` riporta la sezione "Piattaforme CNC/PLC" come
`(da compilare)`. Il valore è comunque usato in modo perfettamente
coerente in tutto il vault.

---

## 3. LINK E COERENZA

### 3.1 Link rotti
**Wikilink estratti: 728 (univoci per nota, su tutto il vault) — Link rotti: 1**

| Nota di origine | Link rotto | Causa |
|---|---|---|
| `40-Allarmi/ALL - CNC-GX 4055 - Errore comunicazione bus di campo.md` | `[[CMP - PD-17010 - Modulo I/O bus di campo]]` | Il file reale si chiama `CMP - PD-17010 - Modulo IO bus di campo.md` (senza `/`, carattere non ammesso nei nomi file). Il wikilink e l'H1 della nota Componente usano invece "I/O" con la barra. È l'unico punto del vault che cita il target con la barra: tutti gli altri riferimenti a questo componente (nessuno, in realtà — nessun'altra nota lo cita) non sono coinvolti. |

Fix suggerito: cambiare il wikilink in `[[CMP - PD-17010 - Modulo IO bus di campo]]` (o, in alternativa, rinominare il file in coerenza con l'H1 — ma "I/O" resterebbe comunque un carattere non ammesso nel nome file per la regola vault).

### 3.2 Campo `fonte`
**Problemi trovati: 0** — tutte le note (tranne Fonti e Hub, che non hanno questo campo per template) hanno un campo `fonte` in formato wikilink che punta a una delle 5 note Fonte esistenti.

### 3.3 Minimo 2 wikilink in uscita
**Problemi trovati: 0** — tutte le note tranne Fonti e Hub hanno almeno 2 wikilink in uscita (verificato, non solo dichiarato).

### 3.4 Note orfane
**Problemi trovati: 0** — nessuna nota priva sia di link in entrata sia di link in uscita.

---

## 4. DUPLICATI

**Duplicati `codice_allarme`: 0** (29 codici allarme, tutti univoci)
**Duplicati `codice_erp`: 0** (29 codici componente, tutti univoci)

**Coppie di nomi molto simili (similarità ≥ 0.75): 26**, tutte esaminate
singolarmente. Nessuna è un doppione accidentale: si tratta sistematicamente
di varianti intenzionali dello stesso concetto, già linkate tra loro nel
corpo nota:

- **Equivalenze dichiarate** (campo `equivalenti` valorizzato in
  entrambe le note): `CMP - PD-10061`/`PD-10062` (pattino Y),
  `CMP - PD-11050`/`PD-11051` (pinza tavola), `CMP - PD-15040`/`PD-15041`
  (filtro idraulico), `CMP - PD-16010`/`PD-16011` (elettrovalvola cambio
  utensile)
- **Obsolescenza con sostituto** (campo `obsoleto` + rimando incrociato):
  `CMP - PD-12030`/`PD-12099` (cuscinetto mandrino), `CMP - PD-15070`/
  `PD-15099` (sensore livello olio), `CMP - PD-17040`/`PD-17041` (relè
  termico)
- **Varianti per modello macchina** (stesso componente/procedura/allarme,
  taglia diversa DX400 vs DX600): `CMP - PD-10012`/`PD-10013` (motore
  asse X), `CMP - PD-12010`/`PD-12011` (elettromandrino),
  `PRO - Sostituire cuscinetti anteriori mandrino - DX400`/`DX600`,
  `MAC - DX400`/`DX600`, `FONTE - Manuale - DX400`/`DX600`
- **Allarmi su assi/organi omologhi diversi** (X/Y/Z, B/C): coppie come
  `ALL - CNC-GX 1021/1034/1045` (assi lineari) e `ALL - CNC-GX 1501/1512`
  (assi rotativi) — stesso pattern di frase, soggetto diverso
- Restanti coppie (es. `PRO - Sostituire filtro aria compressa` vs
  `PRO - Sostituire filtro idraulico`): stesso verbo, oggetto diverso

Nessuna azione richiesta: non sono doppioni, sono il modo corretto in cui
il vault rappresenta equivalenze/obsolescenze/varianti per regola.

---

## 5. PLACEHOLDER RESIDUI

**Problemi trovati: 0** — nessun testo tra parentesi quadre singole del
tipo `[Nome Modello]`, `[Verbo] [Oggetto]`, `[Codice]`, `[Rev04]` ecc.
è rimasto non sostituito in nessuna delle 113 note (verificato con
pattern regex su tutto il corpo + frontmatter, escludendo i wikilink
`[[...]]`).

---

## 6. SEZIONI VUOTE NON DICHIARATE

**Sezioni vuote senza tag `#pilot/dubbio` né nota esplicita "da
completare"/"⚠️" nella stessa nota: 46, distribuite su 32 note.**

Tutte derivano dalla stessa causa: allarmi, procedure, componenti o casi
per cui non esiste (per scelta di scope) un componente/procedura/caso
collegato — la sezione è stata lasciata con un semplice `-` invece di un
segnale esplicito. Il contenuto è corretto nel merito (non manca
informazione), ma formalmente viola la regola "sezioni vuote vanno
dichiarate".

**40-Allarmi (18 note, sezioni "Componenti spesso coinvolti" /
"Procedure risolutive" / "Casi risolti collegati"):**
- `ALL - CNC-GX 1034 - Errore inseguimento asse Y`: Procedure risolutive, Casi risolti collegati
- `ALL - CNC-GX 1102 - Finecorsa software asse X raggiunto`: Componenti spesso coinvolti, Procedure risolutive, Casi risolti collegati
- `ALL - CNC-GX 1512 - Errore posizionamento asse B`: Casi risolti collegati
- `ALL - CNC-GX 1545 - Sovratemperatura motore asse rotativo`: Componenti spesso coinvolti, Procedure risolutive, Casi risolti collegati
- `ALL - CNC-GX 2010 - Sovracorrente motore mandrino`: Procedure risolutive
- `ALL - CNC-GX 3005 - Bassa pressione centralina idraulica`: Procedure risolutive, Casi risolti collegati
- `ALL - CNC-GX 3018 - Livello olio idraulico minimo`: Casi risolti collegati
- `ALL - CNC-GX 3535 - Perdita pressione circuito bloccaggio pallet`: Componenti spesso coinvolti, Procedure risolutive, Casi risolti collegati
- `ALL - CNC-GX 3540 - Mancata sigillatura pinza pneumatica cambio utensile`: Casi risolti collegati
- `ALL - CNC-GX 4012 - Mancanza fase alimentazione quadro`: Componenti spesso coinvolti
- `ALL - CNC-GX 4030 - Intervento termica motore asse`: Procedure risolutive, Casi risolti collegati
- `ALL - CNC-GX 4055 - Errore comunicazione bus di campo`: Procedure risolutive, Casi risolti collegati
- `ALL - CNC-GX 4090 - Batteria tampone encoder scarica`: Casi risolti collegati
- `ALL - CNC-GX 5001 - Errore checksum parametri macchina`: Componenti spesso coinvolti
- `ALL - CNC-GX 5023 - Timeout comunicazione PLC-CNC`: Componenti spesso coinvolti, Procedure risolutive
- `ALL - CNC-GX 5044 - Programma pezzo non valido`: Componenti spesso coinvolti, Procedure risolutive, Casi risolti collegati
- `ALL - CNC-GX 5067 - Emergenza attiva non resettabile`: Componenti spesso coinvolti
- `ALL - CNC-GX 5090 - Errore memoria ritentiva PLC`: Casi risolti collegati

**50-Casi-Risolti (6 note, sezioni "Componenti coinvolti" / "Procedura di riferimento"):**
- `CASO - 2023 - Bassa pressione aria compressa condivisa con altra macchina`: Componenti coinvolti
- `CASO - 2023 - Errore checksum parametri dopo blackout`: Componenti coinvolti
- `CASO - 2023 - Mancanza fase alimentazione quadro per fusibile saltato`: Componenti coinvolti
- `CASO - 2024 - Emergenza non resettabile per barriera fuori sede`: Componenti coinvolti
- `CASO - 2024 - Sovracorrente mandrino con utensile squilibrato`: Procedura di riferimento
- `CASO - 2024 - Timeout comunicazione PLC-CNC dopo aggiornamento programma`: Componenti coinvolti, Procedura di riferimento

**20-Componenti (5 note, sezione "Procedure che lo richiedono"):**
- `CMP - PD-15060 - Elettrovalvola idraulica proporzionale`
- `CMP - PD-17010 - Modulo IO bus di campo`
- `CMP - PD-17040 - Relè termico motore asse serie precedente`
- `CMP - PD-17041 - Relè termico motore asse`
- `CMP - PD-17055 - Alimentatore 24V quadro elettrico`

**30-Procedure (3 note, sezione "Componenti/materiali richiesti"):**
- `PRO - Resettare emergenza non resettabile - GEN`
- `PRO - Ripristinare parametri macchina da backup - GEN`
- `PRO - Verificare fasi alimentazione quadro elettrico - GEN`

---

## 7. TAG

**Tag distinti nel vault: 15** — `#pilot/da-verificare` (113 note),
`#pilot/dubbio` (5 note: le 4 componenti di equivalenza non confermata a
ERP + 1 FAQ collegata), più 13 varianti `#sottosistema/*` (sulle 29 note
Allarme) e `#sintomo/*` (sulle 16 note Caso).

**Problema formale trovato: 13 tag (applicati su 45 note in totale) privi
di una riga dedicata in `02-Glossario.md`.**

I valori radice (`assi-lineari`, `mandrino`, `idraulica`, ecc. per
sottosistema; `vibrazione`, `blocco`, `errore-software`, ecc. per sintomo)
sono effettivamente presenti nei vocabolari controllati — quello
sottosistema in `02-Glossario.md` stesso, quello sintomo in
`01-Regole-Vault.md` — ma la regola di vault è specifica: *"Nessun tag
nuovo senza una riga di spiegazione nel Glossario"*. Nessuna delle due
famiglie di tag (`sottosistema/*` usato su Allarme, `sintomo/*` usato su
Caso) ha una riga esplicita in `02-Glossario.md` che ne dichiari l'uso
come pattern di tag (il Glossario li presenta solo come liste di valori,
non come schema di tag `campo/valore`). È un gap procedurale, non un
valore inventato:

| Tag | Note coinvolte |
|---|---|
| `#sottosistema/assi-lineari` | 4 (Allarme) |
| `#sottosistema/assi-rotativi` | 4 (Allarme) |
| `#sottosistema/mandrino` | 4 (Allarme) |
| `#sottosistema/idraulica` | 4 (Allarme) |
| `#sottosistema/pneumatica` | 4 (Allarme) |
| `#sottosistema/elettrico` | 4 (Allarme) |
| `#sottosistema/cnc-plc` | 5 (Allarme) |
| `#sintomo/blocco` | 6 (Caso) |
| `#sintomo/errore-software` | 6 (Caso) |
| `#sintomo/vibrazione` | 3 (Caso) |
| `#sintomo/precisione` | 2 (Caso) |
| `#sintomo/perdita` | 1 (Caso) |
| `#sintomo/surriscaldamento` | 1 (Caso) |

Nessun tag realmente "inventato" fuori da questi due schemi e da
`#pilot/*`: non esistono tag con valori radice assenti dai vocabolari
controllati.

---

## Riepilogo numerico

### Note per tipo

| Tipo | Cartella | Note |
|---|---|---|
| Macchina | 10-Macchine | 2 |
| Componente | 20-Componenti | 29 |
| Procedura | 30-Procedure | 20 |
| Allarme | 40-Allarmi | 29 |
| Caso | 50-Casi-Risolti | 16 |
| FAQ | 60-FAQ | 9 |
| Fonte | 90-Fonti | 5 |
| Hub | 99-Hub | 3 |
| **Totale** | | **113** |

### Problemi per categoria

| # | Categoria | Problemi trovati | Note coinvolte |
|---|---|---|---|
| 1 | Naming | 3 | 3 (nome > 80 caratteri) |
| 2 | Frontmatter (campi/tipo/stato/vocabolario) | 0 | 0 |
| 3a | Link rotti | 1 | 1 |
| 3b | Campo fonte non valido | 0 | 0 |
| 3c | Meno di 2 wikilink in uscita | 0 | 0 |
| 3d | Note orfane | 0 | 0 |
| 4 | Duplicati reali (codice_allarme / codice_erp) | 0 | 0 |
| 4 | Coppie nome simile esaminate (nessuna è doppione) | 26 | — |
| 5 | Placeholder template residui | 0 | 0 |
| 6 | Sezioni vuote non dichiarate | 46 | 32 |
| 7 | Tag senza riga dedicata in Glossario | 13 tipi di tag | 45 |

**Problemi reali che richiedono correzione: 4 categorie con impatto
diretto** (naming lunghezza, 1 link rotto, sezioni vuote non dichiarate,
tag non documentati in Glossario). **Nessun problema critico** (nessun
link rotto verso entità inesistenti creata per errore, nessuna nota
orfana, nessun campo obbligatorio mancante, nessun duplicato reale,
nessun placeholder dimenticato).

### Osservazioni fuori scope di audit (non conteggiate sopra)
- `10-Macchine/Untitled/`: cartella vuota preesistente (creata
  25/07/2026 20:04, prima dell'inizio di questo lavoro), non un file
  `.md`, non toccata da questo audit.
- `piattaforma: CNC-GX`: valore coerente in tutte le note ma non
  verificabile contro un vocabolario formale perché
  `02-Glossario.md` → "Piattaforme CNC/PLC" è ancora `(da compilare)`.
