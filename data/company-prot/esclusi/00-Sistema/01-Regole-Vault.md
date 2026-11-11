---
tipo: sistema
stato: approvato
creato: 2026-07-25
---

# Regole del Vault — Company Brain Pilot

## Entità e naming

| Tipo nota | Formato nome | Esempio |
|-----------|-------------|---------|
| Macchina | `MAC - [Modello]` | `MAC - XC500` |
| Componente | `CMP - [Codice] - [Nome]` | `CMP - 45-0231 - Elettrovalvola asse Z` |
| Procedura | `PRO - [Verbo] [oggetto] - [Modello o GEN]` | `PRO - Calibrare asse rotativo C - XC500` |
| Allarme | `ALL - [Piattaforma] [Codice] - [Nome breve]` | `ALL - SIN840D 25201 - Errore inseguimento asse` |
| Caso risolto | `CASO - [AAAA] - [Sintomo breve]` | `CASO - 2024 - Vibrazione mandrino in finitura` |
| FAQ | `FAQ - [Domanda breve]` | `FAQ - Quale olio per la centralina idraulica` |
| Fonte | `FONTE - [TipoDoc] - [Titolo] - [Rev]` | `FONTE - Manuale - XC500 Uso e Manutenzione - Rev04` |
| Hub | `HUB - [Argomento]` | `HUB - Allarmi Siemens 840D` |

Regole rigide: niente caratteri speciali `/ \ : # ^ | [ ]`, niente nomi solo numerici,
massimo ~80 caratteri. `GEN` al posto del modello = valido per tutta la famiglia macchina.

## Entità NON presenti nel pilot (per scelta)
Cliente (solo codice anonimo nei Casi), Tecnico (solo iniziali),
Versione software (campo, non entità), Utensile/Programma (fuori scope UC).

## Relazioni ammesse

Regola di direzione: la relazione si scrive una sola volta, nella nota più specifica
(es. il Componente linka la Macchina, non viceversa). Il backlink automatico di
Obsidian fa il resto. Le due relazioni da curare di più: Allarme → Procedura →
Componente (UC1/UC2), e Caso → Allarme (esperienza vs teoria).

## Frontmatter obbligatorio

Blocco comune a tutte le note:

```yaml
---
tipo:            # macchina | componente | procedura | allarme | caso | faq | fonte | hub
stato:           # bozza | in-revisione | verificato
affidabilita:    # ufficiale | interna | esperienza
verificato_da:   # iniziali validatore (es. MR)
verificato_il:   # AAAA-MM-GG
lingua:          # it | en
macchine:        # ["[[MAC - XC500]]"] oppure ["GEN"]
fonte:           # "[[FONTE - Manuale - XC500 Uso e Manutenzione - Rev04]]"
tags:            # vedi sezione Vocabolari
---
```

Campi aggiuntivi per tipo:

```yaml
# --- componente ---
codice_erp:
sottosistema:
equivalenti:
obsoleto: false

# --- allarme ---
piattaforma:
codice_allarme:
gravita:          # bloccante | degradante | avviso

# --- procedura ---
attivita:         # calibrazione | sostituzione | regolazione | manutenzione | diagnosi
durata_stimata:
competenza:       # base | avanzata | specialistica

# --- caso ---
anno:
seriale:
cliente:          # sempre anonimo, es. CLI-042
esito:            # risolto | workaround | aperto

# --- fonte ---
tipo_doc:         # manuale | schema | distinta | procedura | ticket-export | faq
revisione:
data_doc:
file:
riservatezza:     # pubblico | interno | riservato
```

## Vocabolari controllati

- **stato**: bozza | in-revisione | verificato
- **affidabilita**: ufficiale | interna | esperienza
  - ufficiale = da documentazione approvata
  - interna = nota tecnica non formalizzata
  - esperienza = da casi sul campo
- **sottosistema**: [DA VALIDARE CON I TECNICI — vedi 4.B]
- **sintomo**: vibrazione, rumore, precisione, blocco, surriscaldamento, perdita, errore-software
- **piattaforma**: [DA COMPILARE con i controlli reali dei modelli scelti]

## Tag ammessi

I tag `#pilot/*` si rimuovono quando la nota passa a `stato: verificato`.
Nessun tag nuovo senza una riga di spiegazione nel Glossario (`02-Glossario.md`).

## Regole di distinzione

| Dubbio | Regola |
|--------|--------|
| Procedura o Caso? | Ripetibile e prescrittiva → Procedura. Narrativa di un evento → Caso. |
| Allarme o Caso? | Allarme = significato del codice in astratto. Caso = intervento specifico, linka l'allarme. |
| FAQ o Procedura? | FAQ = risposta ≤10 righe, senza passi numerati. Con passi sequenziali → Procedura. |
| Componente o gruppo? | Un codice ERP = un Componente. Gruppo funzionale senza codice unico = nota "gruppo" che linka i figli. Minuteria standard (viti, o-ring) resta in distinta, niente nota. |
| Documento o Fonte? | Il PDF non si incolla mai in una nota di contenuto. Fonte = scheda del documento. Contenuto = estratto in note atomiche che la citano. |
| Nota macchina o variante? | Stesso controllo e stessa meccanica di base → una nota con sezione Varianti. Controllo CNC diverso → nota Macchina separata. |

## Regola fondamentale

Nessuna nota entra nel vault senza: `tipo`, `affidabilita`, `fonte`,
almeno 2 wikilink, e naming conforme allo schema sopra.