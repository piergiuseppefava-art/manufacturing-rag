---
tipo: procedura
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]"
attivita: manutenzione
durata_stimata: 30 min
competenza: avanzata
tags: [pilot/da-verificare]
---

# PRO - Ripristinare parametri macchina da backup - GEN

## Obiettivo
Ripristinare l'integrità dei parametri macchina dopo un errore di
checksum, caricando l'ultimo backup valido.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Backup parametri macchina recente disponibile (su supporto aziendale o
  su memoria interna CNC-GX).
- Competenza avanzata su gestione parametri CNC-GX.

## Componenti/materiali richiesti
Nessun componente fisico richiesto: la procedura richiede solo il file
di backup parametri (supporto aziendale o memoria interna CNC-GX), non
ricambi a catalogo.

## Passi
1. Verificare data e origine dell'ultimo backup disponibile.
2. Accedere al menu tecnico di ripristino parametri del CNC-GX in
   modalità protetta.
3. Caricare il file di backup selezionato e attendere il completamento
   del ripristino.
4. Riavviare il controllo e verificare che l'allarme di checksum non si
   ripresenti.
5. Confrontare a campione alcuni parametri critici (origini, corse
   software) con i valori attesi prima di rimettere in produzione.

## Risultato atteso
Parametri macchina ripristinati e verificati come corretti, allarme di
checksum non più presente dopo il riavvio.

## Risolve allarmi
- [[ALL - CNC-GX 5001 - Errore checksum parametri macchina]]

## Attenzione / sicurezza
Un backup non aggiornato può far perdere modifiche recenti: verificare
sempre la data del backup prima di procedere e, se possibile, informare
il responsabile Service.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
