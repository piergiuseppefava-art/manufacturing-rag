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
seriale: DX600-2023-0002
cliente: CLI-010
esito: aperto
tags: [sintomo/errore-software, pilot/da-verificare]
---

# CASO - 2024 - Timeout comunicazione PLC-CNC dopo aggiornamento programma

## Macchina
- [[MAC - DX600]]
- Seriale: DX600-2023-0002

## Sintomo riportato
Timeout di comunicazione PLC-CNC comparso dopo l'introduzione di un nuovo
programma pezzo con cicli di sottoprogrammi annidati molto complessi.

## Diagnosi
Il timeout non compare con altri programmi in uso da tempo sulla stessa
macchina, solo con il nuovo programma. Ipotesi di sovraccarico del ciclo
PLC per la complessità del programma, non ancora confermata da controllo
strumentale approfondito.

## Allarme/i coinvolti
- [[ALL - CNC-GX 5023 - Timeout comunicazione PLC-CNC]]

## Componenti coinvolti
Nessun componente sostituito: caso ancora in fase di analisi, il
contenimento applicato finora è solo lato programma (vedi Soluzione
applicata).

## Soluzione applicata
Nessuna soluzione definitiva applicata. Come contenimento temporaneo, il
programma è stato semplificato riducendo il livello di annidamento dei
sottoprogrammi, con miglioramento parziale ma non completo.

## Procedura di riferimento
Nessuna procedura di riferimento: caso ancora aperto, in attesa di
analisi con il supporto specialistico sulla piattaforma CNC-GX prima di
poter codificare una procedura.

## Esito
Aperto. In attesa di analisi più approfondita insieme al supporto
tecnico specialistico sulla piattaforma CNC-GX per confermare l'ipotesi
di sovraccarico ciclo.

## Note per casi futuri
Da monitorare: se altri clienti segnalano timeout simili con programmi
complessi, potrebbe emergere un limite pratico di annidamento
sottoprogrammi non documentato esplicitamente nel manuale CNC-GX.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
