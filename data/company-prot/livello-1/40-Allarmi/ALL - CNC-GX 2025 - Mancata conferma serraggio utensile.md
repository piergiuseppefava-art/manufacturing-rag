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
codice_allarme: "2025"
gravita: bloccante
tags: [sottosistema/mandrino, pilot/da-verificare]
---

# ALL - CNC-GX 2025 - Mancata conferma serraggio utensile

## Significato
Dopo un cambio utensile, il sensore di conferma serraggio nell'attacco
mandrino non commuta entro il tempo previsto: il PLC non può garantire
che l'utensile sia bloccato correttamente e inibisce l'avviamento del
mandrino.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Pressione aria/olio del pacco molle di serraggio insufficiente.
2. Cono utensile o pinza di serraggio sporchi o danneggiati.
3. Sensore di conferma serraggio disallineato.
4. Utensile con cono fuori tolleranza (non conforme).

## Componenti spesso coinvolti
- [[CMP - PD-12010 - Elettromandrino 12000 rpm DX400]]
- [[CMP - PD-12011 - Elettromandrino 15000 rpm DX600]]

## Diagnosi rapida
Pulire cono mandrino e cono utensile e ripetere il cambio prima di
sospettare il sensore: è la causa più frequente in officina.

## Procedure risolutive
- [[PRO - Verificare serraggio utensile mandrino - GEN]]

## Casi risolti collegati
- [[CASO - 2025 - Mancata conferma serraggio utensile con lotto ricambio non originale]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
