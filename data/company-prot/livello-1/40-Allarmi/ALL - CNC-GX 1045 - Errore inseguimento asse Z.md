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
codice_allarme: "1045"
gravita: bloccante
tags: [sottosistema/assi-lineari, pilot/da-verificare]
---

# ALL - CNC-GX 1045 - Errore inseguimento asse Z

## Significato
L'errore di inseguimento sull'asse Z (asse verticale, portante il gruppo
mandrino) supera la soglia ammessa durante il movimento.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Bilanciamento asse Z insufficiente (contrappeso o accumulatore
   pneumatico di bilanciamento in pressione bassa).
2. Vite a ricircolo di sfere asse Z usurata o disallineata.
3. Freno motore asse Z non si sblocca completamente in movimento.
4. Parametri di anello di posizione dell'asse Z errati.

## Componenti spesso coinvolti
- [[CMP - PD-10040 - Vite a ricircolo di sfere asse Z GEN]]

## Diagnosi rapida
Controllare per primo il bilanciamento dell'asse Z: un errore di
inseguimento che compare solo in salita è quasi sempre un problema di
bilanciamento, non del motore.

## Procedure risolutive
- [[PRO - Verificare bilanciamento asse Z - GEN]]

## Casi risolti collegati
- [[CASO - 2025 - Errore inseguimento asse Z per accumulatore bilanciamento scarico]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
