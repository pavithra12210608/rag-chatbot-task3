import { AlertCircle, CheckCircle2, Clock3 } from "lucide-react";
import type { DocumentStatus } from "../../types/api";
import { Spinner } from "../common/feedback";

const STYLES: Record<DocumentStatus, { label: string; className: string }> = {
  pending: { label: "Pending", className: "bg-slate-100 text-slate-700 ring-slate-200" },
  processing: { label: "Processing", className: "bg-indigo-50 text-indigo-700 ring-indigo-200" },
  completed: { label: "Completed", className: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
  failed: { label: "Failed", className: "bg-red-50 text-red-700 ring-red-200" },
};

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const { label, className } = STYLES[status];

  const icon =
    status === "processing" ? (
      <Spinner className="h-3 w-3" />
    ) : status === "completed" ? (
      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
    ) : status === "failed" ? (
      <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
    ) : (
      <Clock3 className="h-3.5 w-3.5" aria-hidden="true" />
    );

  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${className}`}>
      {icon}
      {label}
    </span>
  );
}
