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
codice_allarme: "3510"
gravita: bloccante
tags: [sottosistema/pneumatica, pilot/da-verificare]
---

# ALL - CNC-GX 3510 - Bassa pressione aria compressa

## Significato
Il pressostato sulla linea di alimentazione aria compressa della macchina
rileva una pressione inferiore alla soglia minima richiesta per il
corretto funzionamento delle utenze pneumatiche.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Alimentazione aria compressa di stabilimento insufficiente o
   condivisa con altre utenze in quel momento.
2. Filtro/regolatore di pressione a bordo macchina sporco o mal tarato.
3. Perdita in un raccordo o tubo del circuito pneumatico di macchina.

## Componenti spesso coinvolti
- [[CMP - PD-16030 - Regolatore di pressione aria compressa]]
- [[CMP - PD-16040 - Filtro aria compressa]]

## Diagnosi rapida
Leggere la pressione al manometro del gruppo filtro-regolatore in
ingresso macchina: se già bassa in ingresso il problema è a monte
(impianto di stabilimento), non sulla macchina.

## Procedure risolutive
- [[PRO - Regolare pressione aria compressa - GEN]]

## Casi risolti collegati
- [[CASO - 2023 - Bassa pressione aria compressa condivisa con altra macchina]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
