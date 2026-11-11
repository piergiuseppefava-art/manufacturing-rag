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
codice_allarme: "1021"
gravita: bloccante
tags: [sottosistema/assi-lineari, pilot/da-verificare]
---

# ALL - CNC-GX 1021 - Errore inseguimento asse X

## Significato
L'errore di inseguimento (following error) sull'asse X supera la soglia
ammessa: la posizione reale letta dall'encoder si discosta troppo dalla
posizione comandata dal CNC durante il movimento.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Attrito anomalo sulla guida lineare asse X (mancanza di lubrificazione).
2. Motore o azionamento asse X sottodimensionato per l'accelerazione
   programmata, oppure parametri di anello di posizione errati.
3. Ostacolo meccanico o interferenza sul percorso dell'asse.
4. Cinghia o accoppiamento motore-vite allentato.

## Componenti spesso coinvolti
- [[CMP - PD-10012 - Motore brushless asse X DX400]]
- [[CMP - PD-10013 - Motore brushless asse X DX600]]

## Diagnosi rapida
Controllare prima il grafico dell'errore di inseguimento a video CNC-GX;
verificare la lubrificazione della guida asse X e il serraggio
dell'accoppiamento motore-vite prima di sospettare l'azionamento.

## Procedure risolutive
- [[PRO - Verificare tensionamento accoppiamento motore-vite asse X - GEN]]

## Casi risolti collegati
- [[CASO - 2024 - Errore inseguimento asse X ricorrente in inverno DX400]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
