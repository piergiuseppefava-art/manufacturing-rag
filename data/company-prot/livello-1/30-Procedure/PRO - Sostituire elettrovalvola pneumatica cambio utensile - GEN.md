---
tipo: procedura
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]"
attivita: sostituzione
durata_stimata: 1 ora
competenza: avanzata
tags: [pilot/da-verificare]
---

# PRO - Sostituire elettrovalvola pneumatica cambio utensile - GEN

## Obiettivo
Ripristinare il corretto funzionamento del ciclo cambio utensile
sostituendo l'elettrovalvola pneumatica guasta o non responsiva.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Circuito pneumatico scarico di pressione residua.
- Alimentazione elettrica dell'isola valvole sezionata.
- Competenza avanzata pneumatica/elettrica.

## Componenti/materiali richiesti
- [[CMP - PD-16010 - Elettrovalvola pneumatica cambio utensile]]
- [[CMP - PD-16011 - Elettrovalvola pneumatica cambio utensile equivalente]]

## Passi
1. Sezionare l'alimentazione elettrica dell'isola valvole e scaricare la
   pressione residua del circuito interessato.
2. Identificare l'elettrovalvola indicata dal messaggio di allarme
   sull'isola valvole del gruppo cambio utensile.
3. Scollegare cablaggio e raccordi pneumatici, quindi rimuovere
   l'elettrovalvola guasta.
4. Montare l'elettrovalvola nuova, ripristinare raccordi e cablaggio.
5. Ripristinare alimentazione e pressione, quindi eseguire un ciclo di
   cambio utensile a vuoto per verifica.

## Risultato atteso
Ciclo di cambio utensile completato correttamente a vuoto, sensore di
posizione della nuova elettrovalvola conferma la commutazione entro il
tempo previsto.

## Risolve allarmi
- [[ALL - CNC-GX 3522 - Elettrovalvola pneumatica non risponde]]
- [[ALL - CNC-GX 3540 - Mancata sigillatura pinza pneumatica cambio utensile]]

## Attenzione / sicurezza
Verificare sempre lo scarico completo della pressione residua prima di
scollegare i raccordi: rischio di proiezione di componenti pressurizzati.

## Fonte
- [[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]
- [[FONTE - Manuale - DX600 Uso e Manutenzione - Rev02]]
