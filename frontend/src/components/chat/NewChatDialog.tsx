import { useState } from "react";
import { FileText, Loader2 } from "lucide-react";
import { Modal } from "../common/Modal";
import { Button } from "../common/Button";
import { Alert } from "../common/feedback";
import { StatusBadge } from "../documents/StatusBadge";
import { createSession } from "../../services/chat";
import { ApiError } from "../../services/http";
import type { DocumentItem } from "../../types/api";

interface NewChatDialogProps {
  open: boolean;
  documents: DocumentItem[];
  onClose: () => void;
  onCreated: (sessionId: number) => void;
}

/** Only completed documents can be chatted with, so other rows are disabled. */
export function NewChatDialog({ open, documents, onClose, onCreated }: NewChatDialogProps) {
  const [selected, setSelected] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function create() {
    if (selected === null) return;
    setCreating(true);
    setError(null);
    try {
      const chosen = documents.find((doc) => doc.id === selected);
      const session = await createSession(selected, chosen ? `Chat about ${chosen.filename}` : undefined);
      setSelected(null);
      onCreated(session.session_id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start a chat. Please try again.");
    } finally {
      setCreating(false);
    }
  }

  return (
    <Modal
      open={open}
      title="Start a chat"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button onClick={create} disabled={selected === null} loading={creating}>
            Start chat
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">Choose a processed document to ask questions about.</p>

        {error && <Alert tone="error">{error}</Alert>}

        {documents.length === 0 ? (
          <p className="rounded-lg bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">No documents yet.</p>
        ) : (
          <ul role="radiogroup" aria-label="Documents" className="space-y-2">
            {documents.map((doc) => {
              const ready = doc.status === "completed";
              const isSelected = selected === doc.id;
              return (
                <li key={doc.id}>
                  <button
                    type="button"
                    role="radio"
                    aria-checked={isSelected}
                    disabled={!ready}
                    onClick={() => setSelected(doc.id)}
                    className={`flex w-full items-center gap-3 rounded-xl border px-4 py-3 text-left transition-colors ${
                      isSelected ? "border-indigo-500 bg-indigo-50 ring-1 ring-indigo-500" : "border-slate-200 hover:border-slate-300"
                    } disabled:cursor-not-allowed disabled:opacity-60`}
                  >
                    <FileText className="h-5 w-5 shrink-0 text-slate-400" aria-hidden="true" />
                    <span className="min-w-0 flex-1 truncate text-sm font-medium text-slate-900">{doc.filename}</span>
                    <StatusBadge status={doc.status} />
                  </button>
                </li>
              );
            })}
          </ul>
        )}

        {creating && (
          <p className="flex items-center gap-2 text-xs text-slate-500">
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> Creating chat…
          </p>
        )}
      </div>
    </Modal>
  );
}
