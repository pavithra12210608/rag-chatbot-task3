import { useState } from "react";
import { AlertTriangle, Check, Copy, Sparkles, User } from "lucide-react";
import { MarkdownContent } from "./MarkdownContent";
import { SourcesPanel } from "./SourcesPanel";
import type { Source } from "../../types/api";
import { useToast } from "../../context/ToastContext";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  state: "done" | "streaming" | "error" | "interrupted";
  error?: string;
}

export function MessageBubble({ message }: { message: ChatMessage }) {
  const { notify } = useToast();
  const [copied, setCopied] = useState(false);

  if (message.role === "user") {
    return (
      <div className="flex justify-end gap-3">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-indigo-600 px-4 py-2.5 text-sm text-white shadow-sm sm:max-w-[70%]">
          {message.content}
        </div>
        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-600">
          <User className="h-4 w-4" aria-hidden="true" />
        </span>
      </div>
    );
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      notify("error", "Copying is not available in this browser.");
    }
  }

  const isWorking = message.state === "streaming";
  const hasText = message.content.length > 0;

  return (
    <div className="flex gap-3">
      <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-indigo-700">
        <Sparkles className="h-4 w-4" aria-hidden="true" />
      </span>

      <div className="min-w-0 max-w-[92%] flex-1 sm:max-w-[80%]">
        <div className="rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3 shadow-sm" aria-live={isWorking ? "polite" : undefined}>
          {hasText ? (
            <MarkdownContent content={message.content} />
          ) : isWorking ? (
            <TypingIndicator />
          ) : null}

          {isWorking && hasText && <span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-blink bg-indigo-500" aria-hidden="true" />}

          {message.state === "error" && (
            <p className="mt-2 flex items-start gap-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              {message.error ?? "The answer could not be generated."}
            </p>
          )}

          {message.state === "interrupted" && (
            <p className="mt-2 flex items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              {message.error ?? "The answer was interrupted."} It was not saved to this chat.
            </p>
          )}

          {message.sources && message.sources.length > 0 && <SourcesPanel sources={message.sources} />}
        </div>

        {message.state === "done" && hasText && (
          <div className="mt-1.5 flex justify-start">
            <button
              type="button"
              onClick={copy}
              className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-xs text-slate-500 hover:bg-slate-100 hover:text-slate-700"
              aria-label="Copy response"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function TypingIndicator() {
  return (
    <span className="flex items-center gap-1 py-1" role="status" aria-label="Generating answer">
      {[0, 1, 2].map((index) => (
        <span
          key={index}
          className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400"
          style={{ animationDelay: `${index * 0.15}s` }}
        />
      ))}
    </span>
  );
}
