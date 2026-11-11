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
codice_allarme: "5090"
gravita: bloccante
tags: [sottosistema/cnc-plc, pilot/da-verificare]
---

# ALL - CNC-GX 5090 - Errore memoria ritentiva PLC

## Significato
Il PLC-GX rileva un'incoerenza nell'area di memoria ritentiva (i dati che
devono sopravvivere allo spegnimento macchina, es. contatori, stati
utensile): i valori letti all'accensione non superano il controllo di
integrità.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Batteria tampone della memoria PLC esaurita (vedi anche 4090 per
   l'equivalente lato encoder).
2. Spegnimento non controllato della macchina.
3. Modulo di memoria PLC difettoso.

## Componenti spesso coinvolti
- [[CMP - PD-17025 - Batteria tampone encoder]]

## Diagnosi rapida
Controllare per prima cosa lo stato della batteria tampone PLC: è la
causa più frequente e la più economica da verificare.

## Procedure risolutive
- [[PRO - Sostituire batteria tampone encoder - GEN]]

## Casi risolti collegati
Nessun caso registrato per questo codice specifico nel periodo 2023-2025
incluso nel pilot (il caso disponibile sull'errore di checksum riguarda
il codice collegato, vedi
[[ALL - CNC-GX 5001 - Errore checksum parametri macchina]]).

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
