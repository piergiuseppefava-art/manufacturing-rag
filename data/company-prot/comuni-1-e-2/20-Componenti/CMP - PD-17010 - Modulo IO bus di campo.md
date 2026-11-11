---
tipo: componente
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Distinta - Ricambi DX400-DX600 Export ERP - Rev2026-01]]"
codice_erp: PD-17010
sottosistema: elettrico
equivalenti: []
obsoleto: false
tags: [pilot/da-verificare]
---

# CMP - PD-17010 - Modulo I/O bus di campo

## Descrizione
Modulo I/O remoto collegato al bus di campo interno CNC-GX, raccoglie
ingressi/uscite digitali distribuiti nel quadro elettrico e nelle zone
periferiche di macchina.

## Montato su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Equivalenze
Nessuna equivalenza nota.

## Obsolescenza
Non obsoleto.

## Procedure che lo richiedono
Nessuna procedura di sostituzione codificata come nota a sé nel pilot: la
diagnosi si esaurisce nel controllo dei LED diagnostici del modulo (vedi
Note), la sostituzione è gestita come intervento diretto.

## Allarmi collegati
- [[ALL - CNC-GX 4055 - Errore comunicazione bus di campo]]

## Note
I LED diagnostici sul modulo indicano lo stato di comunicazione: da
controllare sempre per primi in caso di errore bus, prima di ispezionare
il cablaggio a monte.

## Fonte
- [[FONTE - Distinta - Ricambi DX400-DX600 Export ERP - Rev2026-01]]
