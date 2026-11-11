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

# PRO - Calibrare asse rotativo B - GEN

## Obiettivo
Ripristinare la precisione di posizionamento dell'asse rotativo B dopo un
drift di taratura o un intervento sul riduttore/motore torque.

## Si applica a
- [[MAC - DX400]]
- [[MAC - DX600]]

## Prerequisiti
- Macchina in stato di sicurezza, asse B in posizione di riferimento.
- Competenza avanzata su calibrazione assi CNC-GX.
- Comparatore o sistema di misura angolare di riferimento.

## Componenti/materiali richiesti
- [[CMP - PD-11035 - Riduttore epicicloidale asse rotativo B]]

## Passi
1. Portare l'asse B sullo zero macchina e verificare la ripetibilità con
   3 cicli di andata/ritorno sui finecorsa software ±110°.
2. Misurare lo scostamento angolare rispetto al riferimento.
3. Accedere ai parametri di taratura asse B nel menu tecnico CNC-GX e
   correggere l'offset misurato.
4. Ripetere la misura di ripetibilità per confermare la correzione.
5. Salvare i parametri e annotare la calibrazione nel registro macchina.

## Risultato atteso
Errore di posizionamento asse B entro la tolleranza di specifica su tutta
l'escursione, ripetibile su almeno 3 cicli consecutivi.

## Risolve allarmi
- [[ALL - CNC-GX 1512 - Errore posizionamento asse B]]

## Attenzione / sicurezza
Prestare attenzione all'ingombro variabile della testa durante il
movimento manuale dell'asse B: verificare che l'area sia libera prima di
ogni comando.

## Fonte
- [[FONTE - Manuale - DX400 Uso e Manutenzione - Rev03]]
- [[FONTE - Manuale - DX600 Uso e Manutenzione - Rev02]]
