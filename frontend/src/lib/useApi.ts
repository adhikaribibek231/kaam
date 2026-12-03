"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";

interface Settled<T> {
  key: string;
  data?: T;
  error?: ApiError;
}

/**
 * GET `path` (pass null to skip). Re-fetches when the path changes or `reload()` is called.
 * Stale-while-revalidate: `data` keeps the previous result while a new one loads, so lists
 * don't flash empty on every filter change.
 */
export function useApi<T>(path: string | null) {
  const [tick, setTick] = useState(0);
  const [res, setRes] = useState<Settled<T> | null>(null);
  const key = path === null ? null : `${path}#${tick}`;

  useEffect(() => {
    if (key === null || path === null) return;
    let cancelled = false;
    api<T>(path)
      .then((data) => !cancelled && setRes({ key, data }))
      .catch((error) => !cancelled && setRes({ key, error }));
    return () => {
      cancelled = true;
    };
  }, [key, path]);

  const settled = res !== null && res.key === key;
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return {
    data: res?.data ?? null,
    error: settled ? (res.error ?? null) : null,
    loading: key !== null && !settled,
    reload,
  };
}

/**
 * If the current page no longer exists (you deleted or cancelled the last item on the
 * final page, or a filter shrank the result set), jump to the last real page instead of
 * showing a misleading empty list.
 */
export function useClampPage(data: { page: number; pages: number } | null, setPage: (p: number) => void) {
  useEffect(() => {
    if (data && data.page > data.pages) setPage(data.pages);
  }, [data, setPage]);
}
