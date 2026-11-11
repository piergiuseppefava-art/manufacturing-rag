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
codice_allarme: "3540"
gravita: bloccante
tags: [sottosistema/pneumatica, pilot/da-verificare]
---

# ALL - CNC-GX 3540 - Mancata sigillatura pinza pneumatica cambio utensile

## Significato
Durante il ciclo di cambio utensile, la pinza pneumatica del braccio
cambio utensile non raggiunge la tenuta prevista: il sensore di presa non
conferma l'afferraggio corretto dell'utensile.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Guarnizioni della pinza usurate o indurite.
2. Pressione aria al braccio cambio utensile insufficiente.
3. Cono utensile sporco o con diametro di presa fuori tolleranza.

## Componenti spesso coinvolti
- [[CMP - PD-16010 - Elettrovalvola pneumatica cambio utensile]]
- [[CMP - PD-16011 - Elettrovalvola pneumatica cambio utensile equivalente]]

## Diagnosi rapida
Pulire la zona di presa dell'utensile e ripetere il ciclo a vuoto prima
di sospettare le guarnizioni della pinza.

## Procedure risolutive
- [[PRO - Sostituire elettrovalvola pneumatica cambio utensile - GEN]]

## Casi risolti collegati
Nessun caso registrato per questo codice specifico nel periodo 2023-2025
incluso nel pilot (il caso disponibile sul gruppo cambio utensile
riguarda l'elettrovalvola non responsiva, vedi
[[ALL - CNC-GX 3522 - Elettrovalvola pneumatica non risponde]]).

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
