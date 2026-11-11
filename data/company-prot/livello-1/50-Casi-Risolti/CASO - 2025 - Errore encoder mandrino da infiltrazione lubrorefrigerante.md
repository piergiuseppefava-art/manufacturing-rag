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
seriale: DX400-2020-0011
cliente: CLI-009
esito: risolto
tags: [sintomo/errore-software, pilot/da-verificare]
---

# CASO - 2025 - Errore encoder mandrino da infiltrazione lubrorefrigerante

## Macchina
- [[MAC - DX400]]
- Seriale: DX400-2020-0011

## Sintomo riportato
Errore encoder mandrino intermittente, più frequente durante lavorazioni
con abbondante lubrorefrigerante a getto continuo sul mandrino.

## Diagnosi
Segnale encoder instabile confermato a video durante il funzionamento.
Ispezione del connettore encoder: presenza di tracce di infiltrazione di
lubrorefrigerante, corrispondente al pattern di lavorazione segnalato dal
cliente.

## Allarme/i coinvolti
- [[ALL - CNC-GX 2066 - Errore encoder mandrino]]

## Componenti coinvolti
- [[CMP - PD-12040 - Sensore encoder mandrino]]

## Soluzione applicata
Pulizia e asciugatura del vano connettore, sostituzione della guarnizione
di tenuta del vano encoder, sostituzione dell'encoder (danneggiato
internamente dall'umidità).

## Procedura di riferimento
- [[PRO - Diagnosticare errore encoder mandrino - GEN]]

## Esito
Risolto. Segnale stabile dopo la sostituzione e il ripristino della
tenuta.

## Note per casi futuri
Su macchine con lavorazioni a getto continuo abbondante, verificare la
tenuta del vano encoder in manutenzione preventiva, non solo dopo la
comparsa dell'allarme.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
