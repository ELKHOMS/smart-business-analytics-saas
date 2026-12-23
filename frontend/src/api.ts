// Thin typed client for the FastAPI backend. The JWT lives in sessionStorage
// (cleared when the tab closes) and is sent as a Bearer token.

const TOKEN_KEY = "sba_token";

export const auth = {
  get token() {
    return sessionStorage.getItem(TOKEN_KEY);
  },
  set(token: string) {
    sessionStorage.setItem(TOKEN_KEY, token);
  },
  clear() {
    sessionStorage.removeItem(TOKEN_KEY);
  },
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function detail(body: unknown): string {
  if (body && typeof body === "object" && "detail" in body) {
    const d = (body as { detail: unknown }).detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) return d.map((e) => (e as { msg?: string }).msg ?? "Invalid input").join("; ");
  }
  return "Request failed";
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (auth.token) headers.set("Authorization", `Bearer ${auth.token}`);
  const res = await fetch(path, { ...init, headers });
  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    auth.clear();
    window.location.assign("/login");
  }
  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail(body));
  }
  return res.json() as Promise<T>;
}

export async function download(path: string, fallbackName: string) {
  const res = await fetch(path, { headers: { Authorization: `Bearer ${auth.token ?? ""}` } });
  if (!res.ok) throw new ApiError(res.status, "Download failed");
  const blob = await res.blob();
  const name = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? fallbackName;
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  URL.revokeObjectURL(url);
}

export async function login(email: string, password: string) {
  const body = new URLSearchParams({ username: email, password });
  const out = await request<{ access_token: string }>("/api/auth/login", { method: "POST", body });
  auth.set(out.access_token);
}

export async function register(data: { organization: string; full_name: string; email: string; password: string }) {
  const out = await request<{ access_token: string }>("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  auth.set(out.access_token);
}

// ---- types returned by the API
export type Role = "admin" | "analyst" | "viewer";
export interface Me { id: number; email: string; full_name: string; role: Role; organization: string; currency: string }
export interface Totals { revenue: number; profit: number; margin: number; orders: number; aov: number; customers: number; units: number; discounts: number }
export interface Kpis {
  empty?: boolean;
  current: Totals; previous: Totals; change: Partial<Record<keyof Totals, number | null>>; new_customers: number;
  period: { from: string; to: string; previous_from: string; previous_to: string };
}
export interface Month { month: string; gross_sales: number; discounts: number; revenue: number; cogs: number; profit: number; margin: number | null; orders: number }
export interface Breakdown { revenue: number; profit: number; margin: number | null; orders: number; units: number; share: number; [dim: string]: string | number | null }
export interface ProductRow { product: string; category: string; revenue: number; profit: number; margin: number | null; units: number; orders: number; avg_discount: number; growth: number | null; status: string }
export interface CustomerRow { customer: string; segment: string | null; revenue: number; profit: number; orders: number; last_order: string }
export interface SegmentRow { segment: string; customers: number; revenue: number; revenue_share: number; avg_recency_days: number; avg_orders: number; action: string }
export interface Forecast {
  ok: boolean; reason?: string; method?: string; next_quarter_total?: number;
  history?: { month: string; revenue: number }[];
  forecast?: { month: string; revenue: number; low: number; high: number }[];
  backtest?: { months: number; mape: number; points: { month: string; actual: number; predicted: number }[] } | null;
}
export interface Recommendation { severity: "high" | "medium" | "info"; area: string; finding: string; action: string }
export interface FilterOptions { regions: string[]; categories: string[]; channels: string[]; date_min: string | null; date_max: string | null; organization: string; currency: string }
export interface UserRow { id: number; email: string; full_name: string; role: Role; is_active: boolean; created_at: string }
export interface AuditRow { time: string; action: string; detail: string; user: string | null }
