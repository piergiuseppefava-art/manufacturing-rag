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
seriale: DX400-2020-0009
cliente: CLI-003
esito: workaround
tags: [sintomo/perdita, pilot/da-verificare]
---

# CASO - 2023 - Filtro idraulico intasato precoce lavorazione alluminio

## Macchina
- [[MAC - DX400]]
- Seriale: DX400-2020-0009

## Sintomo riportato
Allarme di filtro idraulico intasato ricorrente a distanza di poche
settimane dalla sostituzione, molto prima dell'intervallo previsto dal
piano di manutenzione ufficiale.

## Diagnosi
Sostituito il filtro seguendo la procedura standard più volte, senza
individuare anomalie nella centralina. Analizzando il tipo di lavorazioni
del cliente (prevalentemente alluminio con asportazione elevata), emersa
l'ipotesi che la polvere finissima di alluminio, veicolata dall'aria
dell'officina, contamini più rapidamente l'olio idraulico rispetto a
lavorazioni di acciaio o ghisa.

## Allarme/i coinvolti
- [[ALL - CNC-GX 3050 - Filtro idraulico intasato]]

## Componenti coinvolti
- [[CMP - PD-15040 - Filtro idraulico in linea]]

## Soluzione applicata
Sostituito il filtro standard con la versione ad alta capacità e
concordato con il cliente un intervallo di sostituzione dimezzato
rispetto allo standard di manuale, specifico per questo tipo di
lavorazione.

## Procedura di riferimento
- [[PRO - Sostituire filtro idraulico - GEN]]

## Esito
Workaround applicato: con filtro alta capacità e intervallo dimezzato
l'allarme non si è più ripresentato in modo anomalo.

## Note per casi futuri
⚠️ Informazione non presente nel manuale ufficiale DX400 (Rev03): il
piano di manutenzione del manuale indica un intervallo di sostituzione
filtro unico, senza distinguere per tipo di materiale lavorato. L'
esperienza su questo e altri due casi simili in clienti che lavorano
prevalentemente alluminio suggerisce di dimezzare l'intervallo standard
in questi contesti, non riportato nella documentazione ufficiale.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
