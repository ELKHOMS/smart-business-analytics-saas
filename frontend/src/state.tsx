import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { request, type FilterOptions, type Me } from "./api";

export interface Selection { from: string; to: string; region: string[]; category: string[]; channel: string[] }

interface Ctx {
  me: Me;
  options: FilterOptions;
  selection: Selection;
  setSelection: (s: Selection) => void;
  query: string;          // ready-made query string for analytics endpoints
  refreshData: () => void; // call after an import so every page reloads
  version: number;
}

const AppContext = createContext<Ctx | null>(null);

export function useApp(): Ctx {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp outside provider");
  return ctx;
}

function lastTwelveMonths(max: string | null): { from: string; to: string } {
  if (!max) return { from: "", to: "" };
  const end = new Date(max + "T00:00:00");
  const start = new Date(end.getFullYear() - 1, end.getMonth(), end.getDate() + 1);
  const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  return { from: iso(start), to: max };
}

export function AppProvider({ me, children }: { me: Me; children: ReactNode }) {
  const [options, setOptions] = useState<FilterOptions | null>(null);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    request<FilterOptions>("/api/analytics/filters").then((o) => {
      setOptions(o);
      setSelection((s) => s ?? { ...lastTwelveMonths(o.date_max), region: [], category: [], channel: [] });
    });
  }, [version]);

  const refreshData = useCallback(() => {
    setSelection(null);
    setVersion((v) => v + 1);
  }, []);

  const query = useMemo(() => {
    if (!selection) return "";
    const p = new URLSearchParams();
    if (selection.from) p.set("date_from", selection.from);
    if (selection.to) p.set("date_to", selection.to);
    selection.region.forEach((r) => p.append("region", r));
    selection.category.forEach((c) => p.append("category", c));
    selection.channel.forEach((c) => p.append("channel", c));
    return p.toString();
  }, [selection]);

  if (!options || !selection) return <div className="center muted">Loading…</div>;
  return (
    <AppContext.Provider value={{ me, options, selection, setSelection, query, refreshData, version }}>
      {children}
    </AppContext.Provider>
  );
}

/** Fetch JSON for a path and re-fetch whenever the path changes. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!path) return;
    let alive = true;
    setLoading(true);
    setError(null);
    request<T>(path)
      .then((d) => alive && setData(d))
      .catch((e: Error) => alive && setError(e.message))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [path]);
  return { data, error, loading };
}
