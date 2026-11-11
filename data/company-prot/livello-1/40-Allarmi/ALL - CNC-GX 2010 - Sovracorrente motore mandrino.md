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
codice_allarme: "2010"
gravita: bloccante
tags: [sottosistema/mandrino, pilot/da-verificare]
---

# ALL - CNC-GX 2010 - Sovracorrente motore mandrino

## Significato
L'azionamento del mandrino rileva un assorbimento di corrente superiore
alla soglia ammessa e blocca l'avviamento o arresta il mandrino in
rotazione.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Parametri di taglio (avanzamento, profondità) non adeguati all'utensile
   montato.
2. Cuscinetti mandrino usurati con attrito anomalo.
3. Corto circuito o isolamento degradato negli avvolgimenti del motore.
4. Squilibrio meccanico dell'utensile montato ad alto regime.

## Componenti spesso coinvolti
- [[CMP - PD-12010 - Elettromandrino 12000 rpm DX400]]
- [[CMP - PD-12011 - Elettromandrino 15000 rpm DX600]]

## Diagnosi rapida
Ripetere l'avviamento a vuoto (senza taglio): se la sovracorrente compare
anche a vuoto il problema è meccanico interno al mandrino, non di processo.

## Procedure risolutive
- [[PRO - Sostituire cuscinetti anteriori mandrino - DX400]] / [[PRO - Sostituire cuscinetti anteriori mandrino - DX600]]
  (quando la causa è meccanica, cuscinetti usurati — vedi Cause tipiche)

## Casi risolti collegati
- [[CASO - 2024 - Sovracorrente mandrino con utensile squilibrato]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
