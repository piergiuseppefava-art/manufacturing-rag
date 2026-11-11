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
codice_allarme: "2066"
gravita: bloccante
tags: [sottosistema/mandrino, pilot/da-verificare]
---

# ALL - CNC-GX 2066 - Errore encoder mandrino

## Significato
Il CNC rileva un segnale incoerente o assente dall'encoder di retroazione
del mandrino, necessario per il controllo di velocità e per le funzioni
di orientamento mandrino (M19).

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Cavo encoder mandrino danneggiato o connettore ossidato.
2. Encoder sporco da nebbia di lubrorefrigerante infiltrata.
3. Disturbo elettromagnetico da cablaggio di potenza vicino al cavo
   encoder.
4. Encoder guasto internamente.

## Componenti spesso coinvolti
- [[CMP - PD-12040 - Sensore encoder mandrino]]

## Diagnosi rapida
Controllare prima la continuità e la pulizia del connettore encoder;
l'infiltrazione di lubrorefrigerante è la causa più comune su macchine
con molte ore di utilizzo.

## Procedure risolutive
- [[PRO - Diagnosticare errore encoder mandrino - GEN]]

## Casi risolti collegati
- [[CASO - 2025 - Errore encoder mandrino da infiltrazione lubrorefrigerante]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
