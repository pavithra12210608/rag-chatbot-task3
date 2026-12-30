import { AlertTriangle, FileText, Search } from "lucide-react";
import type { DocumentItem } from "../../types/api";
import { formatDateTime, formatRelative } from "../../utils/format";
import { StatusBadge } from "./StatusBadge";

export function DocumentList({ documents }: { documents: DocumentItem[] }) {
  return (
    <ul className="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white">
      {documents.map((doc) => (
        <li key={doc.id} className="flex flex-col gap-3 px-4 py-4 sm:flex-row sm:flex-wrap sm:items-center sm:gap-x-4 sm:gap-y-3 sm:px-5">
          <div className="flex min-w-0 flex-1 basis-0 items-center gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-500">
              <FileText className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-slate-900" title={doc.filename}>
                {doc.filename}
              </p>
              <p className="text-xs text-slate-500" title={formatDateTime(doc.uploaded_at)}>
                Uploaded {formatRelative(doc.uploaded_at)}
                {doc.processed_at && doc.status === "completed" && ` · processed ${formatRelative(doc.processed_at)}`}
              </p>
            </div>
          </div>

          <div className="flex items-center justify-between gap-3 sm:justify-end">
            <StatusBadge status={doc.status} />
          </div>

          {doc.status === "failed" && (
            <div className="flex w-full items-start gap-2 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>{doc.error_message ?? "Processing failed. Upload the file again."}</span>
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

export function DocumentSearch({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <label className="relative block w-full sm:max-w-xs">
      <span className="sr-only">Search documents</span>
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
      <input
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Search by file name"
        className="block w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
      />
    </label>
  );
}
