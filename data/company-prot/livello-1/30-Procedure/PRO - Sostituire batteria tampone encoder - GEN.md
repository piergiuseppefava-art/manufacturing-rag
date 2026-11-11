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
durata_stimata: 20 min
competenza: base
tags: [pilot/da-verificare]
---

# PRO - Sostituire batteria tampone encoder - GEN

## Obiettivo
Sostituire preventivamente la batteria tampone prima che si esaurisca
del tutto, evitando la perdita del riferimento assoluto degli encoder e
dei dati in memoria ritentiva del PLC.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Macchina accesa e alimentata durante la sostituzione (la batteria si
  sostituisce a caldo per non perdere i riferimenti).
- Competenza base elettrica.

## Componenti/materiali richiesti
- [[CMP - PD-17025 - Batteria tampone encoder]]

## Passi
1. Verificare che la macchina sia accesa e alimentata correttamente
   prima di iniziare.
2. Individuare il vano batteria tampone nell'armadio elettronico CNC.
3. Sostituire la batteria esausta con una nuova dello stesso tipo,
   rispettando la polarità.
4. Verificare a video che l'allarme di batteria scarica non sia più
   presente.
5. Annotare la data di sostituzione nel registro di manutenzione.

## Risultato atteso
Allarme di batteria scarica non più presente, nessuna perdita di
riferimento assoluto sugli assi dopo lo spegnimento/riaccensione
successivo.

## Risolve allarmi
- [[ALL - CNC-GX 4090 - Batteria tampone encoder scarica]]
- [[ALL - CNC-GX 5090 - Errore memoria ritentiva PLC]]

## Attenzione / sicurezza
Non spegnere mai la macchina prima di aver sostituito la batteria: la
perdita di alimentazione con batteria esausta causa la perdita dei
riferimenti assoluti degli assi.

## Fonte
- [[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]
- [[FONTE - Manuale - DX600 Uso e Manutenzione - Rev02]]
