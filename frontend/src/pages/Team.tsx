import { useEffect, useState, type FormEvent } from "react";
import { request, type AuditRow, type Role, type UserRow } from "../api";
import { Badge, Card } from "../components/ui";
import { useApp } from "../state";

export default function Team() {
  const { me } = useApp();
  const [users, setUsers] = useState<UserRow[]>([]);
  const [audit, setAudit] = useState<AuditRow[]>([]);
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "viewer" as Role });
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    request<UserRow[]>("/api/users").then(setUsers).catch((e) => setError(e.message));
    request<AuditRow[]>("/api/audit?limit=50").then(setAudit).catch(() => undefined);
  };
  useEffect(load, []);

  async function update(id: number, body: Partial<Pick<UserRow, "role" | "is_active">>) {
    setError(null);
    try {
      await request(`/api/users/${id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function add(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await request("/api/users", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) });
      setForm({ full_name: "", email: "", password: "", role: "viewer" });
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="page">
      <h1>Team and audit log</h1>
      {error && <div className="alert error">{error}</div>}
      <div className="grid two">
        <Card title="Members" subtitle="Admin: everything · Analyst: import data · Viewer: read dashboards">
          <table>
            <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th></tr></thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td>{u.full_name}</td><td className="small">{u.email}</td>
                  <td>
                    <select value={u.role} disabled={u.id === me.id} onChange={(e) => update(u.id, { role: e.target.value as Role })} aria-label={`Role of ${u.full_name}`}>
                      <option value="admin">admin</option><option value="analyst">analyst</option><option value="viewer">viewer</option>
                    </select>
                  </td>
                  <td>
                    {u.id === me.id ? <Badge tone="blue">you</Badge> : (
                      <button className="link" onClick={() => update(u.id, { is_active: !u.is_active })}>
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card title="Add a member">
          <form onSubmit={add} className="stack">
            <label>Full name<input required minLength={2} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></label>
            <label>Email<input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
            <label>Temporary password<input type="password" required minLength={8} autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></label>
            <label>Role<select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
              <option value="viewer">viewer</option><option value="analyst">analyst</option><option value="admin">admin</option>
            </select></label>
            <button className="primary">Add member</button>
          </form>
        </Card>
        <Card title="Recent activity" className="span2">
          <div className="table-wrap">
            <table>
              <thead><tr><th>Time (UTC)</th><th>User</th><th>Action</th><th>Detail</th></tr></thead>
              <tbody>
                {audit.map((a, i) => (
                  <tr key={i}><td className="small">{a.time.slice(0, 16).replace("T", " ")}</td><td className="small">{a.user ?? "–"}</td><td>{a.action}</td><td className="small">{a.detail}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  );
}
