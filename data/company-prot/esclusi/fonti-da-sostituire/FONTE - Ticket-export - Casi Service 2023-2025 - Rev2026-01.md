---
tipo: fonte
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
tipo_doc: ticket-export
revisione: Rev2026-01
data_doc: 2026-01-20
file: DriveAziendale/ERP-Export/Ticket_Service_2023-2025.csv
riservatezza: riservato
tags: [pilot/da-verificare]
---

# FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01

## Descrizione
Export dei ticket di assistenza Service per gli interventi su [[MAC - DX400]]
e [[MAC - DX600]] nel periodo 2023-2025, selezionati dai validatori per
qualità e completezza. Base per le note Caso di questo vault. Ogni ticket
importato viene anonimizzato: cliente sostituito con codice progressivo
`CLI-nnn`.

## Percorso file
DriveAziendale/ERP-Export/Ticket_Service_2023-2025.csv

## Revisione e validità
- Revisione: Rev2026-01 (estrazione)
- Data documento: 2026-01-20
- Sostituisce: (primo export digitalizzato nel vault)
- Sostituita da: (nessuna, estrazione corrente)

## Riservatezza
Riservato — contiene, prima dell'anonimizzazione, dati identificativi del
cliente e del seriale macchina. Nel vault restano solo codici `CLI-nnn` e
seriali macchina genericizzati.

## Note derivate da questa fonte
**Casi**: tutti i 16 casi in [[HUB - Casi per sintomo]], inclusi i 3 con
informazione operativa non presente nel manuale ufficiale collegato:
[[CASO - 2024 - Errore inseguimento asse X ricorrente in inverno DX400]],
[[CASO - 2023 - Filtro idraulico intasato precoce lavorazione alluminio]],
[[CASO - 2025 - Mancata conferma serraggio utensile con lotto ricambio non originale]]

**FAQ**
- [[FAQ - Cosa fare se il mandrino vibra in finitura]]

**Hub**
- [[HUB - Casi per sintomo]]

## Note
Non tutti i ticket dell'export sono stati importati: solo quelli
selezionati dai validatori come "alta qualità" secondo il perimetro pilot
(vedi `00-Sistema/00-Perimetro-Pilot.md`). I campi di testo libero del
tecnico sono stati normalizzati in linguaggio tecnico chiaro senza alterare
il contenuto informativo.
