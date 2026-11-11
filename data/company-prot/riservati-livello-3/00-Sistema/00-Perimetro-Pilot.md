---
tipo: sistema
creato: 2026-07-25
stato: approvato
---

# Perimetro del Pilot — Company Brain

## Reparto e utenti
- Utenti primari: Service tecnico (8-15 persone)
- Utenti secondari: Ufficio ricambi
- Validatori: 2 tecnici senior (classificano le risposte AI: corretta / parziale / errata)
- Fuori scope: commerciali, post-vendita, clienti, portale esterno

## Famiglia macchina
- Centri di lavoro CNC 5 assi — modelli: [DA DEFINIRE: 2-3 modelli]
- Criterio di selezione: stesso controllo CNC, stessa architettura PLC,
  documentazione omogenea, alto parco installato

## Use case
- UC1 — Diagnosi allarmi CNC/PLC
- UC2 — Identificazione ricambi ed equivalenze
- UC3 — Procedure operative (calibrazione, regolazione, sostituzione)
- UC4 — Ricerca casi risolti per guasto o per macchina

## Corpus
- Manuali macchina dei modelli scelti (ultima rev. + precedente se sul parco)
- Manuale allarmi CNC/PLC della piattaforma scelta
- Distinte ricambi (export ERP)
- 20-30 procedure più usate
- 50-100 ticket ad alta qualità selezionati dai validatori
- FAQ e note tecniche esistenti
- Lingue: IT, EN

## Regole non negoziabili
1. Ogni risposta AI cita sempre le fonti (documento, revisione, pagina/sezione)
2. Nel corpus non entrano: listini, anagrafiche clienti complete, CAD custom riservati
3. Ticket anonimizzati (cliente → CLI-nnn)
4. LLM cloud con garanzie europee/GDPR — [ok IT ricevuto il: ____]

## Fuori scope esplicito (fase 2)
Altre famiglie macchina, altre lingue, integrazione API con ERP/CRM/ticket,
interpretazione schemi elettrici, conoscenza tacita dei senior, portale clienti.