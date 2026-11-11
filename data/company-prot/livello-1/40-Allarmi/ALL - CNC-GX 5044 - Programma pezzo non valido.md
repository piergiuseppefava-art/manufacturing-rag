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
codice_allarme: "5044"
gravita: degradante
tags: [sottosistema/cnc-plc, pilot/da-verificare]
---

# ALL - CNC-GX 5044 - Programma pezzo non valido

## Significato
Il parser CNC-GX rileva nel programma pezzo caricato una sintassi non
riconosciuta, un ciclo non chiuso correttamente o un riferimento a un
utensile/origine non definito.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Errore di post-processore del CAM non allineato alla sintassi CNC-GX.
2. Programma modificato manualmente con un errore di battitura.
3. Riferimento a un numero utensile non presente in tabella utensili.

## Componenti spesso coinvolti
Nessun componente fisico coinvolto: le cause sono sempre di
programmazione (post-processore, errore di battitura, riferimento
utensile mancante), non un guasto hardware.

## Diagnosi rapida
Il messaggio di allarme riporta il numero di riga del programma: partire
sempre da lì prima di rileggere tutto il programma.

## Procedure risolutive
Nessuna procedura Service codificata: la correzione è in capo a chi ha
generato il programma (CAM/post-processore o operatore), non un
intervento di manutenzione sulla macchina.

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
