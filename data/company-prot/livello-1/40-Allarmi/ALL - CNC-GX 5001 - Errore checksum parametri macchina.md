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
codice_allarme: "5001"
gravita: bloccante
tags: [sottosistema/cnc-plc, pilot/da-verificare]
---

# ALL - CNC-GX 5001 - Errore checksum parametri macchina

## Significato
Il CNC-GX rileva che il checksum di controllo dei parametri macchina
salvati in memoria non corrisponde a quello atteso: i parametri potrebbero
essere corrotti o alterati in modo non controllato.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Spegnimento non controllato della macchina durante un salvataggio
   parametri (mancanza rete, spegnimento da interruttore generale).
2. Modulo di memoria CNC con settore difettoso.
3. Modifica manuale di un parametro fuori dalle procedure previste.

## Componenti spesso coinvolti
Nessun componente fisico tipicamente sostituito: la causa più frequente è
uno spegnimento non controllato (vedi
[[CASO - 2023 - Errore checksum parametri dopo blackout]]), non un
guasto hardware. Un modulo di memoria CNC realmente difettoso non è
censito come nota Componente nel catalogo ricambi del pilot: richiede
assistenza specialistica sulla piattaforma CNC-GX.

## Diagnosi rapida
Verificare la data/ora dell'ultimo salvataggio parametri regolare prima
di procedere al ripristino da backup, per capire quanti dati recenti
andrebbero eventualmente persi.

## Procedure risolutive
- [[PRO - Ripristinare parametri macchina da backup - GEN]]

## Casi risolti collegati
- [[CASO - 2023 - Errore checksum parametri dopo blackout]]

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
