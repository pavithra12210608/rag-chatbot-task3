import { ApiError, apiRequest, buildUrl, toApiError } from "./http";
import { getToken, isTokenExpired } from "./tokenStorage";
import type { DocumentItem, DocumentListResponse, DocumentStatusResponse, UploadResponse } from "../types/api";

export const MAX_UPLOAD_BYTES = 25 * 1024 * 1024; // matches MAX_UPLOAD_SIZE_MB default
export const ACCEPTED_EXTENSIONS = [".pdf", ".txt"] as const;

export function listDocuments(): Promise<DocumentListResponse> {
  return apiRequest<DocumentListResponse>("/documents");
}

export function getDocumentStatus(documentId: number): Promise<DocumentStatusResponse> {
  return apiRequest<DocumentStatusResponse>(`/documents/${documentId}/status`);
}

export interface UploadProgress {
  loaded: number;
  total: number;
  percent: number;
}

/**
 * Uploads with XMLHttpRequest because fetch() cannot report upload progress.
 * Resolves with the 202 body; the document then processes in the background.
 */
export function uploadDocument(
  file: File,
  onProgress?: (progress: UploadProgress) => void,
  signal?: AbortSignal,
): Promise<UploadResponse> {
  const token = getToken();
  if (!token || isTokenExpired(token)) {
    return Promise.reject(new ApiError(401, "Your session has expired. Please sign in again."));
  }

  return new Promise<UploadResponse>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const form = new FormData();
    form.append("file", file);

    xhr.open("POST", buildUrl("/upload"));
    xhr.setRequestHeader("Authorization", `Bearer ${token}`);

    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable || !onProgress) return;
      onProgress({
        loaded: event.loaded,
        total: event.total,
        percent: Math.round((event.loaded / event.total) * 100),
      });
    };

    xhr.onload = async () => {
      if (xhr.status === 202) {
        resolve(JSON.parse(xhr.responseText) as UploadResponse);
        return;
      }
      // Build the same user-facing error as the JSON helpers.
      const fakeResponse = new Response(xhr.responseText, { status: xhr.status });
      reject(await toApiError(fakeResponse));
    };

    xhr.onerror = () => reject(new ApiError(0, "Upload failed. Check your connection and try again."));
    xhr.onabort = () => reject(new ApiError(0, "Upload cancelled."));

    signal?.addEventListener("abort", () => xhr.abort(), { once: true });
    xhr.send(form);
  });
}

export function isTerminal(status: DocumentItem["status"]): boolean {
  return status === "completed" || status === "failed";
}
