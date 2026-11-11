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
codice_allarme: "3535"
gravita: bloccante
tags: [sottosistema/pneumatica, pilot/da-verificare]
---

# ALL - CNC-GX 3535 - Perdita pressione circuito bloccaggio pallet

## Significato
Il pressostato del circuito pneumatico di bloccaggio pallet rileva un
calo di pressione durante la lavorazione, condizione non sicura per
proseguire il ciclo.

## Si presenta su
- [[MAC - DX400]]
- [[MAC - DX600]]

## Cause tipiche
1. Guarnizione del cilindro/pinza di bloccaggio pallet usurata.
2. Raccordo rapido del circuito pallet danneggiato o non innestato bene.
3. Caduta di pressione generale dell'impianto (vedi anche 3510).

## Componenti spesso coinvolti
Nessuna nota Componente dedicata: guarnizioni di cilindro/pinza e
raccordi rapidi rientrano nella minuteria standard, che per regola di
vault resta in distinta ricambi senza nota propria (vedi
`01-Regole-Vault.md`, sezione "Componente o gruppo?").

## Diagnosi rapida
Isolare il circuito pallet dal resto dell'impianto pneumatico e
verificare se mantiene la pressione a fermo macchina: cala = perdita
interna al circuito pallet.

## Procedure risolutive
Nessuna procedura codificata come nota a sé: l'intervento tipico
(sostituzione guarnizione o raccordo) è gestito come manutenzione
puntuale, non richiede una PRO strutturata.

## Casi risolti collegati
Nessun caso registrato per questo codice nel periodo 2023-2025 incluso nel
pilot.

## Fonte
- [[FONTE - Manuale - CNC-GX Elenco Allarmi - Rev05]]
