"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";

/**
 * Load data from the API for a client component.
 * Pass null as the path to skip loading (for example while an id is unknown).
 * While reloading, the previous data stays on screen instead of flashing a skeleton.
 */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(path !== null);
  const latest = useRef(0);

  const load = useCallback(async () => {
    if (path === null) return;
    const request = ++latest.current;
    setLoading(true);
    try {
      const result = await api<T>(path);
      if (request === latest.current) {
        setData(result);
        setError(null);
      }
    } catch (caught) {
      if (request === latest.current) setError(caught as ApiError);
    } finally {
      if (request === latest.current) setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    void load();
  }, [load]);

  return { data, error, loading, reload: load, setData };
}
