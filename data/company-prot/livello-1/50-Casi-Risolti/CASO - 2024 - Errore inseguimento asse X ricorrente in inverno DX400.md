---
tipo: caso
stato: bozza
affidabilita: esperienza
verificato_da:
verificato_il:
lingua: it
macchine: ["[[MAC - DX400]]"]
fonte: "[[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]"
anno: 2024
seriale: DX400-2021-0028
cliente: CLI-002
esito: workaround
tags: [sintomo/errore-software, pilot/da-verificare]
---

# CASO - 2024 - Errore inseguimento asse X ricorrente in inverno DX400

## Macchina
- [[MAC - DX400]]
- Seriale: DX400-2021-0028

## Sintomo riportato
Errore di inseguimento asse X ricorrente solo nelle prime ore del turno
mattutino nei mesi invernali, con officina non riscaldata durante la
notte. L'errore spariva dopo circa un'ora di funzionamento della
macchina.

## Diagnosi
Seguita la procedura ufficiale: verificato l'accoppiamento motore-vite,
nessun gioco rilevato. Verificata la vite a ricircolo, nessuna anomalia.
Solo a seguito di più interventi si è notato che il fenomeno era legato
alla temperatura ambiente: il grasso della guida lineare, a temperature
sotto i 10°C, aumenta di viscosità e genera un attrito sufficiente a far
scattare l'errore di inseguimento nei primi movimenti a freddo.

## Allarme/i coinvolti
- [[ALL - CNC-GX 1021 - Errore inseguimento asse X]]

## Componenti coinvolti
- [[CMP - PD-10012 - Motore brushless asse X DX400]]

## Soluzione applicata
Nessun ricambio sostituito. Concordato con il cliente un ciclo di
riscaldamento assi (movimento a bassa velocità su tutta la corsa per
5-10 minuti) prima dell'avvio produzione nei mesi freddi, come da
indicazione informale di un tecnico Service con esperienza su casi
simili in altri stabilimenti.

## Procedura di riferimento
- [[PRO - Verificare tensionamento accoppiamento motore-vite asse X - GEN]]

## Esito
Workaround applicato con successo: l'errore non si è più ripresentato
seguendo il ciclo di riscaldamento prima dell'avvio in stagione fredda.

## Note per casi futuri
⚠️ Informazione non presente nel manuale ufficiale DX400 (Rev03): il
manuale non menziona una sensibilità alla temperatura ambiente per il
lubrificante delle guide lineari, né prevede un ciclo di riscaldamento
assi. Questa nota documenta un'esperienza di campo che contraddice
implicitamente la sola diagnosi meccanica prevista dalla procedura
ufficiale — va considerata un'ipotesi aggiuntiva da verificare, prima di
smontare l'accoppiamento motore-vite, quando il sintomo compare solo in
condizioni di avvio a freddo in ambiente non riscaldato.

## Fonte
- [[FONTE - Ticket-export - Casi Service 2023-2025 - Rev2026-01]]
