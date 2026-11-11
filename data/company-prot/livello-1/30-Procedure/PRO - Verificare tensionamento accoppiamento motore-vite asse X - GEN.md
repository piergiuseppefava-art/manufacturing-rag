---
tipo: procedura
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]"
attivita: manutenzione
durata_stimata: 30 min
competenza: avanzata
tags: [pilot/da-verificare]
---

# PRO - Verificare tensionamento accoppiamento motore-vite asse X - GEN

## Obiettivo
Escludere o confermare un gioco meccanico nell'accoppiamento tra motore e
vite a ricircolo dell'asse X come causa di errore di inseguimento.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Macchina ferma, asse X in posizione centrale di corsa.
- Competenza avanzata meccanica.

## Componenti/materiali richiesti
- [[CMP - PD-10012 - Motore brushless asse X DX400]]
- [[CMP - PD-10013 - Motore brushless asse X DX600]]

## Passi
1. Accedere al vano dell'accoppiamento motore-vite asse X, in sicurezza.
2. Bloccare la vite a mano e verificare l'assenza di gioco angolare tra
   motore e vite ruotando delicatamente l'accoppiamento.
3. Se presente gioco, verificare la coppia di serraggio dei grani/viti di
   fissaggio dell'accoppiamento e riportarla al valore di specifica.
4. Richiudere il vano e ripetere un ciclo di movimento asse X a velocità
   crescente monitorando l'errore di inseguimento a video.

## Risultato atteso
Nessun gioco rilevabile nell'accoppiamento, errore di inseguimento asse X
rientrato entro tolleranza durante il ciclo di verifica.

## Risolve allarmi
- [[ALL - CNC-GX 1021 - Errore inseguimento asse X]]

## Attenzione / sicurezza
Operare con asse X fermo e in sicurezza meccanica prima di accedere al
vano accoppiamento.

## Fonte
- [[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]
- [[FONTE - Manuale - DX600 Uso e Manutenzione - Rev02]]
