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
codice_allarme: "4030"
gravita: bloccante
tags: [sottosistema/elettrico, pilot/da-verificare]
---

# ALL - CNC-GX 4030 - Intervento termica motore asse

## Significato
La protezione termica dell'azionamento di un asse è intervenuta,
scollegando l'alimentazione del motore per prevenire danni da
sovraccarico prolungato.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Sovraccarico meccanico prolungato dell'asse (attrito, guida sporca).
2. Taratura della soglia termica non coerente col motore installato dopo
   una sostituzione.
3. Ventilazione dell'armadio azionamenti insufficiente.

## Componenti spesso coinvolti
- [[CMP - PD-17040 - Relè termico motore asse serie precedente]]
- [[CMP - PD-17041 - Relè termico motore asse]]

## Diagnosi rapida
Lasciare raffreddare e verificare se l'asse si muove liberamente a mano
(macchina spenta e in sicurezza) prima di intervenire sull'azionamento.

## Procedure risolutive
Nessuna procedura codificata come nota a sé: la verifica/regolazione
della taratura del relè termico (vedi
[[CMP - PD-17041 - Relè termico motore asse]]) è gestita come intervento
diretto in loco, non come PRO strutturata nel pilot.

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
