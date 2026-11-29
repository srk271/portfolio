import type { ApiErrorBody } from "./types";

/** Error thrown by `apiFetch` for every non-2xx response (API.md §2) and for network failures. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown> | null;

  constructor(status: number, code: string, message: string, details: Record<string, unknown> | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function isNotConfiguredError(error: unknown): boolean {
  return isApiError(error) && error.code === "anthropic_not_configured";
}

// ----- 401 handling ------------------------------------------------------------
type UnauthorizedHandler = (path: string) => void;
let unauthorizedHandler: UnauthorizedHandler | null = null;

/** AuthGate registers a router-aware handler; any `401 auth_required` calls it. */
export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler;
}

// ----- Query strings -------------------------------------------------------------
export type QueryValue = string | number | boolean | null | undefined | readonly string[];
export type QueryParams = Record<string, QueryValue>;

/** Builds `?a=1&b=x,y` skipping empty values. Arrays are comma-joined (API.md §1.1). */
export function toQuery(params: QueryParams): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined) continue;
    if (Array.isArray(value)) {
      if (value.length === 0) continue;
      search.set(key, value.join(","));
      continue;
    }
    if (typeof value === "string") {
      const trimmed = value.trim();
      if (trimmed === "") continue;
      search.set(key, trimmed);
      continue;
    }
    search.set(key, String(value));
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

// ----- Fetch wrapper -------------------------------------------------------------
export interface ApiFetchInit extends Omit<RequestInit, "body"> {
  json?: unknown;
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== "object" || value === null || !("error" in value)) return false;
  const err = (value as { error: unknown }).error;
  return typeof err === "object" && err !== null && "code" in err && "message" in err;
}

function fallbackMessage(status: number): string {
  if (status === 404) return "The requested resource was not found.";
  if (status >= 500) {
    return `The backend API is unreachable or returned an unexpected response (HTTP ${status}). Make sure the server is running on port 8000, then retry.`;
  }
  return `Request failed (HTTP ${status}).`;
}

async function toApiError(response: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    const text = await response.text();
    body = text ? JSON.parse(text) : null;
  } catch {
    body = null;
  }
  if (isErrorBody(body)) {
    return new ApiError(response.status, body.error.code, body.error.message, body.error.details ?? null);
  }
  return new ApiError(response.status, `http_${response.status}`, fallbackMessage(response.status));
}

/**
 * Typed fetch for `/api/*`. `path` is relative to `/api`, e.g. `/companies?page=2`.
 * Throws `ApiError` for non-2xx responses and network failures. Returns `undefined` for 204.
 */
export async function apiFetch<T>(path: string, init: ApiFetchInit = {}): Promise<T> {
  const { json, headers, ...rest } = init;
  const finalHeaders = new Headers(headers);
  finalHeaders.set("Accept", "application/json");
  let body: BodyInit | undefined;
  if (json !== undefined) {
    finalHeaders.set("Content-Type", "application/json");
    body = JSON.stringify(json);
  }

  let response: Response;
  try {
    response = await fetch(`/api${path}`, { credentials: "same-origin", ...rest, headers: finalHeaders, body });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError(
      0,
      "network_error",
      "Can't reach the backend API. Make sure the server is running on port 8000, then retry.",
    );
  }

  if (!response.ok) {
    const error = await toApiError(response);
    if (error.status === 401 && error.code === "auth_required" && unauthorizedHandler) {
      unauthorizedHandler(window.location.pathname + window.location.search);
    }
    throw error;
  }

  if (response.status === 204) return undefined as T;
  const text = await response.text();
  if (!text) return undefined as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new ApiError(
      response.status,
      "invalid_response",
      "The server returned a response that is not JSON. Is the backend API running behind /api?",
    );
  }
}

/** Downloads a binary file from `/api${path}` and saves it with the server-provided filename. */
export async function downloadFile(path: string, fallbackName: string): Promise<string> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "network_error", "Can't reach the backend API. Make sure the server is running on port 8000.");
  }
  if (!response.ok) {
    const error = await toApiError(response);
    if (error.status === 401 && error.code === "auth_required" && unauthorizedHandler) {
      unauthorizedHandler(window.location.pathname + window.location.search);
    }
    throw error;
  }
  const contentType = response.headers.get("Content-Type") ?? "";
  if (contentType.includes("text/html")) {
    throw new ApiError(response.status, "invalid_response", "The export endpoint returned a web page instead of a file. Is the backend running?");
  }
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition);
  const filename = match ? decodeURIComponent(match[1]) : fallbackName;
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
  return filename;
}
