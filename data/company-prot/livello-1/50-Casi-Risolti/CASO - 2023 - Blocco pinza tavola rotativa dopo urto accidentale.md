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
seriale: DX400-2022-0033
cliente: CLI-005
esito: risolto
tags: [sintomo/blocco, pilot/da-verificare]
---

# CASO - 2023 - Blocco pinza tavola rotativa dopo urto accidentale

## Macchina
- [[MAC - DX400]]
- Seriale: DX400-2022-0033

## Sintomo riportato
Dopo un urto accidentale del pallet in fase di carico manuale, la tavola
rotativa non conferma più il bloccaggio dopo il posizionamento.

## Diagnosi
Ispezione della pinza di bloccaggio: rilevata deformazione visibile sulla
zona di presa, compatibile con l'urto riportato dal cliente. Sensore di
conferma blocco integro ma non più raggiunto per la corsa ridotta della
pinza deformata.

## Allarme/i coinvolti
- [[ALL - CNC-GX 1530 - Blocco pinza tavola rotativa non confermato]]

## Componenti coinvolti
- [[CMP - PD-11050 - Pinza di bloccaggio tavola rotativa]]

## Soluzione applicata
Sostituzione della pinza di bloccaggio danneggiata seguendo la procedura
standard.

## Procedura di riferimento
- [[PRO - Sostituire pinza di bloccaggio tavola rotativa - GEN]]

## Esito
Risolto. Conferma di blocco tavola ripristinata su tutti i cicli di
verifica.

## Note per casi futuri
In presenza di un evento noto (urto, caduta pezzo) conviene ispezionare
subito la meccanica prima di seguire la diagnosi standard per pressione
insufficiente: velocizza la diagnosi quando la causa è evidentemente
meccanica.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
