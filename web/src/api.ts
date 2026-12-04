// Client for POST /chat. Every way a question can end becomes one Outcome,
// so the page has a defined thing to show for each.

import { accessToken } from "./auth";

export type Source = {
  number: number;
  title: string;
  doc_code: string | null;
  revision: string | null;
  section: string | null;
  page_start: number | null;
  page_end: number | null;
  file: string;
  url: string | null;
};

// answered: verified answer with sources; not_found: the documents this user
// may read do not contain it; unverified: withheld, the sources are listed;
// refused / failed: no answer could be produced.
export type AnswerStatus = "answered" | "not_found" | "unverified" | "refused" | "failed";

export type Answer = {
  response: string;
  status: AnswerStatus;
  sources: Source[];
  // The question as understood from the conversation ("E sul DX600?" ->
  // "... del DX600?"); null when it was taken as typed.
  interpreted_as: string | null;
  model_used: string | null;
  cached: boolean;
  reference: string;
  processing_time_ms: number;
};

export type Problem =
  | "blocked" // stopped by the security checks
  | "rate-limit"
  | "no-access" // the user's level was revoked
  | "unavailable"; // the API is down, unreachable or failed

export type Outcome =
  | { kind: "answer"; answer: Answer }
  | { kind: "problem"; problem: Problem; reference: string | null }
  // The login is no longer valid: the caller signs the user out.
  | { kind: "expired" };

function problem(problem: Problem, reference: string | null = null): Outcome {
  return { kind: "problem", problem, reference };
}

export async function ask(
  message: string,
  threadId: string,
  signal: AbortSignal,
): Promise<Outcome> {
  const token = await accessToken();
  if (!token) return { kind: "expired" };

  let response: Response;
  try {
    response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ message, thread_id: threadId }),
      signal,
    });
  } catch (error) {
    if (signal.aborted) throw error;
    return problem("unavailable");
  }

  if (response.ok) return { kind: "answer", answer: await response.json() };
  if (response.status === 401) return { kind: "expired" };
  if (response.status === 403) return problem("no-access");
  if (response.status === 429) return problem("rate-limit");
  if (response.status === 400) {
    // "Request blocked by security checks (reference 1a2b3c4d5e6f)"
    const body: { detail?: unknown } = await response.json().catch(() => ({}));
    const found = typeof body.detail === "string" ? /reference (\w+)/.exec(body.detail) : null;
    return problem("blocked", found ? found[1] : null);
  }
  return problem("unavailable");
}
