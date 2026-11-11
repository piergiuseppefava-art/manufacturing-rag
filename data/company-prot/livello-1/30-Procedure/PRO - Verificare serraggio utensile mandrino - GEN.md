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
durata_stimata: 10 min
competenza: base
tags: [pilot/da-verificare]
---

# PRO - Verificare serraggio utensile mandrino - GEN

## Obiettivo
Verificare la corretta pulizia e funzionalità dell'attacco mandrino dopo
un mancato riconoscimento di serraggio utensile.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Mandrino accessibile in sicurezza, macchina in stato di cambio
  utensile manuale.
- Competenza base meccanica.

## Componenti/materiali richiesti
- [[CMP - PD-12010 - Elettromandrino 12000 rpm DX400]]
- [[CMP - PD-12011 - Elettromandrino 15000 rpm DX600]]

## Passi
1. Rimuovere l'utensile e ispezionare visivamente il cono mandrino e il
   cono utensile per sporco, trucioli o danneggiamenti.
2. Pulire entrambi i coni con panno pulito e, se necessario, aria
   compressa.
3. Rimontare l'utensile e ripetere il ciclo di serraggio.
4. Se la conferma di serraggio non arriva ancora, verificare la pressione
   del pacco molle di serraggio.
5. Se il problema persiste, verificare l'allineamento del sensore di
   conferma serraggio.

## Risultato atteso
Conferma di serraggio utensile ottenuta correttamente entro il tempo
previsto dopo la pulizia dei coni.

## Risolve allarmi
- [[ALL - CNC-GX 2025 - Mancata conferma serraggio utensile]]

## Attenzione / sicurezza
Non forzare mai l'inserimento di un utensile con cono danneggiato:
sostituirlo prima di rimontarlo in macchina.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
