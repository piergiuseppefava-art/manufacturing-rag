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
codice_allarme: "4012"
gravita: bloccante
tags: [sottosistema/elettrico, pilot/da-verificare]
---

# ALL - CNC-GX 4012 - Mancanza fase alimentazione quadro

## Significato
Il relè di controllo fase in ingresso al quadro elettrico rileva
l'assenza o l'asimmetria di una delle fasi di alimentazione trifase.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Interruzione a monte sull'impianto elettrico di stabilimento.
2. Fusibile di una fase saltato nel sezionatore generale macchina.
3. Contatto allentato in morsettiera di ingresso quadro.

## Componenti spesso coinvolti
Nessuna nota Componente dedicata: il ricambio più frequente (fusibile di
linea, vedi [[CASO - 2023 - Mancanza fase alimentazione quadro per fusibile saltato]])
rientra nella minuteria standard, che per regola di vault resta in
distinta ricambi senza nota propria.

## Diagnosi rapida
Misurare le tre fasi in ingresso al sezionatore generale prima di aprire
il quadro elettrico: se mancano già a monte, il problema non è sulla
macchina.

## Procedure risolutive
- [[PRO - Verificare fasi alimentazione quadro elettrico - GEN]]

## Casi risolti collegati
- [[CASO - 2023 - Mancanza fase alimentazione quadro per fusibile saltato]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
