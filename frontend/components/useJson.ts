"use client";
import { useEffect, useState } from "react";
import { dataUrl } from "@/lib/client-data";

export type JsonState<T> = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; data: T };

/** Fetches a static exported JSON file in the browser. Errors become an explicit state, never fabricated data. */
export function useJson<T>(name: string): JsonState<T> {
  const [state, setState] = useState<JsonState<T>>({ status: "loading" });
  useEffect(() => {
    let alive = true;
    fetch(dataUrl(name))
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json() as Promise<T>; })
      .then((data) => alive && setState({ status: "ready", data }))
      .catch((e: Error) => alive && setState({ status: "error", message: e.message }));
    return () => { alive = false; };
  }, [name]);
  return state;
}
