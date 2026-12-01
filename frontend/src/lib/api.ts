// One small fetch wrapper for the whole app.
//
// Requests go to /api/* on this origin (Next.js forwards them to FastAPI), so the
// HttpOnly session cookie is sent automatically and never touched by this code.

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }

  /** Field-level messages from a 422 response: { email: "…" } */
  get fields(): Record<string, string> {
    if (!Array.isArray(this.details)) return {};
    const out: Record<string, string> = {};
    for (const item of this.details as { field?: string; message?: string }[]) {
      if (item.field && item.message && !out[item.field]) out[item.field] = item.message;
    }
    return out;
  }
}

interface Options {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  /** Set false on the login/register calls, where a 401 is an answer, not an expired session. */
  redirectOn401?: boolean;
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const { method = "GET", body, redirectOn401 = true } = options;
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      credentials: "same-origin",
      cache: "no-store",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network_error", "Could not reach Setora. Check your connection and try again.");
  }

  if (response.status === 401 && redirectOn401 && typeof window !== "undefined") {
    // The session ended (expired or logged out elsewhere): go back to the login page.
    const next = encodeURIComponent(window.location.pathname);
    window.location.assign(`/login?next=${next}`);
  }

  const text = await response.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!response.ok) {
    const error = (data as { error?: { code?: string; message?: string; details?: unknown } } | null)?.error;
    throw new ApiError(
      response.status,
      error?.code ?? "unexpected_error",
      error?.message ?? "Something went wrong. Please try again.",
      error?.details
    );
  }
  return data as T;
}
