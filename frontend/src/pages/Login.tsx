import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { login, register } from "../api";

const DEMO = [
  ["admin@nilehome.example", "Admin"],
  ["analyst@nilehome.example", "Analyst"],
  ["viewer@nilehome.example", "Viewer"],
] as const;

export default function Login({ mode = "login" }: { mode?: "login" | "register" }) {
  const navigate = useNavigate();
  const [form, setForm] = useState({ organization: "", full_name: "", email: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "login") await login(form.email, form.password);
      else await register(form);
      navigate("/");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="brand big"><img src="/favicon.svg" alt="" width={36} height={36} /> Smart Business Analytics</div>
        <p className="muted">Sales, profit, customers and forecasts for small businesses, in one dashboard.</p>
        <form onSubmit={submit}>
          {mode === "register" && (
            <>
              <label>Company name<input required minLength={2} value={form.organization} onChange={set("organization")} /></label>
              <label>Your name<input required minLength={2} value={form.full_name} onChange={set("full_name")} /></label>
            </>
          )}
          <label>Email<input type="email" required autoComplete="username" value={form.email} onChange={set("email")} /></label>
          <label>Password<input type="password" required minLength={mode === "register" ? 8 : 1}
            autoComplete={mode === "login" ? "current-password" : "new-password"} value={form.password} onChange={set("password")} /></label>
          {error && <div className="alert error">{error}</div>}
          <button className="primary wide" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create company account"}</button>
        </form>
        {mode === "login" ? (
          <>
            <div className="demo">
              <span className="muted small">Try the demo company (synthetic data). Password: <code>demo-only-password</code></span>
              <div className="row">
                {DEMO.map(([email, role]) => (
                  <button key={email} type="button" className="chip"
                    onClick={() => setForm({ ...form, email, password: "demo-only-password" })}>{role}</button>
                ))}
              </div>
            </div>
            <p className="small">New company? <Link to="/register">Create an account</Link></p>
          </>
        ) : (
          <p className="small">Already have an account? <Link to="/login">Sign in</Link></p>
        )}
      </div>
    </div>
  );
}
