import { useEffect, useRef, useState } from "react";

import { ask, type Answer, type Problem, type Source } from "./api";
import { signOut, type Level } from "./auth";
import type { ChatPhase } from "./chat-orb";
import type { Lang, Strings } from "./i18n";

type Message =
  | { id: number; role: "user"; text: string }
  | { id: number; role: "ai"; answer: Answer }
  | { id: number; role: "ai"; problem: Problem; reference: string | null };

type NewMessage = Message extends infer M ? (M extends Message ? Omit<M, "id"> : never) : never;

type SendState = "idle" | "sending" | "sent";

const SENT_FLASH_MS = 500;
const SETTLE_HOLD_MS = 1300;
const SLOW_AFTER_MS = 8000;
// Same limit as the API (ChatRequest in models.py).
const MAX_QUESTION_LENGTH = 2000;

function sourceLabel(source: Source, t: Strings): string {
  const name = source.doc_code ?? source.title;
  return source.revision ? `${name} · ${t.revision} ${source.revision}` : name;
}

function sourcePlace(source: Source, lang: Lang): string {
  const parts: string[] = [];
  if (source.section) {
    // Notes repeat their title as the first heading: "Title > Heading".
    const prefix = `${source.title} > `;
    parts.push(
      source.section.startsWith(prefix) ? source.section.slice(prefix.length) : source.section,
    );
  }
  if (source.page_start !== null) {
    const pages =
      source.page_end !== null && source.page_end !== source.page_start
        ? `${source.page_start}–${source.page_end}`
        : `${source.page_start}`;
    parts.push(`${lang === "it" ? "pag." : "p."} ${pages}`);
  }
  return parts.join(", ");
}

type SourceGroup = { numbers: number[]; label: string; place: string; source: Source };

/** One chip per place in a document: passages from the same place share it. */
function groupSources(sources: Source[], lang: Lang, t: Strings): SourceGroup[] {
  const groups = new Map<string, SourceGroup>();
  for (const source of sources) {
    const label = sourceLabel(source, t);
    const place = sourcePlace(source, lang);
    const key = `${source.file}|${label}|${place}`;
    const group = groups.get(key);
    if (group) group.numbers.push(source.number);
    else groups.set(key, { numbers: [source.number], label, place, source });
  }
  return [...groups.values()];
}

/** "1", "1–5" or "1, 3, 4". */
function numberList(numbers: number[]): string {
  const consecutive = numbers.every((n, i) => i === 0 || n === numbers[i - 1] + 1);
  return numbers.length > 2 && consecutive
    ? `${numbers[0]}–${numbers[numbers.length - 1]}`
    : numbers.join(", ");
}

// "[2]" or "[1, 3]": the numbers of the sources a statement relies on.
const CITATION = /\[(\d+(?:\s*,\s*\d+)*)\]/g;

/** The answer text, with each citation pointing at its source chip. */
function CitedText({
  text,
  numbers,
  onPoint,
}: {
  text: string;
  numbers: Set<number>;
  onPoint: (number: number | null) => void;
}) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(CITATION)) {
    const cited = match[1].split(",").map((n) => Number(n.trim()));
    // Left as plain text unless every number has a source to point at.
    if (!cited.every((n) => numbers.has(n))) continue;
    parts.push(text.slice(last, match.index));
    cited.forEach((n, i) => {
      parts.push(
        <button
          key={`${match.index}-${n}`}
          type="button"
          className="syn-cite"
          onMouseEnter={() => onPoint(n)}
          onMouseLeave={() => onPoint(null)}
          onFocus={() => onPoint(n)}
          onBlur={() => onPoint(null)}
        >
          {i === 0 ? "[" : ""}
          {n}
          {i === cited.length - 1 ? "]" : ","}
        </button>,
      );
      if (i < cited.length - 1) parts.push(" ");
    });
    last = match.index + match[0].length;
  }
  parts.push(text.slice(last));
  return <>{parts}</>;
}

function SourceChip({ group, pointed }: { group: SourceGroup; pointed: boolean }) {
  const { source } = group;
  const content = (
    <>
      <span className="syn-chat-chip-dot" aria-hidden="true" />
      <span className="syn-chat-chip-entity">
        [{numberList(group.numbers)}] {group.label}
      </span>
      {group.place ? <span className="syn-chat-chip-instance">{group.place}</span> : null}
    </>
  );
  const className = `syn-chat-chip${pointed ? " is-pointed" : ""}`;
  // The tooltip gives what the chip shortens: full title and file name.
  const title = source.title === source.file ? source.file : `${source.title} (${source.file})`;
  return source.url ? (
    <a className={className} href={source.url} target="_blank" rel="noreferrer" title={title}>
      {content}
    </a>
  ) : (
    <span className={className} title={title}>
      {content}
    </span>
  );
}

function AnswerBubble({ answer, lang, t }: { answer: Answer; lang: Lang; t: Strings }) {
  const [pointed, setPointed] = useState<number | null>(null);
  const numbers = new Set(answer.sources.map((s) => s.number));
  const seconds = new Intl.NumberFormat(lang, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  }).format(answer.processing_time_ms / 1000);
  const meta = [
    `${seconds} s`,
    answer.cached ? t.metaCached : null,
    answer.model_used,
    `${t.metaReference} ${answer.reference}`,
  ].filter(Boolean);

  return (
    <div className="syn-chat-row syn-chat-row-ai">
      {answer.interpreted_as ? (
        <p className="syn-chat-understood">
          {t.understoodAs} <q>{answer.interpreted_as}</q>
        </p>
      ) : null}
      <div className={`syn-chat-bubble syn-chat-bubble-ai is-${answer.status}`}>
        {answer.status !== "answered" ? (
          <span className="syn-chat-tag">{t.statusTag[answer.status]}</span>
        ) : null}
        <CitedText text={answer.response} numbers={numbers} onPoint={setPointed} />
      </div>
      {answer.sources.length > 0 ? (
        <div className="syn-chat-chips" aria-label={t.sourcesLabel}>
          {groupSources(answer.sources, lang, t).map((group) => (
            <SourceChip
              key={group.numbers[0]}
              group={group}
              pointed={pointed !== null && group.numbers.includes(pointed)}
            />
          ))}
        </div>
      ) : null}
      <p className="syn-chat-meta">{meta.join(" · ")}</p>
    </div>
  );
}

function ProblemBubble({
  problem,
  reference,
  t,
}: {
  problem: Problem;
  reference: string | null;
  t: Strings;
}) {
  return (
    <div className="syn-chat-row syn-chat-row-ai">
      <div className="syn-chat-bubble syn-chat-bubble-ai is-problem" role="alert">
        <span className="syn-chat-tag">{t.problemTag[problem]}</span>
        {t.problemText[problem]}
      </div>
      {reference ? (
        <p className="syn-chat-meta">
          {t.metaReference} {reference}
        </p>
      ) : null}
    </div>
  );
}

function SendIcon({ state }: { state: SendState }) {
  if (state === "sent") {
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M5 12.5 10 17l9-10"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  }
  if (state === "sending") {
    return (
      <span className="syn-chat-send-dots" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
    );
  }
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M4 12h15m0 0-6-6m6 6-6 6"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Chat({
  lang,
  t,
  level,
  setPhase,
}: {
  lang: Lang;
  t: Strings;
  level: Level;
  // Drives the sphere behind the page: thinking while an answer is awaited.
  setPhase: (phase: ChatPhase) => void;
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [sendState, setSendState] = useState<SendState>("idle");
  const [value, setValue] = useState("");
  // The wait has gone on long enough to say so.
  const [slow, setSlow] = useState(false);
  const threadRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const timers = useRef<number[]>([]);
  const nextId = useRef(1);
  const threadId = useRef(crypto.randomUUID());
  const request = useRef<AbortController | null>(null);

  // Leaving the chat (logout) drops the pending question and resets the sphere.
  useEffect(() => {
    const pending = timers.current;
    return () => {
      pending.forEach((timer) => window.clearTimeout(timer));
      request.current?.abort();
      setPhase("idle");
    };
  }, [setPhase]);

  useEffect(() => {
    const el = threadRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages, sendState]);

  // The input grows with the text, up to the max-height set in the styles.
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [value]);

  function after(ms: number, fn: () => void) {
    timers.current.push(window.setTimeout(fn, ms));
  }

  function add(message: NewMessage) {
    const id = nextId.current++;
    setMessages((prev) => [...prev, { id, ...message } as Message]);
  }

  async function send(raw: string) {
    const question = raw.trim();
    if (!question || sendState === "sending") return;

    add({ role: "user", text: question });
    setValue("");
    setSendState("sending");
    setPhase("thinking");
    setSlow(false);
    const slowTimer = window.setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    timers.current.push(slowTimer);

    const controller = new AbortController();
    request.current = controller;
    let outcome;
    try {
      outcome = await ask(question, threadId.current, controller.signal);
    } catch {
      return; // aborted: this chat is gone
    } finally {
      window.clearTimeout(slowTimer);
    }

    if (outcome.kind === "expired") {
      await signOut();
      return;
    }
    if (outcome.kind === "answer") add({ role: "ai", answer: outcome.answer });
    else add({ role: "ai", problem: outcome.problem, reference: outcome.reference });

    setSendState("sent");
    setPhase("settled");
    after(SENT_FLASH_MS, () => setSendState("idle"));
    after(SETTLE_HOLD_MS, () => setPhase("idle"));
    inputRef.current?.focus();
  }

  function startOver() {
    setMessages([]);
    threadId.current = crypto.randomUUID();
    inputRef.current?.focus();
  }

  function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void send(value);
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends, Shift+Enter adds a line; not while an IME is composing.
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void send(value);
    }
  }

  return (
    <main className="syn-chat-shell">
      <div className="syn-chat-status">
        <span className="syn-eyebrow">{t.statusEyebrow}</span>
        <span className="syn-chat-status-meta">{t.levelScope[level]}</span>
        {messages.length > 0 ? (
          <button
            type="button"
            className="syn-link-button syn-chat-new"
            onClick={startOver}
            disabled={sendState === "sending"}
          >
            {t.newChat}
          </button>
        ) : null}
      </div>
      <div className="syn-chat-thread" ref={threadRef} aria-live="polite">
        {/* Not stored with the messages, so it follows the language switch. */}
        <div className="syn-chat-row syn-chat-row-ai">
          <div className="syn-chat-bubble syn-chat-bubble-ai">{t.intro}</div>
        </div>
        {messages.map((message) =>
          message.role === "user" ? (
            <div className="syn-chat-row syn-chat-row-user" key={message.id}>
              <div className="syn-chat-bubble syn-chat-bubble-user">{message.text}</div>
            </div>
          ) : "answer" in message ? (
            <AnswerBubble key={message.id} answer={message.answer} lang={lang} t={t} />
          ) : (
            <ProblemBubble
              key={message.id}
              problem={message.problem}
              reference={message.reference}
              t={t}
            />
          ),
        )}
        {sendState === "sending" ? (
          <div className="syn-chat-row syn-chat-row-ai">
            <div className="syn-chat-bubble syn-chat-bubble-ai syn-chat-pending">
              <span className="syn-chat-send-dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
              {slow ? t.searchingSlow : t.searching}
            </div>
          </div>
        ) : null}
        {messages.length === 0 ? (
          <div className="syn-chat-suggestions" aria-label={t.suggestionsLabel}>
            {t.suggestions[level].map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="syn-chat-suggestion"
                onClick={() => void send(prompt)}
              >
                {prompt}
              </button>
            ))}
          </div>
        ) : null}
      </div>
      <form className="syn-chat-composer" onSubmit={onSubmit}>
        <textarea
          ref={inputRef}
          className="syn-chat-input"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={t.placeholder}
          rows={1}
          maxLength={MAX_QUESTION_LENGTH}
          aria-label={t.inputLabel}
        />
        <button
          type="submit"
          className={`syn-chat-send${sendState !== "idle" ? ` is-${sendState}` : ""}`}
          disabled={sendState === "sending" || (sendState === "idle" && value.trim().length === 0)}
          aria-label={t.send}
        >
          <SendIcon state={sendState} />
        </button>
      </form>
      <p className="syn-chat-hint">{t.hint}</p>
    </main>
  );
}
