import { ApiError, apiRequest, buildUrl, jsonBody, toApiError } from "./http";
import { getToken } from "./tokenStorage";
import type { MessageResponse, ProfilePictureResponse, TokenResponse, User } from "../types/api";

export function register(input: { name: string; email: string; password: string }): Promise<User> {
  return apiRequest<User>("/auth/register", { auth: false, ...jsonBody(input) });
}

/**
 * The backend's login endpoint is OAuth2 password-form based: the email is
 * sent in the `username` field, as form-encoded data (not JSON).
 */
export async function login(email: string, password: string): Promise<TokenResponse> {
  const body = new URLSearchParams({ username: email, password });

  return apiRequest<TokenResponse>("/auth/login", {
    auth: false,
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
}

export function getMe(): Promise<User> {
  return apiRequest<User>("/auth/me");
}

export function updateProfile(input: { name: string }): Promise<User> {
  return apiRequest<User>("/auth/me", { ...jsonBody(input), method: "PATCH" });
}

export function changePassword(input: { current_password: string; new_password: string }): Promise<MessageResponse> {
  return apiRequest<MessageResponse>("/auth/me/password", { ...jsonBody(input), method: "PATCH" });
}

/** Multipart upload of a profile picture (JPEG, PNG or WebP, max 2 MB). */
export async function uploadProfilePicture(file: File): Promise<ProfilePictureResponse> {
  const token = getToken();
  if (!token) throw new ApiError(401, "Your session has expired. Please sign in again.");

  const form = new FormData();
  form.append("file", file);

  const response = await fetch(buildUrl("/auth/me/profile-picture"), {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });

  if (!response.ok) throw await toApiError(response);
  return (await response.json()) as ProfilePictureResponse;
}
