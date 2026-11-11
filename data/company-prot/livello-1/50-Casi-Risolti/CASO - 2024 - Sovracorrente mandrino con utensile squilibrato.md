---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX400]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2024
seriale: DX400-2023-0052
cliente: CLI-007
esito: risolto
tags: [sintomo/vibrazione, pilot/da-verificare]
---

# CASO - 2024 - Sovracorrente mandrino con utensile squilibrato

## Macchina
- [[MAC - DX400]]
- Seriale: DX400-2023-0052

## Sintomo riportato
Allarme di sovracorrente motore mandrino ripetuto solo con un
determinato utensile di grande diametro, ad alto regime di rotazione.

## Diagnosi
Avviamento a vuoto del mandrino senza utensile: nessuna sovracorrente.
Rimontato l'utensile segnalato: sovracorrente confermata solo con quello.
Verificato lo squilibrio residuo dell'utensile con strumento portatile:
fuori tolleranza per il regime di rotazione richiesto dal programma.

## Allarme/i coinvolti
- [[ALL - CNC-GX 2010 - Sovracorrente motore mandrino]]

## Componenti coinvolti
- [[CMP - PD-12010 - Elettromandrino 12000 rpm DX400]]

## Soluzione applicata
Nessun intervento sulla macchina. Utensile inviato a bilanciatura presso
il fornitore, segnalato al cliente il regime massimo consigliato per
utensili di quel diametro non bilanciati di precisione.

## Procedura di riferimento
Nessuna procedura di riferimento: l'intervento risolutivo (bilanciatura
dell'utensile) è stato eseguito presso il fornitore utensili del
cliente, non tramite una procedura Service sulla macchina.

## Esito
Risolto. Nessuna sovracorrente dopo il rientro dell'utensile bilanciato.

## Note per casi futuri
Il test di avviamento a vuoto (senza taglio, con e senza l'utensile
sospetto) resta il modo più rapido per distinguere una causa meccanica
mandrino da una causa legata all'utensile montato.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
