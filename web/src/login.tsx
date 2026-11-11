import { useState } from "react";

import { signIn, type SignInError } from "./auth";
import type { ChatPhase } from "./chat-orb";
import type { Strings } from "./i18n";

export function Login({
  t,
  setPhase,
}: {
  t: Strings;
  setPhase: (phase: ChatPhase) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<SignInError | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    setPhase("thinking");
    const failure = await signIn(email.trim(), password);
    setPhase("idle");
    // On success this screen is replaced as soon as the login is noticed.
    if (failure) {
      setError(failure);
      setBusy(false);
    }
  }

  return (
    <main className="syn-card-shell">
      <form className="syn-card" onSubmit={onSubmit}>
        <span className="syn-eyebrow">{t.loginEyebrow}</span>
        <h1 className="syn-card-title">{t.loginTitle}</h1>
        <p className="syn-card-copy">{t.loginCopy}</p>
        <div className="syn-field">
          <label htmlFor="login-email">{t.loginEmail}</label>
          <input
            id="login-email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="syn-field">
          <label htmlFor="login-password">{t.loginPassword}</label>
          <input
            id="login-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        {error ? (
          <p className="syn-field-error" role="alert">
            {t.loginErrors[error]}
          </p>
        ) : null}
        <button type="submit" className="syn-cta-submit" disabled={busy}>
          {busy ? t.loginBusy : t.loginSubmit}
        </button>
      </form>
    </main>
  );
}

/** A message in place of the chat, with up to two actions. */
export function Notice({
  title,
  copy,
  actions = [],
}: {
  title: string;
  copy: string;
  actions?: { label: string; onClick: () => void }[];
}) {
  return (
    <main className="syn-card-shell">
      <div className="syn-card" role="status">
        <h1 className="syn-card-title">{title}</h1>
        <p className="syn-card-copy">{copy}</p>
        {actions.length > 0 ? (
          <div className="syn-card-actions">
            {actions.map((action) => (
              <button
                key={action.label}
                type="button"
                className="syn-link-button"
                onClick={action.onClick}
              >
                {action.label}
              </button>
            ))}
          </div>
        ) : null}
      </div>
    </main>
  );
}
