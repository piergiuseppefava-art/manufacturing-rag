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
codice_allarme: "3005"
gravita: degradante
tags: [sottosistema/idraulica, pilot/da-verificare]
---

# ALL - CNC-GX 3005 - Bassa pressione centralina idraulica

## Significato
Il pressostato della centralina idraulica rileva una pressione inferiore
alla soglia minima necessaria per le utenze idrauliche di macchina
(bloccaggio tavola, contrappeso, ecc.).

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Livello olio idraulico basso.
2. Pompa idraulica usurata o con trafilamento interno.
3. Filtro idraulico intasato che limita la portata in aspirazione.
4. Perdita esterna in un raccordo o cilindro del circuito.

## Componenti spesso coinvolti
- [[CMP - PD-15010 - Centralina idraulica GEN]]
- [[CMP - PD-15060 - Elettrovalvola idraulica proporzionale]]

## Diagnosi rapida
Controllare il livello olio nella spia della centralina prima di
smontare qualsiasi componente: è la causa più frequente e la più rapida
da verificare.

## Procedure risolutive
- [[PRO - Verificare livello olio idraulico - GEN]]
- [[PRO - Sostituire filtro idraulico - GEN]]

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
