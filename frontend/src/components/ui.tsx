import type { ReactNode } from "react";
import { pct } from "../format";

export function Card({ title, subtitle, children, actions, className = "" }: { title?: string; subtitle?: string; children: ReactNode; actions?: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <header className="card-head">
          <div>
            {title && <h3>{title}</h3>}
            {subtitle && <p className="muted small">{subtitle}</p>}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

export function Kpi({ label, value, change, changeIsPoints = false, hint }: { label: string; value: string; change?: number | null; changeIsPoints?: boolean; hint?: string }) {
  let delta = null;
  if (change !== undefined) {
    if (change === null) delta = <span className="delta muted">no prior data</span>;
    else {
      const up = change >= 0;
      const text = changeIsPoints ? `${up ? "+" : ""}${(change * 100).toFixed(1)} pts` : `${up ? "+" : ""}${pct(change)}`;
      delta = <span className={`delta ${up ? "up" : "down"}`}>{up ? "▲" : "▼"} {text}</span>;
    }
  }
  return (
    <div className="kpi" title={hint}>
      <span className="kpi-label">{label}</span>
      <span className="kpi-value">{value}</span>
      {delta}
    </div>
  );
}

export function Badge({ children, tone = "slate" }: { children: ReactNode; tone?: "green" | "red" | "orange" | "blue" | "slate" | "purple" }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}

export function State({ loading, error, empty, children }: { loading?: boolean; error?: string | null; empty?: boolean; children: ReactNode }) {
  if (error) return <div className="alert error">{error}</div>;
  if (loading) return <div className="skeleton" />;
  if (empty) return <div className="muted pad">No data for this selection.</div>;
  return <>{children}</>;
}

export const STATUS_TONE: Record<string, "green" | "red" | "orange" | "blue" | "slate" | "purple"> = {
  Star: "green", "Loss-making": "red", Declining: "orange", "Low margin": "purple", Steady: "slate",
  high: "red", medium: "orange", info: "blue",
};
