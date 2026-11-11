---
tipo: procedura
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]"
attivita: diagnosi
durata_stimata: 20 min
competenza: avanzata
tags: [pilot/da-verificare]
---

# PRO - Verificare fasi alimentazione quadro elettrico - GEN

## Obiettivo
Individuare la causa di una mancanza fase in ingresso al quadro
elettrico e ripristinare l'alimentazione trifase corretta.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Competenza avanzata elettrica, abilitazione a lavori su quadro in
  tensione secondo normativa aziendale.
- Multimetro/pinza amperometrica.

## Componenti/materiali richiesti
Nessun componente a catalogo richiesto per la sola verifica; l'eventuale
ricambio necessario (fusibile di linea) rientra nella minuteria standard,
senza nota Componente dedicata per regola di vault.

## Passi
1. Misurare le tre fasi in ingresso al sezionatore generale macchina.
2. Se una fase manca già a monte del sezionatore, segnalare il problema
   come relativo all'impianto di stabilimento, non alla macchina.
3. Se le tre fasi sono presenti a monte, verificare i fusibili di linea
   nel quadro elettrico.
4. Verificare il serraggio dei morsetti di ingresso quadro.
5. Ripristinata la fase mancante, resettare l'allarme e verificare la
   stabilità dell'alimentazione con un ciclo di avviamento macchina.

## Risultato atteso
Tre fasi presenti e simmetriche in ingresso al quadro, allarme di
mancanza fase non più presente dopo il riavvio.

## Risolve allarmi
- [[ALL - CNC-GX 4012 - Mancanza fase alimentazione quadro]]

## Attenzione / sicurezza
Attività su quadro elettrico in tensione: obbligatorio DPI elettrici
adeguati e abilitazione secondo normativa aziendale (PES/PAV).

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
