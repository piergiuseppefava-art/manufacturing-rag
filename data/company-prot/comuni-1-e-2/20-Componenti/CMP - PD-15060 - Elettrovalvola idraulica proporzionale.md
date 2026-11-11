---
tipo: componente
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Distinta - Ricambi DX400-DX600 Export ERP - Rev2026-01]]"
codice_erp: PD-15060
sottosistema: idraulica
equivalenti: []
obsoleto: false
tags: [pilot/da-verificare]
---

# CMP - PD-15060 - Elettrovalvola idraulica proporzionale

## Descrizione
Elettrovalvola proporzionale che regola la pressione di mandata della
centralina idraulica verso le utenze macchina, pilotata dal PLC-GX in
base al ciclo richiesto.

## Montato su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Equivalenze
Nessuna equivalenza nota.

## Obsolescenza
Non obsoleto.

## Procedure che lo richiedono
Nessuna procedura di sostituzione codificata come nota a sé nel pilot: la
verifica del segnale di pilotaggio dal PLC (vedi Note) precede sempre
un'eventuale sostituzione, gestita caso per caso.

## Allarmi collegati
- [[ALL - CNC-GX 3005 - Bassa pressione centralina idraulica]]

## Note
Una valvola proporzionale con otturatore parzialmente bloccato può dare
sintomi simili a una bassa pressione generale: verificare il segnale di
pilotaggio dal PLC prima di sospettare pompa o filtro.

## Fonte
- [[FONTE - Distinta - Ricambi DX400-DX600 Export ERP - Rev2026-01]]
