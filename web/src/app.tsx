import { useState } from "react";

import { signOut, useAuth, type AuthState } from "./auth";
import { Chat } from "./chat";
import { ChatOrb, type ChatPhase } from "./chat-orb";
import { LANGS, useLang, type Lang, type Strings } from "./i18n";
import { Login, Notice } from "./login";

function SynapseMark({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <circle cx="7" cy="9" r="3" fill="#7C9BFF" />
      <circle cx="24" cy="6" r="2.2" fill="#7C9BFF" opacity="0.85" />
      <circle cx="11" cy="24" r="2.6" fill="#7C9BFF" opacity="0.9" />
      <circle cx="25" cy="21" r="3.2" fill="#7C9BFF" />
      <path
        d="M9.5 10.8 22 7m-13 4.6 2.8 9.8m1.9.5 8.6-1.5M24.4 8.2l1 9.6"
        stroke="#7C9BFF"
        strokeWidth="1.1"
        strokeLinecap="round"
        opacity="0.65"
      />
    </svg>
  );
}

function LangSwitch({
  lang,
  onChange,
  t,
}: {
  lang: Lang;
  onChange: (lang: Lang) => void;
  t: Strings;
}) {
  return (
    <div className="syn-lang" role="group" aria-label={t.langSwitch}>
      {LANGS.map((code) => (
        <button
          key={code}
          type="button"
          className={`syn-lang-option${code === lang ? " is-active" : ""}`}
          aria-pressed={code === lang}
          aria-label={t.langName[code]}
          onClick={() => onChange(code)}
        >
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  );
}

/** Who is logged in and what they may read, with the way out. */
function UserBadge({ auth, t }: { auth: AuthState; t: Strings }) {
  if (auth.status !== "signed-in" && auth.status !== "no-access" && auth.status !== "unreachable") {
    return null;
  }
  return (
    <div className="syn-user">
      {auth.status === "signed-in" ? (
        <span className="syn-level" title={t.levelScope[auth.level]}>
          <span className="syn-level-dot" aria-hidden="true" />
          <span className="syn-level-number">
            {t.level} {auth.level}
          </span>
          <span className="syn-level-name">{t.levelName[auth.level]}</span>
        </span>
      ) : null}
      {auth.email ? <span className="syn-user-email">{auth.email}</span> : null}
      <button type="button" className="syn-link-button" onClick={() => void signOut()}>
        {t.signOut}
      </button>
    </div>
  );
}

export function App() {
  const { lang, setLang, t } = useLang();
  const { auth, retry } = useAuth();
  const [phase, setPhase] = useState<ChatPhase>("idle");

  let content: React.ReactNode = null;
  if (auth.status === "signed-in") {
    // Keyed on the user: another login starts from an empty conversation.
    content = <Chat key={auth.email} lang={lang} t={t} level={auth.level} setPhase={setPhase} />;
  } else if (auth.status === "signed-out") {
    content = <Login t={t} setPhase={setPhase} />;
  } else if (auth.status === "unconfigured") {
    content = <Notice title={t.unconfiguredTitle} copy={t.unconfiguredCopy} />;
  } else if (auth.status === "no-access") {
    content = <Notice title={t.noAccessTitle} copy={t.noAccessCopy} />;
  } else if (auth.status === "unreachable") {
    content = (
      <Notice
        title={t.unreachableTitle}
        copy={t.unreachableCopy}
        actions={[{ label: t.retry, onClick: retry }]}
      />
    );
  }

  return (
    <div className="syn-page syn-chat-page">
      <ChatOrb
        phase={auth.status === "loading" ? "thinking" : phase}
        labels={t.orbLabels}
        className="syn-chat-orb"
      />
      <div className="syn-content syn-chat-content">
        <header className="syn-chat-header">
          <div className="syn-shell syn-chat-header-inner">
            <span className="syn-logo syn-chat-logo">
              <span className="syn-logo-row">
                <SynapseMark size={34} />
                <span className="syn-logo-word">Synapse</span>
              </span>
            </span>
            <div className="syn-chat-header-right">
              <UserBadge auth={auth} t={t} />
              <LangSwitch lang={lang} onChange={setLang} t={t} />
            </div>
          </div>
        </header>
        {content}
      </div>
    </div>
  );
}
