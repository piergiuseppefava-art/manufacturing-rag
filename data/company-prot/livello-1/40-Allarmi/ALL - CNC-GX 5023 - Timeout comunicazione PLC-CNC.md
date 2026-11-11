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
codice_allarme: "5023"
gravita: bloccante
tags: [sottosistema/cnc-plc, pilot/da-verificare]
---

# ALL - CNC-GX 5023 - Timeout comunicazione PLC-CNC

## Significato
Il canale di comunicazione interno tra la parte CNC e la parte PLC della
piattaforma CNC-GX non riceve risposta entro il tempo di ciclo previsto:
la macchina va in arresto per non perdere sincronismo tra i due sistemi.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Sovraccarico del ciclo PLC per un programma macchina complesso o non
   ottimizzato dopo un aggiornamento.
2. Guasto hardware sulla scheda di comunicazione interna CNC-PLC.
3. Surriscaldamento dell'armadio elettronico CNC.

## Componenti spesso coinvolti
Nessuna nota Componente dedicata: l'eventuale scheda di comunicazione
interna CNC-PLC non è censita nel catalogo ricambi del pilot, richiede
assistenza specialistica sulla piattaforma CNC-GX.

## Diagnosi rapida
Controllare se il timeout compare sempre con lo stesso ciclo/programma o
in modo casuale: nel primo caso è probabile un problema di carico
ciclico, nel secondo un problema hardware o termico.

## Procedure risolutive
Nessuna procedura codificata: il caso collegato
[[CASO - 2024 - Timeout comunicazione PLC-CNC dopo aggiornamento programma]]
risulta ancora aperto, in attesa di conferma dell'ipotesi di sovraccarico
ciclo PLC prima di poter formalizzare una PRO.

## Casi risolti collegati
- [[CASO - 2024 - Timeout comunicazione PLC-CNC dopo aggiornamento programma]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
