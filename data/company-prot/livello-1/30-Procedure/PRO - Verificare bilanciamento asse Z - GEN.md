---
tipo: procedura
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]"
attivita: diagnosi
durata_stimata: 30 min
competenza: avanzata
tags: [pilot/da-verificare]
---

# PRO - Verificare bilanciamento asse Z - GEN

## Obiettivo
Verificare che il sistema di bilanciamento dell'asse Z (accumulatore
pneumatico) mantenga la pressione corretta, per escluderlo come causa di
errore di inseguimento in salita.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Macchina ferma, asse Z in posizione intermedia di corsa.
- Competenza avanzata meccanica/pneumatica.

## Componenti/materiali richiesti
- [[CMP - PD-10040 - Vite a ricircolo di sfere asse Z GEN]]

## Passi
1. Leggere la pressione dell'accumulatore di bilanciamento asse Z al
   manometro dedicato.
2. Confrontare il valore con quello nominale indicato nel manuale
   macchina per il peso del gruppo mandrino installato.
3. Se la pressione è bassa, ricaricare l'accumulatore fino al valore
   nominale seguendo la procedura del manuale.
4. Muovere l'asse Z in manuale su tutta la corsa verificando la fluidità
   del movimento in salita e in discesa.
5. Ripetere il ciclo con errore di inseguimento a video attivo per
   confermare il rientro entro tolleranza.

## Risultato atteso
Pressione di bilanciamento al valore nominale, movimento asse Z fluido in
entrambe le direzioni, errore di inseguimento rientrato entro tolleranza.

## Risolve allarmi
- [[ALL - CNC-GX 1045 - Errore inseguimento asse Z]]

## Attenzione / sicurezza
L'accumulatore di bilanciamento è un componente in pressione: seguire
sempre la procedura di ricarica del manuale, non improvvisare punti di
carico non previsti.

## Fonte
- [[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]
- [[FONTE - Manuale - DX600 Uso e Manutenzione - Rev02]]
