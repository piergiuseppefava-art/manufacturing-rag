---
tipo: procedura
stato: bozza
affidabilita: ufficiale
verificato_da:
verificato_il:
lingua: it
macchine: ["GEN"]
fonte: "[[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]"
attivita: calibrazione
durata_stimata: 45 min
competenza: avanzata
tags: [pilot/da-verificare]
---

# PRO - Calibrare asse rotativo C - GEN

## Obiettivo
Ripristinare la precisione di posizionamento dell'asse rotativo C dopo un
drift di taratura o un intervento di manutenzione sul gruppo tavola.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Macchina in stato di sicurezza, assi in posizione di riferimento.
- Competenza avanzata su calibrazione assi CNC-GX.
- Comparatore o sistema di misura angolare di riferimento.

## Componenti/materiali richiesti
- [[CMP - PD-11020 - Motore torque asse C]]

## Passi
1. Portare l'asse C sullo zero macchina e verificare la ripetibilità con
   3 cicli di andata/ritorno.
2. Misurare lo scostamento angolare rispetto al riferimento con il
   comparatore.
3. Accedere ai parametri di taratura asse C nel menu tecnico CNC-GX e
   correggere l'offset misurato.
4. Ripetere la misura di ripetibilità per confermare la correzione.
5. Salvare i parametri e annotare la calibrazione nel registro macchina.

## Risultato atteso
Errore di posizionamento asse C entro la tolleranza di specifica su tutto
l'arco dei 360°, ripetibile su almeno 3 cicli consecutivi.

## Risolve allarmi
- [[ALL - CNC-GX 1501 - Errore posizionamento asse C]]

## Attenzione / sicurezza
Operare con protezioni chiuse dove possibile; se necessario operare a
protezioni aperte in modalità manuale a velocità ridotta, seguire la
procedura di sicurezza per accesso in area protetta.

## Fonte
- [[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]
- [[FONTE - Manuale - DX600 Uso e Manutenzione - Rev02]]
