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
codice_allarme: "1530"
gravita: bloccante
tags: [sottosistema/assi-rotativi, pilot/da-verificare]
---

# ALL - CNC-GX 1530 - Blocco pinza tavola rotativa non confermato

## Significato
Il PLC ha comandato il bloccaggio meccanico della tavola rotativa (pinza)
al termine del posizionamento, ma il sensore di conferma blocco non
commuta entro il tempo previsto.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Pressione idraulica/pneumatica di bloccaggio insufficiente.
2. Pinza di bloccaggio usurata, non raggiunge più la corsa di fine blocco.
3. Sensore di conferma blocco disallineato o guasto.
4. Trucioli o residui di lavorazione che impediscono la chiusura completa
   della pinza.

## Componenti spesso coinvolti
- [[CMP - PD-11050 - Pinza di bloccaggio tavola rotativa]]
- [[CMP - PD-11051 - Pinza di bloccaggio tavola rotativa rinforzata]]

## Diagnosi rapida
Controllare prima la pressione del circuito di bloccaggio a manometro;
solo dopo aver escluso un problema di pressione ispezionare la pinza per
usura o presenza di trucioli.

## Procedure risolutive
- [[PRO - Sostituire pinza di bloccaggio tavola rotativa - GEN]]

## Casi risolti collegati
- [[CASO - 2023 - Blocco pinza tavola rotativa dopo urto accidentale]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
