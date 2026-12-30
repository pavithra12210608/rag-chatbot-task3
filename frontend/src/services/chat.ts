import { ApiError, apiRequest, buildUrl, jsonBody, toApiError } from "./http";
import { getToken, isTokenExpired } from "./tokenStorage";
import { readSSE } from "../utils/sse";
import type {
  ChatResponse,
  CreatedSession,
  SessionListResponse,
  SessionMessagesResponse,
  Source,
} from "../types/api";

export function listSessions(): Promise<SessionListResponse> {
  return apiRequest<SessionListResponse>("/sessions");
}

export function createSession(documentId: number, title?: string): Promise<CreatedSession> {
  const body = title ? { document_id: documentId, title } : { document_id: documentId };
  return apiRequest<CreatedSession>("/sessions", jsonBody(body));
}

export function getSessionMessages(sessionId: number): Promise<SessionMessagesResponse> {
  return apiRequest<SessionMessagesResponse>(`/sessions/${sessionId}/messages`);
}

/** Non-streaming answer. The response includes the sources for this answer. */
export function askQuestion(sessionId: number, question: string): Promise<ChatResponse> {
  return apiRequest<ChatResponse>("/chat", jsonBody({ session_id: sessionId, question }));
}

export interface StreamHandlers {
  onText: (text: string) => void;
  onSources: (sources: Source[]) => void;
  /** Server-reported failure mid-answer. The exchange is NOT saved. */
  onServerError: (message: string) => void;
}

const SOURCES_PREFIX = "[SOURCES] ";
const ERROR_PREFIX = "[ERROR] ";
const DONE = "[DONE]";

/**
 * Streams an answer from POST /chat/stream.
 *
 * Resolves only after the server's [DONE] marker. If the connection drops
 * before [DONE], it rejects, and the caller should show the partial text as
 * interrupted (the backend saves nothing for an incomplete answer).
 */
export async function streamQuestion(
  sessionId: number,
  question: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const token = getToken();
  if (!token || isTokenExpired(token)) {
    throw new ApiError(401, "Your session has expired. Please sign in again.");
  }

  let response: Response;
  try {
    response = await fetch(buildUrl("/chat/stream"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ session_id: sessionId, question }),
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }

  if (!response.ok) {
    throw await toApiError(response);
  }

  if (!response.body) {
    throw new ApiError(0, "Streaming is not supported in this browser.");
  }

  for await (const event of readSSE(response.body)) {
    if (event === DONE) {
      return;
    }

    if (event.startsWith(SOURCES_PREFIX)) {
      handlers.onSources(parseSources(event.slice(SOURCES_PREFIX.length)));
      continue;
    }

    if (event.startsWith(ERROR_PREFIX)) {
      handlers.onServerError(event.slice(ERROR_PREFIX.length));
      continue;
    }

    handlers.onText(event);
  }

  // The body ended without [DONE]: the answer is incomplete.
  throw new ApiError(0, "The connection was interrupted before the answer finished.");
}

function parseSources(json: string): Source[] {
  try {
    const parsed: unknown = JSON.parse(json);
    return Array.isArray(parsed) ? (parsed as Source[]) : [];
  } catch {
    return [];
  }
}
