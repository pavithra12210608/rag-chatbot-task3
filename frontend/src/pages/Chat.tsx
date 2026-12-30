import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { FileText, PanelLeft, X } from "lucide-react";
import { ChatSidebar } from "../components/chat/ChatSidebar";
import { ChatComposer } from "../components/chat/ChatComposer";
import { MessageBubble, type ChatMessage } from "../components/chat/MessageBubble";
import { ModeToggle, type ChatMode } from "../components/chat/ModeToggle";
import { NewChatDialog } from "../components/chat/NewChatDialog";
import { WelcomeScreen } from "../components/chat/WelcomeScreen";
import { Alert, Skeleton } from "../components/common/feedback";
import { useToast } from "../context/ToastContext";
import { listDocuments } from "../services/documents";
import { askQuestion, getSessionMessages, listSessions, streamQuestion } from "../services/chat";
import { ApiError } from "../services/http";
import type { ChatSession, DocumentItem, StoredMessage } from "../types/api";

const MODE_KEY = "docchat.chat_mode";
let messageCounter = 0;
const nextMessageId = () => `m-${Date.now()}-${messageCounter++}`;

function readStoredMode(): ChatMode {
  try {
    return window.localStorage.getItem(MODE_KEY) === "standard" ? "standard" : "stream";
  } catch {
    return "stream";
  }
}

function toChatMessage(message: StoredMessage): ChatMessage {
  return { id: `stored-${message.message_id}`, role: message.role, content: message.content, state: "done" };
}

export default function Chat() {
  const { sessionId: sessionParam } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { notify } = useToast();

  const activeId = sessionParam && /^\d+$/.test(sessionParam) ? Number(sessionParam) : null;

  const [documents, setDocuments] = useState<DocumentItem[] | null>(null);
  const [sessions, setSessions] = useState<ChatSession[] | null>(null);
  const [pageError, setPageError] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<ChatMode>(readStoredMode);
  const [newChatOpen, setNewChatOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const readyDocuments = useMemo(() => (documents ?? []).filter((doc) => doc.status === "completed"), [documents]);
  const documentNames = useMemo(() => new Map((documents ?? []).map((doc) => [doc.id, doc.filename])), [documents]);
  const activeSession = sessions?.find((session) => session.session_id === activeId) ?? null;

  const refreshSessions = useCallback(async () => {
    try {
      const response = await listSessions();
      setSessions(response.sessions);
    } catch (error) {
      setPageError(error instanceof ApiError ? error.message : "Could not load your chats.");
    }
  }, []);

  // Load documents and sessions once.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [docs, sess] = await Promise.all([listDocuments(), listSessions()]);
        if (cancelled) return;
        setDocuments(docs.documents);
        setSessions(sess.sessions);
        setPageError(null);
      } catch (error) {
        if (!cancelled) setPageError(error instanceof ApiError ? error.message : "Could not load chats.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Open the picker when the dashboard's "New chat" button was used.
  useEffect(() => {
    const state = location.state as { openNewChat?: boolean } | null;
    if (state?.openNewChat) {
      setNewChatOpen(true);
      navigate(location.pathname, { replace: true, state: null });
    }
    // Run once per navigation to this page.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load the history of the selected chat. Stop any answer still streaming.
  useEffect(() => {
    abortRef.current?.abort();
    setMessages([]);
    setHistoryError(null);
    if (activeId === null) return;

    let cancelled = false;
    setHistoryLoading(true);
    getSessionMessages(activeId)
      .then((response) => {
        if (!cancelled) setMessages(response.messages.map(toChatMessage));
      })
      .catch((error) => {
        if (!cancelled) {
          setHistoryError(error instanceof ApiError ? error.message : "Could not load this chat.");
        }
      })
      .finally(() => {
        if (!cancelled) setHistoryLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [activeId]);

  // Keep the newest message in view.
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end", behavior: busy ? "auto" : "smooth" });
  }, [messages, busy]);

  useEffect(() => () => abortRef.current?.abort(), []);

  function changeMode(next: ChatMode) {
    setMode(next);
    try {
      window.localStorage.setItem(MODE_KEY, next);
    } catch {
      // Preference is not critical; ignore storage errors.
    }
  }

  function patchMessage(id: string, patch: Partial<ChatMessage> | ((message: ChatMessage) => Partial<ChatMessage>)) {
    setMessages((current) =>
      current.map((message) =>
        message.id === id ? { ...message, ...(typeof patch === "function" ? patch(message) : patch) } : message,
      ),
    );
  }

  async function sendQuestion(question: string) {
    if (activeId === null || busy) return;

    const userId = nextMessageId();
    const assistantId = nextMessageId();
    const sessionAtSend = activeId;

    setMessages((current) => [
      ...current,
      { id: userId, role: "user", content: question, state: "done" },
      { id: assistantId, role: "assistant", content: "", state: "streaming", sources: [] },
    ]);
    setBusy(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      if (mode === "stream") {
        let serverError: string | null = null;

        await streamQuestion(
          sessionAtSend,
          question,
          {
            onText: (text) => patchMessage(assistantId, (m) => ({ content: m.content + text })),
            onSources: (sources) => patchMessage(assistantId, { sources }),
            onServerError: (message) => {
              serverError = message;
            },
          },
          controller.signal,
        );

        patchMessage(assistantId, serverError ? { state: "error", error: serverError } : { state: "done" });
      } else {
        const response = await askQuestion(sessionAtSend, question);
        patchMessage(assistantId, { content: response.answer, sources: response.sources, state: "done" });
      }

      void refreshSessions();
    } catch (error) {
      if (controller.signal.aborted) return;

      const message = error instanceof ApiError ? error.message : "The answer could not be generated.";
      // Keep any partial text that already arrived, but mark it as not saved.
      setMessages((current) =>
        current.map((m) => {
          if (m.id !== assistantId) return m;
          const hasPartial = m.content.length > 0;
          return { ...m, state: hasPartial ? "interrupted" : "error", error: message };
        }),
      );
      if (error instanceof ApiError && error.status === 0) notify("error", message);
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setBusy(false);
    }
  }

  async function handleCreated(sessionId: number) {
    setNewChatOpen(false);
    await refreshSessions();
    navigate(`/chat/${sessionId}`);
  }

  const showWelcome = activeId === null;

  return (
    <div className="flex h-full min-h-0">
      {/* Desktop session list */}
      <aside className="hidden w-72 shrink-0 border-r border-slate-200 bg-white lg:block">
        <ChatSidebar
          sessions={sessions}
          documentNames={documentNames}
          activeId={activeId}
          canCreate={readyDocuments.length > 0}
          onNewChat={() => setNewChatOpen(true)}
          onSelect={() => undefined}
        />
      </aside>

      {/* Mobile session drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setDrawerOpen(false)} aria-hidden="true" />
          <aside className="relative h-full w-80 max-w-[85vw] bg-white shadow-xl">
            <div className="flex h-14 items-center justify-between border-b border-slate-200 px-4">
              <span className="text-sm font-semibold">Chats</span>
              <button type="button" onClick={() => setDrawerOpen(false)} className="rounded-md p-1 text-slate-400 hover:bg-slate-100" aria-label="Close chats">
                <X className="h-5 w-5" />
              </button>
            </div>
            <ChatSidebar
              sessions={sessions}
              documentNames={documentNames}
              activeId={activeId}
              canCreate={readyDocuments.length > 0}
              onNewChat={() => {
                setDrawerOpen(false);
                setNewChatOpen(true);
              }}
              onSelect={() => setDrawerOpen(false)}
            />
          </aside>
        </div>
      )}

      <section className="flex min-w-0 flex-1 flex-col bg-slate-50">
        <header className="flex min-h-14 flex-wrap items-center gap-3 border-b border-slate-200 bg-white px-4 py-2 sm:px-6">
          <button type="button" onClick={() => setDrawerOpen(true)} className="rounded-md p-2 text-slate-600 hover:bg-slate-100 lg:hidden" aria-label="Show chat list" title="Show chat list">
            <PanelLeft className="h-5 w-5" />
          </button>

          <div className="min-w-0 flex-1">
            <h1 className="truncate text-sm font-semibold text-slate-900">
              {activeSession ? activeSession.title : "Chat"}
            </h1>
            {activeSession && (
              <p className="flex items-center gap-1.5 truncate text-xs text-slate-500">
                <FileText className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span className="truncate">{documentNames.get(activeSession.document_id) ?? "Document"}</span>
              </p>
            )}
          </div>

          <ModeToggle mode={mode} onChange={changeMode} disabled={busy} />
        </header>

        {pageError && (
          <div className="px-4 pt-4 sm:px-6">
            <Alert tone="error">{pageError}</Alert>
          </div>
        )}

        <div className="min-h-0 flex-1 overflow-y-auto" aria-busy={historyLoading || undefined}>
          {showWelcome ? (
            <WelcomeScreen hasReadyDocuments={readyDocuments.length > 0} onNewChat={() => setNewChatOpen(true)} />
          ) : (
            <div className="mx-auto max-w-3xl space-y-6 px-4 py-6 sm:px-6">
              {historyLoading && (
                <div className="space-y-4">
                  <Skeleton className="h-16 w-3/4" />
                  <Skeleton className="ml-auto h-12 w-1/2" />
                  <Skeleton className="h-24 w-4/5" />
                </div>
              )}

              {historyError && <Alert tone="error">{historyError}</Alert>}

              {!historyLoading && !historyError && messages.length === 0 && (
                <p className="py-10 text-center text-sm text-slate-500">
                  Ask a question about <span className="font-medium text-slate-700">{documentNames.get(activeSession?.document_id ?? -1) ?? "this document"}</span> to begin.
                </p>
              )}

              {messages.map((message) => (
                <MessageBubble key={message.id} message={message} />
              ))}
              <div ref={endRef} />
            </div>
          )}
        </div>

        {!showWelcome && (
          <ChatComposer
            disabled={busy || historyLoading || Boolean(historyError)}
            placeholder={activeSession ? "Ask a question about this document…" : "Select a chat to begin"}
            onSend={sendQuestion}
          />
        )}
      </section>

      <NewChatDialog
        open={newChatOpen}
        documents={documents ?? []}
        onClose={() => setNewChatOpen(false)}
        onCreated={handleCreated}
      />
    </div>
  );
}
