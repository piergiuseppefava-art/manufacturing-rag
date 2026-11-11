---
tipo: hub
stato: bozza
lingua: it
tags: [pilot/da-verificare]
---

# HUB - Macchine

Punto di ingresso sulle macchine coperte dal pilot: 2 modelli, stessa
piattaforma di controllo CNC-GX, ciascuno con una variante di magazzino
utensili. Utile per orientarsi rapidamente prima di cercare un allarme,
una procedura o un componente specifico di modello.

## Per modello

### [[MAC - DX400]]
- Varianti: DX400 (24 utensili) / DX400-42 (42 utensili)
- Corse X800/Y700/Z600 mm, elettromandrino 12.000 rpm / 15 kW

### [[MAC - DX600]]
- Varianti: DX600 (32 utensili) / DX600-60 (60 utensili)
- Corse X1200/Y900/Z800 mm, elettromandrino 15.000 rpm / 22 kW

## Cosa è comune alla piattaforma CNC-GX (indipendente dal modello)
- Codici e significato allarmi: vedi [[HUB - Allarmi per sottosistema]]
- Architettura PLC-GX, logica di sicurezza, gestione parametri macchina
- La maggior parte dei componenti idraulici, pneumatici ed elettrici è a
  codice comune (GEN); differiscono soprattutto motori assi e gruppo
  elettromandrino, dimensionati sulla corsa/potenza del modello

## Casi risolti per macchina
- Vedi anche [[HUB - Casi per sintomo]] per una vista trasversale ai due
  modelli

## Note di confine
Questo hub non sostituisce la distinta ricambi completa (vedi
[[FONTE - Distinta - Ricambi DX400-DX600 Export ERP - Rev2026-01]]) né
elenca tutti gli allarmi o le procedure: linka solo le note Macchina e i
raggruppamenti principali. Altre famiglie macchina sono fuori perimetro
pilot (vedi `00-Sistema/00-Perimetro-Pilot.md`).
