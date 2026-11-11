---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX600]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2025
seriale: DX600-2022-0025
cliente: CLI-012
esito: risolto
tags: [sintomo/precisione, pilot/da-verificare]
---

# CASO - 2025 - Errore posizionamento asse C dopo urto pallet

## Macchina
- [[MAC - DX600]]
- Seriale: DX600-2022-0025

## Sintomo riportato
Errore di posizionamento asse C comparso dopo un urto del pallet in fase
di carico con carroponte, ripetibile su ogni ciclo successivo.

## Diagnosi
Verificato che la pinza di bloccaggio tavola si sblocca correttamente:
esclusa la causa più comune. Misurato uno scostamento angolare costante
rispetto al riferimento, compatibile con un drift di taratura causato
dall'urto.

## Allarme/i coinvolti
- [[ALL - CNC-GX 1501 - Errore posizionamento asse C]]

## Componenti coinvolti
- [[CMP - PD-11020 - Motore torque asse C]]

## Soluzione applicata
Ricalibrazione completa dell'asse C seguendo la procedura standard.

## Procedura di riferimento
- [[PRO - Calibrare asse rotativo C - GEN]]

## Esito
Risolto. Errore di posizionamento rientrato entro tolleranza dopo la
calibrazione.

## Note per casi futuri
Dopo un evento di urto noto sul pallet o sulla tavola, includere sempre
una verifica di calibrazione asse C/B nel controllo, anche se la macchina
sembra muoversi normalmente a vista.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
