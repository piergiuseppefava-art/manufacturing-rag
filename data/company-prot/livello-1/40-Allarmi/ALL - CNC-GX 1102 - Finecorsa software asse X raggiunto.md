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
codice_allarme: "1102"
gravita: degradante
tags: [sottosistema/assi-lineari, pilot/da-verificare]
---

# ALL - CNC-GX 1102 - Finecorsa software asse X raggiunto

## Significato
Il CNC ha rilevato che l'asse X ha raggiunto il limite software di corsa
configurato per il modello macchina e ha bloccato il movimento in quella
direzione, prima di raggiungere il finecorsa meccanico.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Programma pezzo con quota fuori dall'area di lavoro della macchina.
2. Origine pezzo (zero macchina) impostata in modo errato.
3. Corse software configurate in modo non coerente col modello macchina
   dopo un ripristino parametri.

## Componenti spesso coinvolti
Nessun componente fisico tipicamente coinvolto: le cause sono di
programma/configurazione (quota fuori area di lavoro, origine pezzo,
corse software), non un guasto meccanico o elettrico.

## Diagnosi rapida
Verificare la quota programmata rispetto all'origine pezzo attiva prima di
mettere in dubbio la configurazione dei finecorsa software.

## Procedure risolutive
Nessuna procedura Service codificata: la correzione è tipicamente in capo
a chi programma il pezzo (quota o origine pezzo errata), non un intervento
di manutenzione sulla macchina.

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot: si tratta tipicamente di un errore di programmazione risolto a
bordo macchina senza apertura di un ticket Service.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
