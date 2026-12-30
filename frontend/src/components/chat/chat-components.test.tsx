import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { MarkdownContent } from "./MarkdownContent";
import { SourcesPanel } from "./SourcesPanel";
import { ChatComposer } from "./ChatComposer";
import { StatusBadge } from "../documents/StatusBadge";
import { ToastProvider } from "../../context/ToastContext";
import { MessageBubble } from "./MessageBubble";

describe("MarkdownContent", () => {
  it("renders Markdown formatting", () => {
    render(<MarkdownContent content={"**Bold** and a list:\n\n- first\n- second"} />);
    expect(screen.getByText("Bold").tagName).toBe("STRONG");
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
  });

  it("never renders raw HTML from the model as elements", () => {
    const { container } = render(
      <MarkdownContent content={'Click <img src=x onerror="alert(1)"> and <script>window.hacked=1</script>'} />,
    );
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
  });

  it("opens links in a new tab without leaking the opener", () => {
    render(<MarkdownContent content={"[docs](https://example.com)"} />);
    const link = screen.getByRole("link", { name: "docs" });
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", expect.stringContaining("noopener"));
  });

  it("shows code blocks in a preformatted element", () => {
    const { container } = render(<MarkdownContent content={"```text\nhello\n```"} />);
    expect(container.querySelector("pre code")?.textContent?.trim()).toBe("hello");
  });
});

describe("SourcesPanel", () => {
  it("shows filename, chunk index, page and distance for each source", () => {
    render(
      <SourcesPanel
        sources={[
          { document_name: "policy.txt", filename: "policy.txt", page: 2, chunk_index: 0, distance: 0.95359 },
          { document_name: "policy.txt", filename: "policy.txt", page: null, chunk_index: 3, distance: 1.2 },
        ]}
      />,
    );
    expect(screen.getByText("Sources (2)")).toBeInTheDocument();
    expect(screen.getByText("Chunk 0")).toBeInTheDocument();
    expect(screen.getByText("Page 2")).toBeInTheDocument();
    expect(screen.getByText("Distance 0.954")).toBeInTheDocument();
    expect(screen.getAllByText("policy.txt")).toHaveLength(2);
  });

  it("renders nothing when there are no sources", () => {
    const { container } = render(<SourcesPanel sources={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("ChatComposer", () => {
  it("sends on Enter and clears the box", async () => {
    const onSend = vi.fn();
    render(<ChatComposer disabled={false} placeholder="Ask" onSend={onSend} />);
    const box = screen.getByRole("textbox", { name: "Message" });

    await userEvent.type(box, "What is the refund window?{Enter}");

    expect(onSend).toHaveBeenCalledWith("What is the refund window?");
    expect(box).toHaveValue("");
  });

  it("keeps Shift+Enter as a line break instead of sending", async () => {
    const onSend = vi.fn();
    render(<ChatComposer disabled={false} placeholder="Ask" onSend={onSend} />);
    await userEvent.type(screen.getByRole("textbox", { name: "Message" }), "line one{Shift>}{Enter}{/Shift}line two");
    expect(onSend).not.toHaveBeenCalled();
  });

  it("does not send an empty or whitespace-only message", async () => {
    const onSend = vi.fn();
    render(<ChatComposer disabled={false} placeholder="Ask" onSend={onSend} />);
    const box = screen.getByRole("textbox", { name: "Message" });

    await userEvent.type(box, "   {Enter}");
    expect(onSend).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
  });

  it("is disabled while an answer is being generated", () => {
    render(<ChatComposer disabled placeholder="Ask" onSend={vi.fn()} />);
    expect(screen.getByRole("textbox", { name: "Message" })).toBeDisabled();
  });
});

describe("StatusBadge", () => {
  it.each([
    ["pending", "Pending"],
    ["processing", "Processing"],
    ["completed", "Completed"],
    ["failed", "Failed"],
  ] as const)("labels %s documents", (status, label) => {
    render(<StatusBadge status={status} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });
});

describe("MessageBubble", () => {
  it("shows an interrupted answer with a note that it was not saved", () => {
    render(
      <ToastProvider>
        <MessageBubble
          message={{ id: "1", role: "assistant", content: "Partial text", state: "interrupted", error: "The connection was interrupted." }}
        />
      </ToastProvider>,
    );
    expect(screen.getByText("Partial text")).toBeInTheDocument();
    expect(screen.getByText(/It was not saved to this chat/)).toBeInTheDocument();
  });

  it("renders user messages as plain text", () => {
    render(
      <ToastProvider>
        <MessageBubble message={{ id: "2", role: "user", content: "<b>not bold</b>", state: "done" }} />
      </ToastProvider>,
    );
    expect(screen.getByText("<b>not bold</b>")).toBeInTheDocument();
    expect(document.querySelector("b")).toBeNull();
  });
});
