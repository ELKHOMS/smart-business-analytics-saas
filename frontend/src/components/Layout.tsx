import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { auth } from "../api";
import { useApp } from "../state";
import FilterBar from "./FilterBar";

const NAV = [
  ["/", "Overview", "◧"],
  ["/sales", "Sales & P&L", "▤"],
  ["/products", "Products", "▣"],
  ["/customers", "Customers", "◉"],
  ["/forecast", "Forecast", "↗"],
  ["/insights", "Insights", "✦"],
  ["/data", "Data", "⇪"],
] as const;

export default function Layout({ showFilters = true }: { showFilters?: boolean }) {
  const { me, options } = useApp();
  const navigate = useNavigate();
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><img src="/favicon.svg" alt="" width={28} height={28} /> Smart Analytics</div>
        <nav>
          {NAV.map(([to, label, icon]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>
              <span className="icon" aria-hidden>{icon}</span>{label}
            </NavLink>
          ))}
          {me.role === "admin" && (
            <NavLink to="/team" className={({ isActive }) => (isActive ? "active" : "")}>
              <span className="icon" aria-hidden>☰</span>Team & audit
            </NavLink>
          )}
        </nav>
        <div className="me">
          <strong>{me.full_name}</strong>
          <span className="muted small">{me.email}</span>
          <span className="muted small">{options.organization} · <span className="role">{me.role}</span></span>
          <button className="link" onClick={() => { auth.clear(); navigate("/login"); }}>Sign out</button>
        </div>
      </aside>
      <main className="content">
        {showFilters && options.date_max && <FilterBar />}
        <Outlet />
      </main>
    </div>
  );
}
