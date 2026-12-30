/**
 * Minimal Server-Sent Events reader for a fetch() response body.
 *
 * EventSource only supports GET, but /chat/stream is a POST, so the stream is
 * read manually. Follows the SSE rules the backend relies on:
 *   - each "data:" line contributes one line of the event payload;
 *   - exactly ONE space after "data:" is part of the field syntax, not the value
 *     (so a streamed word such as " hello" keeps its leading space);
 *   - multiple data lines are joined with "\n";
 *   - a blank line dispatches the event;
 *   - an event that is not terminated by a blank line is discarded (per spec).
 */
export async function* readSSE(body: ReadableStream<Uint8Array>): AsyncGenerator<string, void, void> {
  const reader = body.getReader();
  const decoder = new TextDecoder();

  let buffer = "";
  let dataLines: string[] = [];

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      let newline = buffer.indexOf("\n");
      while (newline !== -1) {
        let line = buffer.slice(0, newline);
        buffer = buffer.slice(newline + 1);
        if (line.endsWith("\r")) line = line.slice(0, -1);

        if (line === "") {
          if (dataLines.length > 0) {
            yield dataLines.join("\n");
            dataLines = [];
          }
        } else if (!line.startsWith(":")) {
          const colon = line.indexOf(":");
          const field = colon === -1 ? line : line.slice(0, colon);
          let value = colon === -1 ? "" : line.slice(colon + 1);
          if (value.startsWith(" ")) value = value.slice(1);
          if (field === "data") dataLines.push(value);
        }

        newline = buffer.indexOf("\n");
      }
    }
  } finally {
    // Cancel (not just release) so an early exit closes the HTTP connection.
    reader.cancel().catch(() => undefined);
  }
}
