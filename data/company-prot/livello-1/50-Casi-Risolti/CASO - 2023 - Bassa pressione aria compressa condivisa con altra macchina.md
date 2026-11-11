---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX600]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2023
seriale: DX600-2022-0019
cliente: CLI-008
esito: risolto
tags: [sintomo/blocco, pilot/da-verificare]
---

# CASO - 2023 - Bassa pressione aria compressa condivisa con altra macchina

## Macchina
- [[MAC - DX600]]
- Seriale: DX600-2022-0019

## Sintomo riportato
Allarme di bassa pressione aria compressa intermittente, sempre in
concomitanza con l'avvio di un'altra macchina dello stabilimento
alimentata dalla stessa linea aria compressa.

## Diagnosi
Pressione al manometro del gruppo filtro-regolatore in ingresso macchina
correttamente bassa proprio nei momenti segnalati: causa a monte,
sull'impianto di stabilimento, non sulla macchina.

## Allarme/i coinvolti
- [[ALL - CNC-GX 3510 - Bassa pressione aria compressa]]

## Componenti coinvolti
Nessun componente della macchina sostituito: la causa era esterna
(dimensionamento della linea aria compressa condivisa dello stabilimento),
non un guasto di un componente Pade.

## Soluzione applicata
Nessun intervento sulla macchina. Segnalato al cliente il
sottodimensionamento della linea aria compressa condivisa, risolto poi
dal cliente con l'installazione di un accumulatore aggiuntivo dedicato a
questa macchina.

## Procedura di riferimento
- [[PRO - Regolare pressione aria compressa - GEN]]

## Esito
Risolto (intervento lato impianto cliente, non lato macchina).

## Note per casi futuri
Quando l'allarme è intermittente e correlato a eventi esterni alla
macchina (avvio di altre utenze), verificare sempre la pressione a monte
del gruppo filtro-regolatore prima di intervenire sulla regolazione di
macchina.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
