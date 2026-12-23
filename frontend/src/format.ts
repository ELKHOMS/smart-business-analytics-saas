export const money = (v: number | null | undefined, cur = "EGP", compact = false) =>
  v == null
    ? "–"
    : `${new Intl.NumberFormat("en", { notation: compact ? "compact" : "standard", maximumFractionDigits: compact ? 1 : 0 }).format(v)} ${cur}`;
export const num = (v: number | null | undefined) => (v == null ? "–" : new Intl.NumberFormat("en").format(Math.round(v)));
export const pct = (v: number | null | undefined, digits = 1) => (v == null ? "–" : `${(v * 100).toFixed(digits)}%`);
export const monthLabel = (iso: string) =>
  new Date(iso + "T00:00:00").toLocaleDateString("en", { month: "short", year: "2-digit" });
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const COLORS = { blue: "#2563eb", green: "#059669", orange: "#ea580c", red: "#dc2626", purple: "#7c3aed", slate: "#64748b", teal: "#0d9488" };
export const SERIES = [COLORS.blue, COLORS.orange, COLORS.green, COLORS.purple, COLORS.teal, COLORS.red];
