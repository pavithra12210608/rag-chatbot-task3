import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, FileText, Loader2, MessageSquare, MessageSquarePlus, Upload, XCircle } from "lucide-react";
import { PageHeader } from "../components/common/PageHeader";
import { Alert, EmptyState } from "../components/common/feedback";
import { buttonClass } from "../components/common/Button";
import { StatCard } from "../components/dashboard/StatCard";
import { useAuth } from "../context/AuthContext";
import { listDocuments, isTerminal } from "../services/documents";
import { listSessions } from "../services/chat";
import { useStatusPolling } from "../hooks/useStatusPolling";
import { ApiError } from "../services/http";
import type { ChatSession, DocumentItem, DocumentStatus } from "../types/api";
import { formatRelative } from "../utils/format";

export default function Dashboard() {
  const { user } = useAuth();
  const [documents, setDocuments] = useState<DocumentItem[] | null>(null);
  const [sessions, setSessions] = useState<ChatSession[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [docs, sess] = await Promise.all([listDocuments(), listSessions()]);
      setDocuments(docs.documents);
      setSessions(sess.sessions);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load your dashboard.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const inProgressIds = useMemo(
    () => (documents ?? []).filter((doc) => !isTerminal(doc.status)).map((doc) => doc.id),
    [documents],
  );

  useStatusPolling(
    inProgressIds,
    (id, status: DocumentStatus, errorMessage) =>
      setDocuments((current) =>
        current?.map((doc) => (doc.id === id ? { ...doc, status, error_message: errorMessage } : doc)) ?? current,
      ),
    () => void load(),
  );

  const counts = useMemo(() => {
    if (!documents) return null;
    return {
      total: documents.length,
      completed: documents.filter((d) => d.status === "completed").length,
      processing: documents.filter((d) => d.status === "pending" || d.status === "processing").length,
      failed: documents.filter((d) => d.status === "failed").length,
    };
  }, [documents]);

  const documentNames = useMemo(() => new Map((documents ?? []).map((doc) => [doc.id, doc.filename])), [documents]);
  const firstName = user?.name.split(" ")[0] ?? "there";

  return (
    <>
      <PageHeader
        title={`Welcome back, ${firstName}`}
        description="An overview of your documents and conversations."
        actions={
          <>
            <Link to="/documents" className={buttonClass("secondary")}>
              <Upload className="h-4 w-4" aria-hidden="true" />
              Upload document
            </Link>
            <Link to="/chat" state={{ openNewChat: true }} className={buttonClass("primary")}>
              <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
              New chat
            </Link>
          </>
        }
      />

      {error && (
        <div className="mb-6">
          <Alert tone="error">
            {error}{" "}
            <button type="button" className="font-medium underline" onClick={() => void load()}>Try again</button>
          </Alert>
        </div>
      )}

      <section aria-label="Document statistics" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Total documents" value={counts?.total ?? null} icon={<FileText className="h-5 w-5" />} tone="slate" />
        <StatCard label="Completed" value={counts?.completed ?? null} icon={<CheckCircle2 className="h-5 w-5" />} tone="emerald" />
        <StatCard label="Processing" value={counts?.processing ?? null} icon={<Loader2 className="h-5 w-5" />} tone="indigo" />
        <StatCard label="Failed" value={counts?.failed ?? null} icon={<XCircle className="h-5 w-5" />} tone="red" />
      </section>

      <section aria-labelledby="recent-heading" className="mt-8">
        <div className="mb-3 flex items-center justify-between">
          <h2 id="recent-heading" className="text-base font-semibold text-slate-900">Recent chats</h2>
          <Link to="/chat" className="text-sm font-medium text-indigo-600 hover:text-indigo-700">View all</Link>
        </div>

        {sessions === null && !error && <div className="skeleton h-24 rounded-xl" aria-label="Loading chats" />}

        {sessions && sessions.length === 0 && (
          <EmptyState
            icon={<MessageSquare className="h-6 w-6" />}
            title="No chats yet"
            description="Start a chat with a processed document to see your conversations here."
          />
        )}

        {sessions && sessions.length > 0 && (
          <ul className="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white">
            {sessions.slice(0, 5).map((session) => (
              <li key={session.session_id}>
                <Link to={`/chat/${session.session_id}`} className="flex items-center gap-4 px-5 py-3.5 hover:bg-slate-50">
                  <MessageSquare className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900">{session.title}</p>
                    <p className="truncate text-xs text-slate-500">{documentNames.get(session.document_id) ?? "Document"}</p>
                  </div>
                  <span className="shrink-0 text-xs text-slate-500">{formatRelative(session.updated_at)}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
