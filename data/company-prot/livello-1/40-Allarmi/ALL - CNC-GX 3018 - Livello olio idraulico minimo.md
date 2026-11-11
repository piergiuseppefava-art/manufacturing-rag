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
codice_allarme: "3018"
gravita: avviso
tags: [sottosistema/idraulica, pilot/da-verificare]
---

# ALL - CNC-GX 3018 - Livello olio idraulico minimo

## Significato
Il sensore di livello nel serbatoio della centralina idraulica segnala
che il livello olio è sceso sotto la soglia minima operativa. La macchina
continua a lavorare ma l'allarme richiede rabbocco a breve.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Consumo/evaporazione naturale nel tempo, senza rabbocchi periodici.
2. Piccola perdita esterna non ancora visibile a occhio.
3. Sensore di livello sporco o tarato in modo errato.

## Componenti spesso coinvolti
- [[CMP - PD-15070 - Sensore livello olio idraulico]]
- [[CMP - PD-15099 - Sensore livello olio idraulico serie precedente]]

## Diagnosi rapida
Ispezionare visivamente il circuito idraulico per perdite prima del
rabbocco, per non mascherare una perdita reale.

## Procedure risolutive
- [[PRO - Verificare livello olio idraulico - GEN]]

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot (il caso disponibile sull'intervallo filtro/olio riguarda il
filtro intasato, vedi [[ALL - CNC-GX 3050 - Filtro idraulico intasato]]).

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
