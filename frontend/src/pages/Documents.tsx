import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { FileText, Loader2, XCircle } from "lucide-react";
import { PageHeader } from "../components/common/PageHeader";
import { Alert, EmptyState, Skeleton, Spinner } from "../components/common/feedback";
import { buttonClass } from "../components/common/Button";
import { DropZone } from "../components/documents/DropZone";
import { DocumentList, DocumentSearch } from "../components/documents/DocumentList";
import { useToast } from "../context/ToastContext";
import { listDocuments, uploadDocument, isTerminal, type UploadProgress } from "../services/documents";
import { useStatusPolling } from "../hooks/useStatusPolling";
import { ApiError } from "../services/http";
import type { DocumentItem, DocumentStatus } from "../types/api";
import { formatBytes } from "../utils/format";
import { validateUploadFile } from "../utils/validation";

interface UploadJob {
  key: number;
  file: File;
  state: "waiting" | "uploading" | "done" | "error";
  progress: number;
  message?: string;
}

export default function Documents() {
  const { notify } = useToast();
  const [documents, setDocuments] = useState<DocumentItem[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [jobs, setJobs] = useState<UploadJob[]>([]);
  const [uploading, setUploading] = useState(false);
  const nextKey = useRef(1);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const load = useCallback(async () => {
    try {
      const response = await listDocuments();
      if (!mounted.current) return;
      setDocuments(response.documents);
      setLoadError(null);
    } catch (error) {
      if (!mounted.current) return;
      setLoadError(error instanceof ApiError ? error.message : "Could not load your documents.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const inProgressIds = useMemo(
    () => (documents ?? []).filter((doc) => !isTerminal(doc.status)).map((doc) => doc.id),
    [documents],
  );

  // Live status: update the badge on each check, and refresh the list when a document finishes.
  useStatusPolling(
    inProgressIds,
    (id, status: DocumentStatus, errorMessage) => {
      setDocuments((current) =>
        current?.map((doc) => (doc.id === id ? { ...doc, status, error_message: errorMessage } : doc)) ?? current,
      );
    },
    (_id, status) => {
      void load();
      if (status === "completed") notify("success", "A document finished processing and is ready to chat.");
      else notify("error", "A document could not be processed. See the error details below.");
    },
  );

  const updateJob = (key: number, patch: Partial<UploadJob>) => {
    if (!mounted.current) return;
    setJobs((current) => current.map((job) => (job.key === key ? { ...job, ...patch } : job)));
  };

  async function handleFiles(files: File[]) {
    const accepted: UploadJob[] = [];
    for (const file of files) {
      const problem = validateUploadFile(file);
      if (problem) {
        notify("error", problem);
        continue;
      }
      accepted.push({ key: nextKey.current++, file, state: "waiting", progress: 0 });
    }
    if (accepted.length === 0) return;

    setJobs((current) => [...current.filter((job) => job.state === "waiting" || job.state === "uploading"), ...accepted]);
    setUploading(true);

    // Upload one at a time: simpler progress feedback, and gentler on the API.
    for (const job of accepted) {
      if (!mounted.current) break;
      updateJob(job.key, { state: "uploading" });
      try {
        await uploadDocument(job.file, (progress: UploadProgress) => updateJob(job.key, { progress: progress.percent }));
        updateJob(job.key, { state: "done", progress: 100, message: "Uploaded. Processing has started." });
      } catch (error) {
        const message = error instanceof ApiError ? error.message : "Upload failed. Please try again.";
        updateJob(job.key, { state: "error", message });
        notify("error", `${job.file.name}: ${message}`);
      }
    }

    if (mounted.current) {
      setUploading(false);
      await load();
    }
  }

  const visible = useMemo(() => {
    const term = search.trim().toLowerCase();
    return (documents ?? []).filter((doc) => !term || doc.filename.toLowerCase().includes(term));
  }, [documents, search]);

  const activeJobs = jobs.filter((job) => job.state !== "done");

  return (
    <>
      <PageHeader
        title="Documents"
        description="Upload PDF or TXT files. Each file is processed in the background, then you can chat with it."
        actions={
          <Link to="/chat" className={buttonClass("secondary", "sm")}>
            Open chat
          </Link>
        }
      />

      <div className="space-y-6">
        <DropZone disabled={uploading} onFiles={handleFiles} />

        {activeJobs.length > 0 && (
          <div className="space-y-2 rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-sm font-medium text-slate-900">Uploads</p>
            {activeJobs.map((job) => (
              <div key={job.key} className="space-y-1.5">
                <div className="flex items-center gap-2 text-sm">
                  <FileText className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
                  <span className="min-w-0 flex-1 truncate text-slate-700" title={job.file.name}>{job.file.name}</span>
                  <span className="text-xs text-slate-500">{formatBytes(job.file.size)}</span>
                  {job.state === "uploading" && <Loader2 className="h-4 w-4 animate-spin text-indigo-600" aria-hidden="true" />}
                  {job.state === "waiting" && <span className="text-xs text-slate-400">Waiting</span>}
                  {job.state === "error" && <XCircle className="h-4 w-4 text-red-600" aria-label="Failed" />}
                </div>
                {job.state === "uploading" && (
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={job.progress} aria-valuemin={0} aria-valuemax={100}>
                    <div className="h-full rounded-full bg-indigo-600 transition-all" style={{ width: `${job.progress}%` }} />
                  </div>
                )}
                {job.state === "error" && job.message && <p className="text-xs text-red-600">{job.message}</p>}
              </div>
            ))}
          </div>
        )}

        {jobs.some((job) => job.state === "done") && activeJobs.length === 0 && (
          <Alert tone="success">Upload complete. Processing continues in the background.</Alert>
        )}

        <section aria-labelledby="doc-list-heading" className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <h2 id="doc-list-heading" className="text-base font-semibold text-slate-900">
              Your documents
              {documents && <span className="ml-2 text-sm font-normal text-slate-500">({documents.length})</span>}
            </h2>
            <DocumentSearch value={search} onChange={setSearch} />
          </div>

          {loadError && (
            <Alert tone="error">
              {loadError}{" "}
              <button type="button" onClick={() => void load()} className="font-medium underline">
                Try again
              </button>
            </Alert>
          )}

          {documents === null && !loadError && (
            <div className="space-y-3">
              {[0, 1, 2].map((key) => (
                <Skeleton key={key} className="h-16 w-full" />
              ))}
            </div>
          )}

          {documents && documents.length === 0 && (
            <EmptyState
              icon={<FileText className="h-6 w-6" />}
              title="No documents yet"
              description="Upload a PDF or TXT file above to get started."
            />
          )}

          {documents && documents.length > 0 && visible.length === 0 && (
            <p className="py-8 text-center text-sm text-slate-500">No documents match “{search}”.</p>
          )}

          {visible.length > 0 && <DocumentList documents={visible} />}

          {documents && documents.some((doc) => !isTerminal(doc.status)) && (
            <p className="flex items-center gap-2 text-xs text-slate-500">
              <Spinner className="h-3 w-3" /> Checking processing status automatically.
            </p>
          )}
        </section>
      </div>
    </>
  );
}
