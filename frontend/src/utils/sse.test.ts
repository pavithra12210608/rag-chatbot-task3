import { describe, expect, it } from "vitest";
import { readSSE } from "./sse";
import capturedStream from "../test/fixtures/chat-stream.sse?raw";

/** Wraps a list of byte chunks in a ReadableStream, as fetch() would deliver them. */
function streamOf(chunks: Uint8Array[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
}

async function collect(stream: ReadableStream<Uint8Array>): Promise<string[]> {
  const events: string[] = [];
  for await (const event of readSSE(stream)) events.push(event);
  return events;
}

const encode = (text: string) => new TextEncoder().encode(text);

describe("readSSE", () => {
  it("keeps the single leading space of a streamed word", async () => {
    const events = await collect(streamOf([encode("data:  hello\n\ndata: world\n\n")]));
    expect(events).toEqual([" hello", "world"]);
  });

  it("joins several data lines with a newline (words that contain newlines)", async () => {
    // sse_event("\n\n") on the server produces three data lines.
    const events = await collect(streamOf([encode("data: \ndata: \ndata: \n\n")]));
    expect(events).toEqual(["\n\n"]);
  });

  it("reads a real capture from the backend's /chat/stream endpoint", async () => {
    const events = await collect(streamOf([encode(capturedStream)]));

    expect(events.at(-1)).toBe("[DONE]");
    expect(events.at(-2)?.startsWith("[SOURCES] ")).toBe(true);
    const answer = events.slice(0, -2).join("");
    expect(answer).toContain("**Answer** from the document.");
    expect(answer).toContain("```text");
  });

  it("produces the same events however the bytes are split across reads", async () => {
    const text = "data:  one\n\ndata: two\n\ndata: [DONE]\n\n";
    const bytes = encode(text);

    const oneByte = Array.from(bytes, (byte) => new Uint8Array([byte]));
    expect(await collect(streamOf(oneByte))).toEqual(await collect(streamOf([bytes])));
  });

  it("handles a multi-byte character split across two reads", async () => {
    const bytes = encode("data: café\n\n");
    const split = bytes.indexOf(0xc3) + 1; // cut inside the "é" sequence
    const events = await collect(streamOf([bytes.slice(0, split), bytes.slice(split)]));
    expect(events).toEqual(["café"]);
  });

  it("accepts CRLF line endings", async () => {
    const events = await collect(streamOf([encode("data: a\r\n\r\ndata: b\r\n\r\n")]));
    expect(events).toEqual(["a", "b"]);
  });

  it("ignores comment lines and unknown fields", async () => {
    const events = await collect(streamOf([encode(": keep-alive\nevent: message\ndata: x\n\n")]));
    expect(events).toEqual(["x"]);
  });

  it("discards an incomplete event at end of stream (per the SSE spec)", async () => {
    const events = await collect(streamOf([encode("data: complete\n\ndata: unfinished")]));
    expect(events).toEqual(["complete"]);
  });
});
