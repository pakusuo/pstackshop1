"use client";

import { useEffect, useState } from "react";

import { api } from "./client";

type State<T> = { data?: T; error?: unknown };

// GET `path` on mount and whenever `reload()` is called.
export function useApiData<T>(path: string) {
  const [state, setState] = useState<State<T>>({});
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let active = true;
    api<T>(path).then(
      (data) => active && setState({ data }),
      (error: unknown) => active && setState({ error }),
    );
    return () => {
      active = false;
    };
  }, [path, nonce]);

  return { ...state, reload: () => setNonce((n) => n + 1) };
}
