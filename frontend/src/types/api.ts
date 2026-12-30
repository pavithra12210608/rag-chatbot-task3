// Shapes returned by the existing FastAPI backend (see app/schemas and the
// route handlers). Keep these in sync with the backend; do not invent fields.

export type DocumentStatus = "pending" | "processing" | "completed" | "failed";

export interface User {
  id: number;
  name: string;
  email: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
}

export interface DocumentItem {
  id: number;
  filename: string;
  status: DocumentStatus;
  error_message: string | null;
  uploaded_at: string | null;
  processed_at: string | null;
}

export interface DocumentListResponse {
  documents: DocumentItem[];
}

export interface UploadResponse {
  document_id: number;
  filename: string;
  status: DocumentStatus;
  message: string;
}

export interface DocumentStatusResponse {
  document_id: number;
  status: DocumentStatus;
  error_message: string | null;
  processed_at: string | null;
}

export interface ChatSession {
  session_id: number;
  document_id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface SessionListResponse {
  sessions: ChatSession[];
}

export interface CreatedSession {
  session_id: number;
  document_id: number;
  title: string;
  created_at: string;
}

export interface StoredMessage {
  message_id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface SessionMessagesResponse {
  session_id: number;
  document_id: number;
  messages: StoredMessage[];
}

export interface Source {
  document_name: string;
  filename: string;
  page: number | null;
  chunk_index: number;
  distance: number;
}

export interface ChatResponse {
  session_id: number;
  document_id: number;
  question: string;
  answer: string;
  sources: Source[];
}

export interface MessageResponse {
  message: string;
}

export interface ProfilePictureResponse {
  message: string;
  // The backend returns an internal server path here. The UI never displays it.
  profile_picture_path: string;
}
