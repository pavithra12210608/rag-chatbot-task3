import { useEffect, useRef } from "react";
import { getDocumentStatus, isTerminal } from "../services/documents";
import { ApiError } from "../services/http";
import type { DocumentStatus } from "../types/api";

interface PollOptions {
  /** Delay between checks for the first `fastPhaseMs` (a new upload). */
  fastIntervalMs?: number;
  /** Delay after the fast phase. */
  slowIntervalMs?: number;
  fastPhaseMs?: number;
  /** Stop checking a document after this long, to avoid polling forever. */
  maxDurationMs?: number;
}

const DEFAULTS: Required<PollOptions> = {
  fastIntervalMs: 2000,
  slowIntervalMs: 5000,
  fastPhaseMs: 30_000,
  maxDurationMs: 10 * 60_000,
};

/**
 * Polls GET /documents/{id}/status for each id that is still processing.
 * Stops per document once it is completed or failed, on error, or on timeout.
 * Calls onChange with the new status, and onFinished once it is terminal.
 */
export function useStatusPolling(
  documentIds: number[],
  onChange: (id: number, status: DocumentStatus, errorMessage: string | null) => void,
  onFinished: (id: number, status: DocumentStatus) => void,
  options: PollOptions = {},
): void {
  const callbacks = useRef({ onChange, onFinished });
  callbacks.current = { onChange, onFinished };

  const key = documentIds.slice().sort((a, b) => a - b).join(",");

  useEffect(() => {
    if (key === "") return;

    const config = { ...DEFAULTS, ...options };
    const ids = key.split(",").map(Number);
    const startedAt = Date.now();
    const timers = new Map<number, number>();
    let disposed = false;

    const poll = async (id: number) => {
      if (disposed) return;
      try {
        const status = await getDocumentStatus(id);
        if (disposed) return;

        callbacks.current.onChange(id, status.status, status.error_message);

        if (isTerminal(status.status)) {
          timers.delete(id);
          callbacks.current.onFinished(id, status.status);
          return;
        }
      } catch (error) {
        // Auth failures end the session elsewhere. Stop polling this document.
        if (error instanceof ApiError && error.status === 401) {
          timers.delete(id);
          return;
        }
        // Transient errors: keep trying until the timeout below.
      }

      if (Date.now() - startedAt >= config.maxDurationMs) {
        timers.delete(id);
        return;
      }

      const elapsed = Date.now() - startedAt;
      const delay = elapsed < config.fastPhaseMs ? config.fastIntervalMs : config.slowIntervalMs;
      timers.set(id, window.setTimeout(() => void poll(id), delay));
    };

    for (const id of ids) {
      timers.set(id, window.setTimeout(() => void poll(id), 0));
    }

    return () => {
      disposed = true;
      for (const timer of timers.values()) window.clearTimeout(timer);
      timers.clear();
    };
    // `options` is intentionally excluded: callers pass literal defaults.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
}
