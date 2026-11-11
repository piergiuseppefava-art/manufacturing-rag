---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX600]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2024
seriale: DX600-2021-0007
cliente: CLI-006
esito: risolto
tags: [sintomo/blocco, pilot/da-verificare]
---

# CASO - 2024 - Emergenza non resettabile per barriera fuori sede

## Macchina
- [[MAC - DX600]]
- Seriale: DX600-2021-0007

## Sintomo riportato
Macchina in stato di emergenza non resettabile dopo un intervento di
pulizia straordinaria, nessun fungo di emergenza risultava premuto a
un primo controllo visivo.

## Diagnosi
Consultata la pagina diagnostica ingressi di sicurezza del CNC-GX:
identificato un ingresso relativo a una barriera fotoelettrica lato
posteriore macchina, area poco frequentata e non ispezionata al primo
controllo. La barriera risultava leggermente disallineata, probabilmente
urtata durante le operazioni di pulizia.

## Allarme/i coinvolti
- [[ALL - CNC-GX 5067 - Emergenza attiva non resettabile]]

## Componenti coinvolti
Nessun componente sostituito: la barriera fotoelettrica è stata
riallineata, non sostituita, e non è comunque censita come nota
Componente nel catalogo ricambi del pilot.

## Soluzione applicata
Riallineamento della barriera fotoelettrica lato posteriore e verifica
del segnale di sicurezza tornato attivo.

## Procedura di riferimento
- [[PRO - Resettare emergenza non resettabile - GEN]]

## Esito
Risolto. Reset generale eseguito con successo dopo il riallineamento.

## Note per casi futuri
La pagina diagnostica ingressi di sicurezza è sempre il punto di partenza
più veloce: un controllo visivo generico senza consultarla rischia di
non individuare protezioni in zone poco frequentate della macchina.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
