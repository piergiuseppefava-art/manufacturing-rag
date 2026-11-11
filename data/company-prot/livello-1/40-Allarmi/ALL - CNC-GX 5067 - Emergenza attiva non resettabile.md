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
codice_allarme: "5067"
gravita: bloccante
tags: [sottosistema/cnc-plc, pilot/da-verificare]
---

# ALL - CNC-GX 5067 - Emergenza attiva non resettabile

## Significato
Il circuito di sicurezza segnala emergenza attiva e il tasto di reset non
produce l'uscita dallo stato di emergenza: almeno un elemento della
catena di sicurezza (finecorsa, barriera, fungo emergenza) non è tornato
in condizione di sicurezza confermata.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Un fungo di emergenza è rimasto premuto in un punto della macchina non
   immediatamente visibile all'operatore.
2. Barriera/protezione non correttamente chiusa o sensore di posizione
   protezione guasto.
3. Contatto di un relè di sicurezza non commuta più correttamente.

## Componenti spesso coinvolti
Nessuna nota Componente dedicata: gli elementi della catena di sicurezza
(funghi di emergenza, barriere, relè di sicurezza — vedi
[[CASO - 2024 - Emergenza non resettabile per barriera fuori sede]]) non
sono censiti come componenti a catalogo nel pilot; gli interventi tipici
sono di verifica/riallineamento, non sostituzione ricambio.

## Diagnosi rapida
Il PLC-GX indica a video quale ingresso della catena di sicurezza non è
tornato attivo: partire sempre da quel punto specifico prima di
controllare l'intera catena.

## Procedure risolutive
- [[PRO - Resettare emergenza non resettabile - GEN]]

## Casi risolti collegati
- [[CASO - 2024 - Emergenza non resettabile per barriera fuori sede]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
