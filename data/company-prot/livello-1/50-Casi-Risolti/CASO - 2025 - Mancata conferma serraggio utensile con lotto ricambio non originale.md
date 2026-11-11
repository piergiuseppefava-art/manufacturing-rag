---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX600]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2025
seriale: DX600-2023-0041
cliente: CLI-004
esito: workaround
tags: [sintomo/errore-software, pilot/da-verificare]
---

# CASO - 2025 - Mancata conferma serraggio utensile con lotto ricambio non originale

## Macchina
- [[MAC - DX600]]
- Seriale: DX600-2023-0041

## Sintomo riportato
Allarme di mancata conferma serraggio utensile sistematico, ma solo per
un sottoinsieme di portautensili del parco cliente, tutti acquistati
recentemente da un fornitore diverso da quello abituale.

## Diagnosi
Seguita la procedura ufficiale: pulizia coni mandrino e utensile, nessun
miglioramento sui portautensili del lotto sospetto. Confrontando le quote
del cono con un calibro, rilevata una tolleranza al limite superiore
dell'ammesso sui portautensili del nuovo fornitore, sufficiente a
ritardare la commutazione del sensore di conferma serraggio oltre il
tempo previsto dal ciclo standard.

## Allarme/i coinvolti
- [[ALL - CNC-GX 2025 - Mancata conferma serraggio utensile]]

## Componenti coinvolti
- [[CMP - PD-12011 - Elettromandrino 15000 rpm DX600]]

## Soluzione applicata
In attesa di una verifica strutturale col fornitore utensili del
cliente, il PLC-GX è stato impostato (parametro macchina, entro i limiti
ammessi dal manuale) con un tempo di attesa conferma serraggio
leggermente più lungo, sufficiente ad assorbire il ritardo di
commutazione senza generare falsi allarmi.

## Procedura di riferimento
- [[PRO - Verificare serraggio utensile mandrino - GEN]]

## Esito
Workaround applicato: allarme non più presente con il nuovo tempo di
attesa impostato. Il cliente è stato informato di verificare le
tolleranze dei portautensili con il proprio fornitore.

## Note per casi futuri
⚠️ Informazione non presente nel manuale allarmi CNC-GX (Rev05): il
manuale elenca sporco/danneggiamento dei coni tra le cause tipiche, ma
non menziona la possibilità che portautensili di terze parti, pur
nominalmente conformi, abbiano tolleranze al limite che ritardano la
conferma di serraggio. Utile chiedere sempre al cliente se ha introdotto
di recente portautensili di un fornitore diverso, prima di procedere con
la sola pulizia dei coni.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
