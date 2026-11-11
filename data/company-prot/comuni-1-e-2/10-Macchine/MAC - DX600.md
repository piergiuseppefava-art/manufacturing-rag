---
tipo: macchina
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX600]]"]
fonte: "[[FONTE - Manuale - DX600 Uso e Manutenzione - Rev02]]"
piattaforma: CNC-GX
tags: [pilot/da-verificare]
---

# MAC - DX600

## Descrizione
- Famiglia: Centri di lavoro CNC 5 assi
- Controllo CNC: CNC-GX
- Architettura PLC: PLC-GX (integrata nella piattaforma CNC-GX)
- Anno introduzione: 2022
- Corse: X 1200 mm / Y 900 mm / Z 800 mm
- Tavola: birotativa, asse C continuo (360°) + asse B ±110°
- Mandrino: elettromandrino 15.000 rpm, 22 kW
- Peso pezzo max su pallet: 600 kg

Versione a corsa maggiore della stessa famiglia del [[MAC - DX400]]: stessa
piattaforma di controllo CNC-GX e stessa architettura PLC-GX, meccanica di
base scalata (guide, viti a ricircolo e motori assi dimensionati per la
corsa e il carico maggiori).

## Varianti
- **DX600** — magazzino utensili base, 32 posizioni a catena.
- **DX600-60** — magazzino utensili esteso, 60 posizioni a catena. Stesso
  controllo CNC-GX e stessa meccanica base della versione standard,
  differisce solo per capacità del magazzino e relativo carter di
  protezione maggiorato.

## Componenti principali
- [[CMP - PD-12011 - Elettromandrino 15000 rpm DX600]]
- [[CMP - PD-10013 - Motore brushless asse X DX600]]
- [[CMP - PD-15010 - Centralina idraulica GEN]]
- [[CMP - PD-11020 - Motore torque asse C]]

## Procedure collegate
- [[PRO - Sostituire cuscinetti anteriori mandrino - DX600]]
- [[PRO - Calibrare asse rotativo C - GEN]]
- [[PRO - Sostituire olio centralina idraulica - GEN]]
- Vedi anche [[HUB - Macchine]]

## Allarmi tipici
- [[ALL - CNC-GX 1501 - Errore posizionamento asse C]]
- [[ALL - CNC-GX 2010 - Sovracorrente motore mandrino]]
- [[ALL - CNC-GX 3033 - Sovratemperatura olio idraulico]]
- Vedi anche [[HUB - Allarmi per sottosistema]]

## Casi risolti rilevanti
- [[CASO - 2023 - Vibrazione mandrino in finitura DX600]]
- [[CASO - 2025 - Mancata conferma serraggio utensile con lotto ricambio non originale]]
- [[CASO - 2024 - Emergenza non resettabile per barriera fuori sede]]
- [[CASO - 2023 - Bassa pressione aria compressa condivisa con altra macchina]]
- [[CASO - 2024 - Timeout comunicazione PLC-CNC dopo aggiornamento programma]]
- [[CASO - 2025 - Errore posizionamento asse C dopo urto pallet]]
- [[CASO - 2024 - Sovratemperatura olio idraulico in estate DX600]]
- [[CASO - 2024 - Elettrovalvola pneumatica cambio utensile bloccata da impurità aria]]
- Vedi anche [[HUB - Casi per sintomo]]

## Note
Dati tecnici (corse, potenze, rpm) sono valori dimostrativi coerenti ma
non reali, generati per il pilot Company Brain.

## Fonte
- [[FONTE - Manuale - DX600 Uso e Manutenzione - Rev02]]
