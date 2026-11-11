// Login
// Users sign in to Supabase Auth; the API verifies the token on every
// request and is the only place that knows the user's access level.

import { createClient, type Session } from "@supabase/supabase-js";
import { useCallback, useEffect, useState } from "react";

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_ANON_KEY;

// null until web/.env is filled in (see web/.env.example).
export const supabase = url && key ? createClient(url, key) : null;

export type Level = 1 | 2 | 3;

export type AuthState =
  | { status: "unconfigured" }
  | { status: "loading" }
  | { status: "signed-out" }
  | { status: "signed-in"; email: string | null; level: Level }
  // Logged in, but no level has been assigned to this user.
  | { status: "no-access"; email: string | null }
  // Logged in, but the API did not answer.
  | { status: "unreachable"; email: string | null };

/** The current login token, refreshed by the Supabase client when it expires. */
export async function accessToken(): Promise<string | null> {
  if (!supabase) return null;
  const { data } = await supabase.auth.getSession();
  return data.session?.access_token ?? null;
}

export type SignInError = "invalid" | "unconfirmed" | "failed";

export async function signIn(email: string, password: string): Promise<SignInError | null> {
  if (!supabase) return "failed";
  const { error } = await supabase.auth.signInWithPassword({ email, password });
  if (!error) return null;
  if (error.code === "invalid_credentials") return "invalid";
  if (error.code === "email_not_confirmed") return "unconfirmed";
  return "failed";
}

export async function signOut(): Promise<void> {
  await supabase?.auth.signOut();
}

async function fetchLevel(token: string): Promise<Level | "no-access" | "expired" | "unreachable"> {
  try {
    const response = await fetch("/api/me", { headers: { Authorization: `Bearer ${token}` } });
    if (response.status === 401) return "expired";
    if (response.status === 403) return "no-access";
    if (!response.ok) return "unreachable";
    const body: { level: Level } = await response.json();
    return body.level;
  } catch {
    return "unreachable";
  }
}

export function useAuth(): { auth: AuthState; retry: () => void } {
  // undefined: the stored login has not been read yet.
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  const [auth, setAuth] = useState<AuthState>({
    status: supabase ? "loading" : "unconfigured",
  });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!supabase) return;
    // Fires at once with the stored login, then on every login, logout and
    // token refresh.
    const { data } = supabase.auth.onAuthStateChange((_event, next) => setSession(next));
    return () => data.subscription.unsubscribe();
  }, []);

  // Keyed on the user, not the session: a token refresh must not reload the
  // level (and briefly replace the chat with a loading screen).
  const userId = session === undefined ? undefined : (session?.user.id ?? null);
  const email = session?.user.email ?? null;

  useEffect(() => {
    if (userId === undefined) return;
    if (userId === null) {
      setAuth({ status: "signed-out" });
      return;
    }
    let cancelled = false;
    setAuth({ status: "loading" });
    (async () => {
      const token = await accessToken();
      const result = token ? await fetchLevel(token) : "expired";
      if (cancelled) return;
      if (result === "expired") await signOut();
      else if (result === "no-access") setAuth({ status: "no-access", email });
      else if (result === "unreachable") setAuth({ status: "unreachable", email });
      else setAuth({ status: "signed-in", email, level: result });
    })();
    return () => {
      cancelled = true;
    };
  }, [userId, email, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { auth, retry };
}
