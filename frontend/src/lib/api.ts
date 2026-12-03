/**
 * Thin fetch wrapper around the backend.
 *
 * Auth lives entirely in httpOnly cookies, so this code never sees a token. When the
 * short-lived access cookie lapses the API answers 401; we silently call
 * /auth/refresh once (shared by all concurrent requests) and replay the request.
 */

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: { field: string; message: string }[] | null,
  ) {
    super(message);
  }
}

type Query = Record<string, string | number | boolean | undefined | null>;

interface Options {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  json?: unknown;
  form?: Record<string, string>;
  query?: Query;
  signal?: AbortSignal;
}

const NO_REFRESH = ["/auth/login", "/auth/register", "/auth/refresh", "/auth/logout"];
const expiredListeners = new Set<() => void>();
let refreshing: Promise<boolean> | null = null;

/** Called when a session can't be recovered (refresh failed). */
export function onSessionExpired(fn: () => void) {
  expiredListeners.add(fn);
  return () => void expiredListeners.delete(fn);
}

export function qs(query?: Query) {
  const params = new URLSearchParams();
  Object.entries(query ?? {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") params.set(k, String(v));
  });
  const s = params.toString();
  return s ? `?${s}` : "";
}

function send(path: string, o: Options) {
  const headers: Record<string, string> = {};
  let body: BodyInit | undefined;
  if (o.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(o.json);
  } else if (o.form) {
    body = new URLSearchParams(o.form);
  }
  return fetch(`/api/v1${path}${qs(o.query)}`, {
    method: o.method ?? "GET",
    headers,
    body,
    credentials: "same-origin",
    signal: o.signal,
  });
}

function refreshSession(): Promise<boolean> {
  refreshing ??= send("/auth/refresh", { method: "POST" })
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export async function api<T = void>(path: string, o: Options = {}): Promise<T> {
  let res = await send(path, o).catch(() => {
    throw new ApiError(0, "network", "Can't reach the server. Check your connection and try again.");
  });

  if (res.status === 401 && !NO_REFRESH.includes(path)) {
    if (await refreshSession()) {
      res = await send(path, o);
    } else {
      expiredListeners.forEach((fn) => fn());
    }
  }

  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const e = data?.error;
    throw new ApiError(res.status, e?.code ?? "error", e?.message ?? "Something went wrong", e?.details);
  }
  return data as T;
}

/** Map backend field errors onto react-hook-form fields. */
export function applyFieldErrors(
  err: unknown,
  setError: (name: never, e: { message: string }) => void,
): boolean {
  if (err instanceof ApiError && err.details?.length) {
    err.details.forEach((d) => setError(d.field as never, { message: d.message }));
    return true;
  }
  return false;
}
