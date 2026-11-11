---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX600]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2024
seriale: DX600-2020-0006
cliente: CLI-016
esito: risolto
tags: [sintomo/blocco, pilot/da-verificare]
---

# CASO - 2024 - Elettrovalvola pneumatica cambio utensile bloccata da impurità aria

## Macchina
- [[MAC - DX600]]
- Seriale: DX600-2020-0006

## Sintomo riportato
Ciclo di cambio utensile bloccato, allarme di elettrovalvola pneumatica
non risponde, comparso poco dopo un intervento sull'impianto aria
compressa di stabilimento.

## Diagnosi
Verificata tensione alla bobina al momento del comando: presente e
corretta. Smontata la valvola: otturatore bloccato da un residuo solido
proveniente dall'impianto aria compressa, probabilmente smosso durante i
lavori recenti sull'impianto di stabilimento.

## Allarme/i coinvolti
- [[ALL - CNC-GX 3522 - Elettrovalvola pneumatica non risponde]]

## Componenti coinvolti
- [[CMP - PD-16010 - Elettrovalvola pneumatica cambio utensile]]
- [[CMP - PD-16040 - Filtro aria compressa]]

## Soluzione applicata
Pulizia dell'otturatore e sostituzione del filtro aria compressa di
macchina, contaminato dallo stesso residuo.

## Procedura di riferimento
- [[PRO - Sostituire elettrovalvola pneumatica cambio utensile - GEN]]

## Esito
Risolto. Ciclo di cambio utensile ripristinato dopo la pulizia e la
sostituzione del filtro.

## Note per casi futuri
Dopo lavori sull'impianto aria compressa di stabilimento, verificare
sempre lo stato del filtro aria compressa di macchina: residui smossi a
monte tendono a manifestarsi come guasti alle elettrovalvole più delicate
a valle.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
