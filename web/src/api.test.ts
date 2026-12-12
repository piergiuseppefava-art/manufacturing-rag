// Every way POST /chat can end maps to one Outcome the page knows how to show.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ask, type Answer } from "./api";
import { accessToken } from "./auth";

vi.mock("./auth", () => ({ accessToken: vi.fn() }));

const token = vi.mocked(accessToken);
const fetchMock = vi.fn<typeof fetch>();

const ANSWER: Answer = {
  response: "Olio ISO VG 46 [1].",
  status: "answered",
  sources: [],
  interpreted_as: null,
  model_used: "claude-sonnet-5-5",
  cached: false,
  reference: "1a2b3c4d5e6f",
  processing_time_ms: 1200,
};

function reply(status: number, body: unknown = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function askNow() {
  return ask("Che olio va nella centralina?", "thread-1", new AbortController().signal);
}

beforeEach(() => {
  token.mockResolvedValue("login-token");
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockReset();
});

describe("ask", () => {
  it("sends the question, the conversation and the login token", async () => {
    fetchMock.mockResolvedValue(reply(200, ANSWER));
    await askNow();

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/chat");
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer login-token");
    expect(JSON.parse(init?.body as string)).toEqual({
      message: "Che olio va nella centralina?",
      thread_id: "thread-1",
    });
  });

  it("returns the answer", async () => {
    fetchMock.mockResolvedValue(reply(200, ANSWER));
    expect(await askNow()).toEqual({ kind: "answer", answer: ANSWER });
  });

  it("asks for a new login without calling the API when there is no token", async () => {
    token.mockResolvedValue(null);
    expect(await askNow()).toEqual({ kind: "expired" });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it.each([
    [401, { kind: "expired" }],
    [403, { kind: "problem", problem: "no-access", reference: null }],
    [429, { kind: "problem", problem: "rate-limit", reference: null }],
    [500, { kind: "problem", problem: "unavailable", reference: null }],
    [503, { kind: "problem", problem: "unavailable", reference: null }],
  ])("maps HTTP %i", async (status, outcome) => {
    fetchMock.mockResolvedValue(reply(status));
    expect(await askNow()).toEqual(outcome);
  });

  it("keeps the reference of a blocked question", async () => {
    fetchMock.mockResolvedValue(
      reply(400, { detail: "Request blocked by security checks (reference 1a2b3c4d5e6f)" }),
    );
    expect(await askNow()).toEqual({
      kind: "problem",
      problem: "blocked",
      reference: "1a2b3c4d5e6f",
    });
  });

  it("reports a blocked question without a readable body", async () => {
    fetchMock.mockResolvedValue(new Response("not json", { status: 400 }));
    expect(await askNow()).toEqual({ kind: "problem", problem: "blocked", reference: null });
  });

  it("reports an unreachable API", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    expect(await askNow()).toEqual({ kind: "problem", problem: "unavailable", reference: null });
  });

  it("lets a cancelled question end as a cancellation", async () => {
    const controller = new AbortController();
    controller.abort();
    fetchMock.mockRejectedValue(new DOMException("aborted", "AbortError"));
    await expect(ask("domanda", "thread-1", controller.signal)).rejects.toThrow("aborted");
  });
});
