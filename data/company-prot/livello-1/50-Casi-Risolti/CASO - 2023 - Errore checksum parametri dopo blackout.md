---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX400]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2023
seriale: DX400-2021-0015
cliente: CLI-011
esito: risolto
tags: [sintomo/errore-software, pilot/da-verificare]
---

# CASO - 2023 - Errore checksum parametri dopo blackout

## Macchina
- [[MAC - DX400]]
- Seriale: DX400-2021-0015

## Sintomo riportato
Dopo un blackout elettrico di stabilimento durante il funzionamento, alla
riaccensione il CNC-GX segnala errore di checksum parametri macchina.

## Diagnosi
Spegnimento non controllato confermato dal cliente (mancanza rete
durante ciclo attivo). Parametri macchina risultati non integri al
controllo checksum, coerente con un salvataggio interrotto a metà.

## Allarme/i coinvolti
- [[ALL - CNC-GX 5001 - Errore checksum parametri macchina]]

## Componenti coinvolti
Nessun componente sostituito: la causa era uno spegnimento non
controllato, risolta con ripristino parametri da backup, non un guasto
hardware.

## Soluzione applicata
Ripristino da ultimo backup disponibile (di 3 giorni prima), verifica a
campione delle origini pezzo e delle corse software, ripristino di 2
origini pezzo modificate nei 3 giorni successivi al backup recuperandole
manualmente dai report di produzione del cliente.

## Procedura di riferimento
- [[PRO - Ripristinare parametri macchina da backup - GEN]]

## Esito
Risolto. Macchina ripristinata e verificata funzionante.

## Note per casi futuri
Consigliato al cliente un backup parametri più frequente (giornaliero
anziché settimanale) proprio per ridurre la finestra di dati potenzialmente
da recuperare manualmente in caso di blackout.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
