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
codice_allarme: "3033"
gravita: degradante
tags: [sottosistema/idraulica, pilot/da-verificare]
---

# ALL - CNC-GX 3033 - Sovratemperatura olio idraulico

## Significato
La sonda termica nel serbatoio della centralina idraulica segnala una
temperatura dell'olio superiore alla soglia di allarme.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Scambiatore di calore/radiatore olio sporco o ostruito.
2. Pompa idraulica con rendimento degradato (usura interna) che genera
   più calore a parità di portata utile.
3. Ambiente di lavoro con temperatura elevata e ventilazione insufficiente
   attorno alla centralina.

## Componenti spesso coinvolti
- [[CMP - PD-15010 - Centralina idraulica GEN]]

## Diagnosi rapida
Controllare la pulizia delle alette dello scambiatore di calore prima di
sospettare la pompa.

## Procedure risolutive
- [[PRO - Sostituire olio centralina idraulica - GEN]]

## Casi risolti collegati
- [[CASO - 2024 - Sovratemperatura olio idraulico in estate DX600]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
