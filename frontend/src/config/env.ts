/**
 * Build-time configuration. Only non-secret values belong here.
 * VITE_API_BASE_URL is bundled into the app, so never put credentials in it.
 */
const raw = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api";

export const API_BASE_URL = raw.replace(/\/+$/, "");
