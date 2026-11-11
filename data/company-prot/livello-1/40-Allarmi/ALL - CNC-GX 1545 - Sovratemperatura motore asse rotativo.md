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
codice_allarme: "1545"
gravita: degradante
tags: [sottosistema/assi-rotativi, pilot/da-verificare]
---

# ALL - CNC-GX 1545 - Sovratemperatura motore asse rotativo

## Significato
La sonda termica integrata nel motore torque di un asse rotativo (C o B)
segnala una temperatura superiore alla soglia di allarme.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Cicli di lavoro con movimenti continui dell'asse rotativo oltre il
   ciclo di lavoro nominale del motore (uso fuori specifica).
2. Ventilazione del vano motore ostruita da trucioli o polvere.
3. Riduttore con attrito anomalo che aumenta il carico termico sul motore.

## Componenti spesso coinvolti
- [[CMP - PD-11020 - Motore torque asse C]]
- [[CMP - PD-11035 - Riduttore epicicloidale asse rotativo B]] (un
  riduttore con attrito anomalo aumenta il carico termico sul motore
  associato, vedi Cause tipiche)

## Diagnosi rapida
Verificare il ciclo di lavoro effettivo del programma pezzo rispetto al
ciclo nominale prima di intervenire sul motore o sul riduttore.

## Procedure risolutive
Nessuna procedura di sostituzione ricambio codificata: il contenimento
tipico è di processo (ridurre il ciclo di lavoro continuo dell'asse
rotativo entro il ciclo nominale, vedi Diagnosi rapida), non un intervento
di ricambio.

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
