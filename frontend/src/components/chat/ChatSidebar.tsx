import { Link } from "react-router-dom";
import { MessageSquarePlus, MessageSquareText } from "lucide-react";
import { Button } from "../common/Button";
import { Skeleton } from "../common/feedback";
import type { ChatSession } from "../../types/api";
import { formatRelative } from "../../utils/format";

interface ChatSidebarProps {
  sessions: ChatSession[] | null;
  documentNames: Map<number, string>;
  activeId: number | null;
  canCreate: boolean;
  onNewChat: () => void;
  onSelect: () => void;
}

export function ChatSidebar({ sessions, documentNames, activeId, canCreate, onNewChat, onSelect }: ChatSidebarProps) {
  return (
    <div className="flex h-full flex-col">
      <div className="space-y-3 border-b border-slate-200 p-4">
        <Button className="w-full" onClick={onNewChat} disabled={!canCreate} icon={<MessageSquarePlus className="h-4 w-4" />}>
          New chat
        </Button>
        {!canCreate && (
          <p className="text-xs text-slate-500">
            Chats need a completed document. <Link to="/documents" className="font-medium text-indigo-600">Upload one</Link>.
          </p>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-2">
        <p className="px-2 pb-2 pt-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Recent</p>

        {sessions === null && (
          <div className="space-y-2 p-2">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        )}

        {sessions?.length === 0 && (
          <p className="px-3 py-6 text-center text-sm text-slate-500">No chats yet. Start one with a document.</p>
        )}

        <ul className="space-y-0.5">
          {sessions?.map((session) => (
            <li key={session.session_id}>
              <Link
                to={`/chat/${session.session_id}`}
                onClick={onSelect}
                aria-current={session.session_id === activeId ? "page" : undefined}
                className={`flex items-start gap-3 rounded-lg px-3 py-2.5 transition-colors ${
                  session.session_id === activeId ? "bg-indigo-50 text-indigo-900" : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                <MessageSquareText className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">{session.title}</span>
                  <span className="block truncate text-xs text-slate-500">
                    {documentNames.get(session.document_id) ?? "Document"} · {formatRelative(session.updated_at)}
                  </span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
