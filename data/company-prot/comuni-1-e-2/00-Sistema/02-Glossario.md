---
tipo: sistema
stato: bozza
creato: 2026-07-25
---

# Glossario del Vault

Ogni tag nuovo o termine tecnico ambiguo va spiegato qui in una riga,
prima di essere usato nelle note.


## Sottosistemi (vocabolario PROVVISORIO — non validato con tecnici)

- mandrino          → mandrino, cambio utensile automatico, attacco utensile
- assi-lineari      → assi X/Y/Z, guide, viti a ricircolo, motori assi lineari
- assi-rotativi     → tavola rotativa, asse C/A/B, testa birotativa
- cnc-plc           → controllo numerico, logica PLC, parametri macchina
- hmi-software      → interfaccia operatore, software macchina, allarmi a video
- idraulica         → centralina idraulica, cilindri, valvole idrauliche
- pneumatica        → circuito aria compressa, elettrovalvole pneumatiche
- lubrificazione    → centralina lubrificazione, punti di ingrassaggio
- elettrico         → quadro elettrico, cablaggi, sensori, encoder
- struttura         → basamento, carter, protezioni, sicurezze meccaniche
- sicurezza         → barriere, finecorsa di sicurezza, arresto emergenza

⚠️ STATO: provvisorio, in attesa di validazione con Service tecnico.
Non usare per decisioni commerciali o comunicazioni al cliente finché non è confermato.

### Tag `#sottosistema/*` (usati sulle note Allarme)
Le note Allarme non hanno un campo frontmatter `sottosistema` dedicato
(a differenza dei Componenti): per poterle raggruppare in
`HUB - Allarmi per sottosistema` si usano gli stessi valori della lista
sopra come tag. Solo i sottosistemi che hanno effettivamente allarmi nel
pilot sono usati come tag (7 su 11):

- #sottosistema/assi-lineari  → allarmi di assi X/Y/Z, guide, viti a ricircolo, motori assi lineari
- #sottosistema/assi-rotativi → allarmi di tavola rotativa, asse C/B, testa birotativa
- #sottosistema/mandrino      → allarmi di mandrino, cambio utensile automatico, attacco utensile
- #sottosistema/idraulica     → allarmi di centralina idraulica, cilindri, valvole idrauliche
- #sottosistema/pneumatica    → allarmi di circuito aria compressa, elettrovalvole pneumatiche
- #sottosistema/elettrico     → allarmi di quadro elettrico, cablaggi, sensori, encoder
- #sottosistema/cnc-plc       → allarmi di controllo numerico, logica PLC, parametri macchina

## Sintomi (vocabolario da `01-Regole-Vault.md`, usato come tag sulle note Caso)

Tag `#sintomo/*` applicati sulle note Caso per raggrupparle in
`HUB - Casi per sintomo`. Valori radice definiti nella sezione
"Vocabolari controllati" di `01-Regole-Vault.md`; solo quelli
effettivamente comparsi in un caso registrato sono usati come tag (6 su 7
— manca ancora "rumore", nessun caso registrato finora):

- #sintomo/vibrazione       → vibrazione percepita o rilevata durante la lavorazione
- #sintomo/precisione       → errore di posizionamento o di quota fuori tolleranza
- #sintomo/blocco           → macchina o asse bloccato, ciclo non avviabile
- #sintomo/surriscaldamento → temperatura anomala di un componente o di un fluido
- #sintomo/perdita          → perdita di fluido (olio, aria) da un circuito
- #sintomo/errore-software  → allarme o comportamento anomalo di origine CNC/PLC/programma

## Piattaforme CNC/PLC
(da compilare)

## Piattaforme CNC/PLC
(da compilare)




## Termini tecnici interni
(da compilare quando emergono durante l'import)