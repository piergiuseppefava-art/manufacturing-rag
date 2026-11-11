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
durata_stimata: 15 min
competenza: base
tags: [pilot/da-verificare]
---

# PRO - Resettare emergenza non resettabile - GEN

## Obiettivo
Individuare l'elemento della catena di sicurezza che impedisce l'uscita
dallo stato di emergenza e ripristinare le condizioni di lavoro sicure.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Competenza base sulla catena di sicurezza macchina.
- Accesso alla pagina diagnostica ingressi di sicurezza del CNC-GX.

## Componenti/materiali richiesti
Nessun componente o materiale specifico richiesto: la procedura è di
sola verifica/ripristino (pagina diagnostica + controllo visivo), non
prevede sostituzione ricambi salvo l'elemento di sicurezza risultasse
effettivamente guasto.

## Passi
1. Aprire la pagina diagnostica ingressi di sicurezza sul CNC-GX e
   individuare l'ingresso non in stato attivo.
2. Verificare fisicamente l'elemento indicato (fungo emergenza, barriera,
   finecorsa di sicurezza) e riportarlo in condizione normale.
3. Verificare che nessun altro fungo emergenza sia rimasto premuto in
   altri punti della macchina.
4. Premere il tasto di reset generale e verificare l'uscita dallo stato
   di emergenza.
5. Se il reset non ha effetto, verificare il relè di sicurezza
   corrispondente prima di proseguire.

## Risultato atteso
Stato di emergenza rientrato, macchina pronta per il riavvio, nessun
ingresso di sicurezza segnalato come non attivo nella pagina diagnostica.

## Risolve allarmi
- [[ALL - CNC-GX 5067 - Emergenza attiva non resettabile]]

## Attenzione / sicurezza
Non bypassare mai un elemento della catena di sicurezza per forzare il
reset: individuare e risolvere sempre la causa reale.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
