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
codice_allarme: "1501"
gravita: bloccante
tags: [sottosistema/assi-rotativi, pilot/da-verificare]
---

# ALL - CNC-GX 1501 - Errore posizionamento asse C

## Significato
L'asse rotativo C (tavola) non raggiunge la posizione comandata entro la
tolleranza e il tempo previsti, oppure la conferma di posizionamento non
arriva al PLC.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Taratura dell'asse C non più valida (drift dopo urto o manutenzione).
2. Riduttore o accoppiamento motore-tavola con gioco eccessivo.
3. Pinza di bloccaggio tavola non completamente rilasciata durante il
   movimento.
4. Encoder asse C sporco o disallineato.

## Componenti spesso coinvolti
- [[CMP - PD-11020 - Motore torque asse C]]

## Diagnosi rapida
Verificare per primo che la pinza di bloccaggio tavola risulti
effettivamente sbloccata a PLC prima del comando di movimento: è la causa
più frequente di falso errore di posizionamento.

## Procedure risolutive
- [[PRO - Calibrare asse rotativo C - GEN]]

## Casi risolti collegati
- [[CASO - 2025 - Errore posizionamento asse C dopo urto pallet]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
