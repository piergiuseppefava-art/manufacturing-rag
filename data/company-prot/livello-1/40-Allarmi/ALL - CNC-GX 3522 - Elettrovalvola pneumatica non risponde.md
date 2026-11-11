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
codice_allarme: "3522"
gravita: bloccante
tags: [sottosistema/pneumatica, pilot/da-verificare]
---

# ALL - CNC-GX 3522 - Elettrovalvola pneumatica non risponde

## Significato
Il PLC comanda l'attivazione di un'elettrovalvola pneumatica (tipicamente
del cambio utensile) ma il relativo sensore di posizione non conferma la
commutazione entro il tempo previsto.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Bobina dell'elettrovalvola bruciata o cablaggio interrotto.
2. Otturatore della valvola bloccato da impurità nell'aria compressa.
3. Sensore di posizione della valvola guasto o disallineato.

## Componenti spesso coinvolti
- [[CMP - PD-16010 - Elettrovalvola pneumatica cambio utensile]]
- [[CMP - PD-16011 - Elettrovalvola pneumatica cambio utensile equivalente]]

## Diagnosi rapida
Verificare la presenza di tensione ai capi della bobina al momento del
comando prima di smontare la valvola.

## Procedure risolutive
- [[PRO - Sostituire elettrovalvola pneumatica cambio utensile - GEN]]

## Casi risolti collegati
- [[CASO - 2024 - Elettrovalvola pneumatica cambio utensile bloccata da impurità aria]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
