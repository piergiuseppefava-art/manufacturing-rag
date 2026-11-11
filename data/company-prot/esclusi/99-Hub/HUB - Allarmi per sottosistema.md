---
tipo: hub
stato: bozza
lingua: it
tags: [pilot/da-verificare]
---

# HUB - Allarmi per sottosistema

I 29 allarmi CNC-GX coperti dal pilot, raggruppati per sottosistema
(vocabolario provvisorio, vedi `00-Sistema/02-Glossario.md`). Utile per
orientarsi quando si conosce l'area di macchina coinvolta ma non ancora
il codice allarme esatto. Applicabili a entrambi [[MAC - DX400]] e
[[MAC - DX600]], stessa piattaforma CNC-GX.

## Per sottosistema

### assi-lineari
- [[ALL - CNC-GX 1021 - Errore inseguimento asse X]]
- [[ALL - CNC-GX 1034 - Errore inseguimento asse Y]]
- [[ALL - CNC-GX 1045 - Errore inseguimento asse Z]]
- [[ALL - CNC-GX 1102 - Finecorsa software asse X raggiunto]]

### assi-rotativi
- [[ALL - CNC-GX 1501 - Errore posizionamento asse C]]
- [[ALL - CNC-GX 1512 - Errore posizionamento asse B]]
- [[ALL - CNC-GX 1530 - Blocco pinza tavola rotativa non confermato]]
- [[ALL - CNC-GX 1545 - Sovratemperatura motore asse rotativo]]

### mandrino
- [[ALL - CNC-GX 2010 - Sovracorrente motore mandrino]]
- [[ALL - CNC-GX 2025 - Mancata conferma serraggio utensile]]
- [[ALL - CNC-GX 2040 - Sovratemperatura cuscinetti mandrino]]
- [[ALL - CNC-GX 2066 - Errore encoder mandrino]]

### idraulica
- [[ALL - CNC-GX 3005 - Bassa pressione centralina idraulica]]
- [[ALL - CNC-GX 3018 - Livello olio idraulico minimo]]
- [[ALL - CNC-GX 3033 - Sovratemperatura olio idraulico]]
- [[ALL - CNC-GX 3050 - Filtro idraulico intasato]]

### pneumatica
- [[ALL - CNC-GX 3510 - Bassa pressione aria compressa]]
- [[ALL - CNC-GX 3522 - Elettrovalvola pneumatica non risponde]]
- [[ALL - CNC-GX 3535 - Perdita pressione circuito bloccaggio pallet]]
- [[ALL - CNC-GX 3540 - Mancata sigillatura pinza pneumatica cambio utensile]]

### elettrico
- [[ALL - CNC-GX 4012 - Mancanza fase alimentazione quadro]]
- [[ALL - CNC-GX 4030 - Intervento termica motore asse]]
- [[ALL - CNC-GX 4055 - Errore comunicazione bus di campo]]
- [[ALL - CNC-GX 4090 - Batteria tampone encoder scarica]]

### cnc-plc
- [[ALL - CNC-GX 5001 - Errore checksum parametri macchina]]
- [[ALL - CNC-GX 5023 - Timeout comunicazione PLC-CNC]]
- [[ALL - CNC-GX 5044 - Programma pezzo non valido]]
- [[ALL - CNC-GX 5067 - Emergenza attiva non resettabile]]
- [[ALL - CNC-GX 5090 - Errore memoria ritentiva PLC]]

## Allarmi bloccanti (priorità diagnosi immediata)
- [[ALL - CNC-GX 1021 - Errore inseguimento asse X]]
- [[ALL - CNC-GX 1034 - Errore inseguimento asse Y]]
- [[ALL - CNC-GX 1045 - Errore inseguimento asse Z]]
- [[ALL - CNC-GX 1501 - Errore posizionamento asse C]]
- [[ALL - CNC-GX 1512 - Errore posizionamento asse B]]
- [[ALL - CNC-GX 1530 - Blocco pinza tavola rotativa non confermato]]
- [[ALL - CNC-GX 2010 - Sovracorrente motore mandrino]]
- [[ALL - CNC-GX 2025 - Mancata conferma serraggio utensile]]
- [[ALL - CNC-GX 2066 - Errore encoder mandrino]]
- [[ALL - CNC-GX 3510 - Bassa pressione aria compressa]]
- [[ALL - CNC-GX 3522 - Elettrovalvola pneumatica non risponde]]
- [[ALL - CNC-GX 3535 - Perdita pressione circuito bloccaggio pallet]]
- [[ALL - CNC-GX 3540 - Mancata sigillatura pinza pneumatica cambio utensile]]
- [[ALL - CNC-GX 4012 - Mancanza fase alimentazione quadro]]
- [[ALL - CNC-GX 4030 - Intervento termica motore asse]]
- [[ALL - CNC-GX 4055 - Errore comunicazione bus di campo]]
- [[ALL - CNC-GX 5001 - Errore checksum parametri macchina]]
- [[ALL - CNC-GX 5023 - Timeout comunicazione PLC-CNC]]
- [[ALL - CNC-GX 5067 - Emergenza attiva non resettabile]]
- [[ALL - CNC-GX 5090 - Errore memoria ritentiva PLC]]

## Note di confine
La suddivisione per sottosistema è una rielaborazione interna per uso
Service, non presente così nel manuale allarmi originale (vedi
`## Note` in [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]). Il
vocabolario sottosistema resta provvisorio, non validato con i tecnici.
