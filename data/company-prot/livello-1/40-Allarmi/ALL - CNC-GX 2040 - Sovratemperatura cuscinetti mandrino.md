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
codice_allarme: "2040"
gravita: degradante
tags: [sottosistema/mandrino, pilot/da-verificare]
---

# ALL - CNC-GX 2040 - Sovratemperatura cuscinetti mandrino

## Significato
La sonda termica sui cuscinetti anteriori del mandrino segnala una
temperatura superiore alla soglia di allarme.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Cuscinetti anteriori usurati o con lubrificazione a grasso esaurita.
2. Regime di rotazione prolungato ai giri massimi oltre il ciclo di
   lavoro nominale.
3. Precarico dei cuscinetti alterato da un montaggio non corretto in un
   intervento precedente.

## Componenti spesso coinvolti
- [[CMP - PD-12030 - Cuscinetto anteriore mandrino]]
- [[CMP - PD-12099 - Cuscinetto anteriore mandrino serie 2019]]

## Diagnosi rapida
Confrontare la temperatura con lo storico allarmi: un aumento graduale
nel tempo indica usura progressiva, un salto improvviso indica perdita di
lubrificazione o montaggio non corretto.

## Procedure risolutive
- [[PRO - Sostituire cuscinetti anteriori mandrino - DX400]]
- [[PRO - Sostituire cuscinetti anteriori mandrino - DX600]]

## Casi risolti collegati
- [[CASO - 2023 - Vibrazione mandrino in finitura DX600]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
