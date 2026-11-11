---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX400]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2023
seriale: DX400-2019-0004
cliente: CLI-014
esito: risolto
tags: [sintomo/blocco, pilot/da-verificare]
---

# CASO - 2023 - Mancanza fase alimentazione quadro per fusibile saltato

## Macchina
- [[MAC - DX400]]
- Seriale: DX400-2019-0004

## Sintomo riportato
Macchina non si accende, allarme di mancanza fase alimentazione quadro
alla prima accensione del turno.

## Diagnosi
Misurate le tre fasi in ingresso al sezionatore generale: tutte presenti
e corrette a monte. Individuato un fusibile di linea saltato all'interno
del quadro elettrico.

## Allarme/i coinvolti
- [[ALL - CNC-GX 4012 - Mancanza fase alimentazione quadro]]

## Componenti coinvolti
Il fusibile di linea sostituito rientra nella minuteria standard: per
regola di vault non ha una nota Componente dedicata (resta solo in
distinta ricambi).

## Soluzione applicata
Sostituzione del fusibile di linea saltato, verificata l'assenza di corto
circuito a valle prima del ripristino.

## Procedura di riferimento
- [[PRO - Verificare fasi alimentazione quadro elettrico - GEN]]

## Esito
Risolto. Macchina riaccesa correttamente dopo la sostituzione del
fusibile.

## Note per casi futuri
Verificare sempre le fasi a monte del sezionatore prima di aprire il
quadro: se sono corrette, il problema è quasi certamente un fusibile di
linea, intervento rapido rispetto ad altre ipotesi.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
