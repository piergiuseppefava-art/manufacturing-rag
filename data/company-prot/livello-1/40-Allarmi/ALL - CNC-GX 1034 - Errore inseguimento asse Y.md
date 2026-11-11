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
codice_allarme: "1034"
gravita: bloccante
tags: [sottosistema/assi-lineari, pilot/da-verificare]
---

# ALL - CNC-GX 1034 - Errore inseguimento asse Y

## Significato
L'errore di inseguimento sull'asse Y supera la soglia ammessa: la
posizione reale letta dall'encoder si discosta troppo dalla posizione
comandata dal CNC durante il movimento.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Attrito anomalo sulla guida lineare asse Y (mancanza di lubrificazione).
2. Parametri di anello di posizione dell'asse Y non corretti dopo un
   intervento di manutenzione.
3. Cavo encoder asse Y disturbato o con contatto instabile.
4. Sovraccarico meccanico per pezzo/pallet fuori tolleranza di peso.

## Componenti spesso coinvolti
- [[CMP - PD-10061 - Pattino guida lineare asse Y]]
- [[CMP - PD-10062 - Pattino guida lineare asse Y equivalente]]

## Diagnosi rapida
Verificare lo storico allarmi per capire se l'errore compare sempre nello
stesso tratto di corsa (indica meccanica) o in modo casuale (indica
segnale encoder/cablaggio).

## Procedure risolutive
- [[PRO - Lubrificare guide lineari assi - GEN]] (interviene sulla causa più
  frequente, attrito da lubrificazione insufficiente della guida Y)

## Casi risolti collegati
Nessun caso registrato per questo codice specifico nel periodo 2023-2025
incluso nel pilot (i casi di errore inseguimento disponibili riguardano
gli assi X e Z, vedi [[ALL - CNC-GX 1021 - Errore inseguimento asse X]] e
[[ALL - CNC-GX 1045 - Errore inseguimento asse Z]]).

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
