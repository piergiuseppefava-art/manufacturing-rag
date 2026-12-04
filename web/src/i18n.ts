// Interface texts in Italian and English. The answers themselves are not
// translated here: the API replies in the language of the question.

import { useEffect, useState } from "react";

export type Lang = "it" | "en";

export const LANGS: Lang[] = ["it", "en"];

const it = {
  pageTitle: "Synapse · Chiedi ai documenti aziendali",
  langSwitch: "Lingua dell'interfaccia",
  langName: { it: "Italiano", en: "Inglese" },
  statusEyebrow: "Documenti di una ditta fittizia",
  intro:
    "Ciao. Chiedimi qualcosa sui documenti aziendali: manuali, procedure, allarmi, ricambi. Ogni risposta cita il documento e la sezione da cui arriva.",
  suggestionsLabel: "Domande suggerite",
  // The last one of levels 1 and 2 asks for a document of the other level;
  // the last one of level 3 is not in any document.
  suggestions: {
    1: [
      "Ogni quante ore va cambiato l'olio della centralina sul DX400?",
      "Cosa vuol dire l'allarme 3050?",
      "Quanto devo aspettare dopo aver aperto il sezionatore?",
      "Qual è il lead time del cuscinetto PD-12030?",
    ],
    2: [
      "Qual è la scorta minima dei cuscinetti anteriori mandrino PD-12030?",
      "Il PD-15099 si può ancora ordinare?",
      "Entro quanti giorni il cliente può restituire un ricambio?",
      "Cosa vuol dire l'allarme 3050?",
    ],
    3: [
      "Quali ticket del Service sono ancora aperti?",
      "Cosa vuol dire l'allarme 3050?",
      "Il PD-15099 si può ancora ordinare?",
      "Quanto ha fatturato l'azienda nel 2025?",
    ],
  },
  newChat: "Nuova conversazione",
  searching: "Cerco nei documenti…",
  searchingSlow: "Cerco nei documenti… può volerci ancora qualche secondo",
  revision: "rev.",
  statusTag: {
    not_found: "Non trovato",
    unverified: "Risposta non verificata",
    refused: "Richiesta rifiutata",
    failed: "Risposta non disponibile",
  },
  problemTag: {
    blocked: "Richiesta bloccata",
    "rate-limit": "Troppe domande",
    "no-access": "Accesso revocato",
    unavailable: "Servizio non disponibile",
  },
  problemText: {
    blocked: "La domanda è stata fermata dai controlli di sicurezza e non è arrivata ai documenti.",
    "rate-limit": "Hai fatto troppe domande in poco tempo. Aspetta un minuto e riprova.",
    "no-access": "Il tuo utente non ha più un livello di accesso assegnato.",
    unavailable: "Il servizio delle risposte non risponde. Riprova tra poco.",
  },
  metaCached: "dalla cache",
  understoodAs: "Ho inteso:",
  metaReference: "rif.",
  sourcesLabel: "Fonti citate nella risposta",
  placeholder: "Fai una domanda sui documenti…",
  inputLabel: "La tua domanda",
  send: "Invia domanda",
  hint: "Ogni risposta cita il documento da cui arriva.",
  level: "Livello",
  levelName: { 1: "Service tecnico", 2: "Ufficio ricambi", 3: "Accesso completo" },
  levelScope: {
    1: "Legge i documenti del service tecnico e quelli comuni",
    2: "Legge i documenti dell'ufficio ricambi e quelli comuni",
    3: "Legge tutti i documenti",
  },
  signOut: "Esci",
  loginEyebrow: "Accesso riservato",
  loginTitle: "Accedi ai documenti aziendali",
  loginCopy:
    "Ogni utente ha un livello di accesso: le risposte usano solo i documenti che quel livello può leggere.",
  loginEmail: "Email",
  loginPassword: "Password",
  loginSubmit: "Accedi",
  loginBusy: "Accesso in corso…",
  loginErrors: {
    invalid: "Email o password non corretti.",
    unconfirmed: "Questa email non è ancora stata confermata.",
    failed: "Accesso non riuscito. Riprova tra poco.",
  },
  unconfiguredTitle: "Login non configurato",
  unconfiguredCopy:
    "Manca il file web/.env con l'indirizzo e la chiave pubblica del progetto Supabase: vedi web/.env.example.",
  noAccessTitle: "Nessun livello assegnato",
  noAccessCopy:
    "Il tuo utente esiste, ma un amministratore non gli ha ancora assegnato un livello di accesso.",
  unreachableTitle: "Server non raggiungibile",
  unreachableCopy: "L'accesso è riuscito, ma il servizio delle risposte non risponde.",
  retry: "Riprova",
  orbLabels: ["Manuali", "Procedure", "Allarmi", "Ricambi", "Componenti", "Schede tecniche"],
};

const en: typeof it = {
  pageTitle: "Synapse · Ask the company documents",
  langSwitch: "Interface language",
  langName: { it: "Italian", en: "English" },
  statusEyebrow: "Documents of a fictitious company",
  intro:
    "Hi. Ask me anything about the company documents: manuals, procedures, alarms, spare parts. Every answer cites the document and section it comes from.",
  suggestionsLabel: "Suggested questions",
  suggestions: {
    1: [
      "How often should the hydraulic unit oil be changed on the DX400?",
      "What does alarm 3050 mean?",
      "How long must I wait after opening the main disconnector?",
      "What is the lead time of bearing PD-12030?",
    ],
    2: [
      "What is the minimum stock of the front spindle bearings PD-12030?",
      "Can PD-15099 still be ordered?",
      "Within how many days can a customer return a spare part?",
      "What does alarm 3050 mean?",
    ],
    3: [
      "Which Service tickets are still open?",
      "What does alarm 3050 mean?",
      "Can PD-15099 still be ordered?",
      "What was the company's revenue in 2025?",
    ],
  },
  newChat: "New conversation",
  searching: "Searching the documents…",
  searchingSlow: "Searching the documents… this can take a few more seconds",
  revision: "rev.",
  statusTag: {
    not_found: "Not found",
    unverified: "Unverified answer",
    refused: "Request declined",
    failed: "Answer unavailable",
  },
  problemTag: {
    blocked: "Request blocked",
    "rate-limit": "Too many questions",
    "no-access": "Access revoked",
    unavailable: "Service unavailable",
  },
  problemText: {
    blocked: "The question was stopped by the security checks and never reached the documents.",
    "rate-limit": "Too many questions in a short time. Wait a minute and try again.",
    "no-access": "Your user no longer has an access level assigned.",
    unavailable: "The answering service is not responding. Try again shortly.",
  },
  metaCached: "from cache",
  understoodAs: "Understood as:",
  metaReference: "ref.",
  sourcesLabel: "Sources cited in the answer",
  placeholder: "Ask a question about the documents…",
  inputLabel: "Your question",
  send: "Send question",
  hint: "Every answer cites the document it comes from.",
  level: "Level",
  levelName: { 1: "Technical service", 2: "Spare parts office", 3: "Full access" },
  levelScope: {
    1: "Reads the technical service documents and the shared ones",
    2: "Reads the spare parts office documents and the shared ones",
    3: "Reads every document",
  },
  signOut: "Sign out",
  loginEyebrow: "Restricted access",
  loginTitle: "Sign in to the company documents",
  loginCopy:
    "Every user has an access level: answers only use the documents that level may read.",
  loginEmail: "Email",
  loginPassword: "Password",
  loginSubmit: "Sign in",
  loginBusy: "Signing in…",
  loginErrors: {
    invalid: "Wrong email or password.",
    unconfirmed: "This email has not been confirmed yet.",
    failed: "Sign-in failed. Try again shortly.",
  },
  unconfiguredTitle: "Login not configured",
  unconfiguredCopy:
    "The file web/.env with the Supabase project address and public key is missing: see web/.env.example.",
  noAccessTitle: "No access level assigned",
  noAccessCopy: "Your user exists, but an administrator has not assigned it an access level yet.",
  unreachableTitle: "Server unreachable",
  unreachableCopy: "Sign-in worked, but the answering service is not responding.",
  retry: "Try again",
  orbLabels: ["Manuals", "Procedures", "Alarms", "Spare parts", "Components", "Datasheets"],
};

export type Strings = typeof it;

export const STRINGS: Record<Lang, Strings> = { it, en };

const STORAGE_KEY = "synapse.lang";

function initialLang(): Lang {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === "it" || saved === "en") return saved;
  } catch {
    // Private windows may block storage: fall through to the browser language.
  }
  return window.navigator.language.toLowerCase().startsWith("it") ? "it" : "en";
}

/** The chosen language (remembered across visits) and its texts. */
export function useLang() {
  const [lang, setLang] = useState<Lang>(initialLang);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = STRINGS[lang].pageTitle;
    try {
      window.localStorage.setItem(STORAGE_KEY, lang);
    } catch {
      // Not remembered, nothing else to do.
    }
  }, [lang]);

  return { lang, setLang, t: STRINGS[lang] };
}
