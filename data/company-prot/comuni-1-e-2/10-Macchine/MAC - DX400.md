---
tipo: macchina
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX400]]"]
fonte: "[[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]"
piattaforma: CNC-GX
tags: [pilot/da-verificare]
---

# MAC - DX400

## Descrizione
- Famiglia: Centri di lavoro CNC 5 assi
- Controllo CNC: CNC-GX
- Architettura PLC: PLC-GX (integrata nella piattaforma CNC-GX)
- Anno introduzione: 2021
- Corse: X 800 mm / Y 700 mm / Z 600 mm
- Tavola: birotativa, asse C continuo (360°) + asse B ±110°
- Mandrino: elettromandrino 12.000 rpm, 15 kW
- Peso pezzo max su pallet: 400 kg

Il numero di modello indica la classe dimensionale della macchina, non
corrisponde 1:1 alla corsa in mm. Il [[MAC - DX600]] monta la stessa
piattaforma di controllo CNC-GX ed è la versione a corsa maggiore della
stessa famiglia.

## Varianti
- **DX400** — magazzino utensili base, 24 posizioni a catena.
- **DX400-42** — magazzino utensili esteso, 42 posizioni a catena. Stesso
  controllo CNC-GX e stessa meccanica base della versione standard,
  differisce solo per capacità del magazzino e relativo carter di
  protezione maggiorato.

## Componenti principali
- [[CMP - PD-12010 - Elettromandrino 12000 rpm DX400]]
- [[CMP - PD-10012 - Motore brushless asse X DX400]]
- [[CMP - PD-15010 - Centralina idraulica GEN]]
- [[CMP - PD-11020 - Motore torque asse C]]

## Procedure collegate
- [[PRO - Sostituire cuscinetti anteriori mandrino - DX400]]
- [[PRO - Calibrare asse rotativo C - GEN]]
- [[PRO - Sostituire filtro idraulico - GEN]]
- Vedi anche [[HUB - Macchine]]

## Allarmi tipici
- [[ALL - CNC-GX 1021 - Errore inseguimento asse X]]
- [[ALL - CNC-GX 2040 - Sovratemperatura cuscinetti mandrino]]
- [[ALL - CNC-GX 3050 - Filtro idraulico intasato]]
- Vedi anche [[HUB - Allarmi per sottosistema]]

## Casi risolti rilevanti
- [[CASO - 2024 - Errore inseguimento asse X ricorrente in inverno DX400]]
- [[CASO - 2023 - Filtro idraulico intasato precoce lavorazione alluminio]]
- [[CASO - 2023 - Blocco pinza tavola rotativa dopo urto accidentale]]
- [[CASO - 2024 - Sovracorrente mandrino con utensile squilibrato]]
- [[CASO - 2025 - Errore encoder mandrino da infiltrazione lubrorefrigerante]]
- [[CASO - 2023 - Errore checksum parametri dopo blackout]]
- [[CASO - 2023 - Mancanza fase alimentazione quadro per fusibile saltato]]
- [[CASO - 2025 - Errore inseguimento asse Z per accumulatore bilanciamento scarico]]
- Vedi anche [[HUB - Casi per sintomo]]

## Note
Dati tecnici (corse, potenze, rpm) sono valori dimostrativi coerenti ma
non reali, generati per il pilot Company Brain.

## Fonte
- [[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]
