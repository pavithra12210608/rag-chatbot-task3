import { ACCEPTED_EXTENSIONS, MAX_UPLOAD_BYTES } from "../services/documents";
import { formatBytes } from "./format";

export const PROFILE_PICTURE_TYPES = ["image/jpeg", "image/png", "image/webp"] as const;
export const MAX_PROFILE_PICTURE_BYTES = 2 * 1024 * 1024;

// Pragmatic email check. The server performs the authoritative validation.
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isValidEmail(value: string): boolean {
  return EMAIL_PATTERN.test(value.trim());
}

/** Mirrors the backend rule (min 8, max 128 characters). */
export function passwordProblem(value: string): string | null {
  if (value.length < 8) return "Use at least 8 characters.";
  if (value.length > 128) return "Use at most 128 characters.";
  return null;
}

export function validateUploadFile(file: File): string | null {
  const name = file.name.toLowerCase();
  const allowed = ACCEPTED_EXTENSIONS.some((extension) => name.endsWith(extension));
  if (!allowed) return `"${file.name}" is not supported. Upload a PDF or TXT file.`;
  if (file.size === 0) return `"${file.name}" is empty.`;
  if (file.size > MAX_UPLOAD_BYTES) {
    return `"${file.name}" is ${formatBytes(file.size)}. The maximum size is ${formatBytes(MAX_UPLOAD_BYTES)}.`;
  }
  return null;
}

export function validateProfilePicture(file: File): string | null {
  if (!(PROFILE_PICTURE_TYPES as readonly string[]).includes(file.type)) {
    return "Choose a JPEG, PNG or WebP image.";
  }
  if (file.size > MAX_PROFILE_PICTURE_BYTES) {
    return `The image is ${formatBytes(file.size)}. The maximum size is 2 MB.`;
  }
  return null;
}
