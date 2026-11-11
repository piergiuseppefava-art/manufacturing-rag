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
codice_allarme: "4090"
gravita: avviso
tags: [sottosistema/elettrico, pilot/da-verificare]
---

# ALL - CNC-GX 4090 - Batteria tampone encoder scarica

## Significato
La tensione della batteria tampone che mantiene la posizione assoluta
degli encoder assi durante lo spegnimento macchina è scesa sotto la
soglia minima. Se la batteria si esaurisce del tutto, gli assi perdono il
riferimento assoluto e serve un ripristino origini.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Fine vita naturale della batteria tampone (durata media alcuni anni).
2. Macchina rimasta spenta a lungo senza alimentazione di mantenimento.

## Componenti spesso coinvolti
- [[CMP - PD-17025 - Batteria tampone encoder]]

## Diagnosi rapida
Programmare la sostituzione appena possibile: l'allarme è un preavviso,
non richiede fermo macchina immediato ma non va ignorato a lungo.

## Procedure risolutive
- [[PRO - Sostituire batteria tampone encoder - GEN]]

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot: la sostituzione preventiva descritta nella procedura collegata è
finora sempre stata eseguita prima che l'allarme generasse un ticket
Service.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
