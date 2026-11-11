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
codice_allarme: "3050"
gravita: avviso
tags: [sottosistema/idraulica, pilot/da-verificare]
---

# ALL - CNC-GX 3050 - Filtro idraulico intasato

## Significato
Il sensore di intasamento (differenziale di pressione) sul filtro
idraulico in linea segnala che il filtro ha raggiunto il grado di
intasamento massimo ammesso.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Intervallo di sostituzione filtro superato rispetto al piano di
   manutenzione.
2. Olio idraulico contaminato da usura interna di un componente a monte.
3. Sensore differenziale tarato in modo errato.

## Componenti spesso coinvolti
- [[CMP - PD-15040 - Filtro idraulico in linea]]
- [[CMP - PD-15041 - Filtro idraulico in linea alta capacità]]

## Diagnosi rapida
Verificare la data dell'ultima sostituzione filtro sul piano di
manutenzione prima di ispezionare altri componenti del circuito.

## Procedure risolutive
- [[PRO - Sostituire filtro idraulico - GEN]]

## Casi risolti collegati
- [[CASO - 2023 - Filtro idraulico intasato precoce lavorazione alluminio]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
