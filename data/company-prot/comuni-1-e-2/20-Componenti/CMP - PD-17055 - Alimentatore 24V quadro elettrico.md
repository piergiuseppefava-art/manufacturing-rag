---
tipo: componente
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Distinta - Ricambi DX400-DX600 Export ERP - Rev2026-01]]"
codice_erp: PD-17055
sottosistema: elettrico
equivalenti: []
obsoleto: false
tags: [pilot/da-verificare]
---

# CMP - PD-17055 - Alimentatore 24V quadro elettrico

## Descrizione
Alimentatore stabilizzato 24V DC che alimenta la logica PLC, i moduli I/O
del bus di campo e i sensori di macchina.

## Montato su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Equivalenze
Nessuna equivalenza nota.

## Obsolescenza
Non obsoleto.

## Procedure che lo richiedono
Nessuna procedura di sostituzione codificata come nota a sé nel pilot: la
verifica della tensione sotto carico (vedi Note) precede sempre
un'eventuale sostituzione, gestita caso per caso.

## Allarmi collegati
- [[ALL - CNC-GX 4055 - Errore comunicazione bus di campo]]

## Note
Un alimentatore 24V con tensione in calo sotto carico può causare
disconnessioni intermittenti dei moduli I/O sul bus di campo, con
sintomi simili a un guasto di comunicazione: misurare la tensione sotto
carico prima di sostituire un modulo I/O.

## Fonte
- [[FONTE - Distinta - Ricambi DX400-DX600 Export ERP - Rev2026-01]]
