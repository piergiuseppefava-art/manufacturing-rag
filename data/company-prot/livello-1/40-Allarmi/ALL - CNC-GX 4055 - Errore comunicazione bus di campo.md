---
tipo: allarme
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX400]]", "[[MAC - DX600]]"]
fonte: "[[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]"
piattaforma: CNC-GX
codice_allarme: "4055"
gravita: bloccante
tags: [sottosistema/elettrico, pilot/da-verificare]
---

# ALL - CNC-GX 4055 - Errore comunicazione bus di campo

## Significato
Un modulo I/O remoto sul bus di campo che collega quadro elettrico e CNC
non risponde più al ciclo di polling, oppure risponde con errori di
comunicazione ripetuti.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Cavo bus di campo danneggiato o connettore allentato.
2. Modulo I/O guasto o alimentazione del modulo instabile.
3. Disturbo elettromagnetico da cablaggio di potenza vicino al bus.
4. Terminazione di rete del bus mancante o non corretta.

## Componenti spesso coinvolti
- [[CMP - PD-17010 - Modulo IO bus di campo]]
- [[CMP - PD-17055 - Alimentatore 24V quadro elettrico]]

## Diagnosi rapida
Controllare i LED diagnostici sul modulo I/O indicato dal messaggio di
allarme prima di ispezionare il cablaggio a monte.

## Procedure risolutive
Nessuna procedura codificata come nota a sé: la diagnosi si esaurisce
tipicamente nel controllo dei LED diagnostici del modulo indicato (vedi
Diagnosi rapida), senza un intervento di sostituzione ricambio
strutturato in una PRO.

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
