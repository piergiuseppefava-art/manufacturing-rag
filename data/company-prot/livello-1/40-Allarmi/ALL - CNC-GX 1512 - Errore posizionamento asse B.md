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
codice_allarme: "1512"
gravita: bloccante
tags: [sottosistema/assi-rotativi, pilot/da-verificare]
---

# ALL - CNC-GX 1512 - Errore posizionamento asse B

## Significato
L'asse rotativo B (basculamento testa/tavola) non raggiunge la posizione
comandata entro la tolleranza e il tempo previsti.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Riduttore epicicloidale asse B con gioco eccessivo o usurato.
2. Motore torque asse B con anomalia termica in fase di accelerazione.
3. Cavo encoder asse B danneggiato dal movimento ripetuto (fatica del
   cavo in catena portacavi).

## Componenti spesso coinvolti
- [[CMP - PD-11035 - Riduttore epicicloidale asse rotativo B]]

## Diagnosi rapida
Muovere l'asse B in manuale a bassa velocità e ascoltare/osservare
eventuale rumorosità anomala del riduttore prima di aprire il gruppo.

## Procedure risolutive
- [[PRO - Calibrare asse rotativo B - GEN]]

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot (il caso disponibile di errore posizionamento tavola riguarda
l'asse C, vedi [[ALL - CNC-GX 1501 - Errore posizionamento asse C]]).

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
