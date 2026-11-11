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
durata_stimata: 45 min
competenza: avanzata
tags: [pilot/da-verificare]
---

# PRO - Diagnosticare errore encoder mandrino - GEN

## Obiettivo
Identificare la causa (cablaggio, contaminazione, encoder guasto) di un
errore di segnale encoder mandrino.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Mandrino fermo e in sicurezza.
- Competenza avanzata elettrica/meccanica.

## Componenti/materiali richiesti
- [[CMP - PD-12040 - Sensore encoder mandrino]]

## Passi
1. Verificare a video la stabilità del segnale encoder nella pagina
   diagnostica assi/mandrino del CNC-GX.
2. Ispezionare il connettore encoder per ossidazione, umidità o infiltrazioni
   di lubrorefrigerante.
3. Se il connettore è pulito e integro, verificare la continuità del
   cavo encoder con multimetro.
4. Se cablaggio e connettore risultano integri, sospettare un guasto
   interno dell'encoder e procedere alla sostituzione.
5. Dopo l'intervento, ripetere un ciclo di rotazione mandrino a regime
   crescente verificando la stabilità del segnale.

## Risultato atteso
Segnale encoder stabile su tutto il range di rotazione, allarme non più
presente dopo un ciclo completo di verifica.

## Risolve allarmi
- [[ALL - CNC-GX 2066 - Errore encoder mandrino]]

## Attenzione / sicurezza
Non operare sul mandrino in rotazione: attendere sempre l'arresto
completo prima di ispezionare cablaggi o connettori.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
