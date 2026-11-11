---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX400]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2025
seriale: DX400-2022-0037
cliente: CLI-015
esito: risolto
tags: [sintomo/precisione, pilot/da-verificare]
---

# CASO - 2025 - Errore inseguimento asse Z per accumulatore bilanciamento scarico

## Macchina
- [[MAC - DX400]]
- Seriale: DX400-2022-0037

## Sintomo riportato
Errore di inseguimento asse Z che compare solo durante i movimenti in
salita, mai in discesa.

## Diagnosi
Sintomo tipico di bilanciamento insufficiente. Verificata la pressione
dell'accumulatore di bilanciamento asse Z: sensibilmente sotto il valore
nominale indicato dal manuale per il peso del gruppo mandrino installato.

## Allarme/i coinvolti
- [[ALL - CNC-GX 1045 - Errore inseguimento asse Z]]

## Componenti coinvolti
- [[CMP - PD-10040 - Vite a ricircolo di sfere asse Z GEN]]

## Soluzione applicata
Ricarica dell'accumulatore di bilanciamento al valore nominale secondo
la procedura del manuale.

## Procedura di riferimento
- [[PRO - Verificare bilanciamento asse Z - GEN]]

## Esito
Risolto. Movimento asse Z fluido in entrambe le direzioni, errore di
inseguimento non più presente.

## Note per casi futuri
Un errore di inseguimento asse Z che compare solo in salita è quasi
sempre bilanciamento, non motore: partire sempre da lì per una diagnosi
più rapida.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
