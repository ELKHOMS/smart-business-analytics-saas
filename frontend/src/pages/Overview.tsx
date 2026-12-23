import { Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis, Cell, BarChart } from "recharts";
import { Link } from "react-router-dom";
import type { Breakdown, Kpis, Month, Recommendation } from "../api";
import { Badge, Card, Kpi, STATUS_TONE, State } from "../components/ui";
import { COLORS, money, monthLabel, num, pct, SERIES } from "../format";
import { useApi, useApp } from "../state";

export default function Overview() {
  const { query, me } = useApp();
  const cur = me.currency;
  const k = useApi<Kpis>(`/api/analytics/kpis?${query}`);
  const m = useApi<Month[]>(`/api/analytics/monthly?${query}`);
  const r = useApi<Breakdown[]>(`/api/analytics/breakdown?dim=region&${query}`);
  const recs = useApi<Recommendation[]>(`/api/analytics/recommendations?${query}`);

  if (k.data?.empty) return <EmptyCompany />;
  const c = k.data?.current;
  const ch = k.data?.change ?? {};
  return (
    <div className="page">
      <h1>Overview</h1>
      {k.data && <p className="muted small">Compared with {k.data.period.previous_from} to {k.data.period.previous_to}</p>}
      <State loading={k.loading && !k.data} error={k.error}>
        {c && (
          <div className="kpis">
            <Kpi label="Revenue (net)" value={money(c.revenue, cur, true)} change={ch.revenue} />
            <Kpi label="Gross profit" value={money(c.profit, cur, true)} change={ch.profit} />
            <Kpi label="Gross margin" value={pct(c.margin)} change={ch.margin} changeIsPoints />
            <Kpi label="Orders" value={num(c.orders)} change={ch.orders} />
            <Kpi label="Avg order value" value={money(c.aov, cur)} change={ch.aov} />
            <Kpi label="Active customers" value={num(c.customers)} change={ch.customers}
              hint={`${num(k.data!.new_customers)} ordered for the first time in this period`} />
          </div>
        )}
      </State>
      <div className="grid two">
        <Card title="Revenue and profit by month" className="span2">
          <State loading={m.loading && !m.data} error={m.error} empty={m.data?.length === 0}>
            <ResponsiveContainer width="100%" height={300}>
              <ComposedChart data={m.data ?? []}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tickFormatter={monthLabel} />
                <YAxis tickFormatter={(v) => money(v, "", true)} width={60} />
                <Tooltip formatter={(v) => money(Number(v), cur)} labelFormatter={(l) => monthLabel(String(l))} />
                <Legend />
                <Bar dataKey="revenue" name="Revenue" fill={COLORS.blue} radius={[4, 4, 0, 0]} />
                <Line dataKey="profit" name="Gross profit" stroke={COLORS.green} strokeWidth={2.5} dot={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </State>
        </Card>
        <Card title="Revenue by region">
          <State loading={r.loading && !r.data} error={r.error} empty={r.data?.length === 0}>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={r.data ?? []} layout="vertical" margin={{ left: 20 }}>
                <XAxis type="number" tickFormatter={(v) => money(v, "", true)} />
                <YAxis type="category" dataKey="region" width={100} />
                <Tooltip formatter={(v, _n, p) => [`${money(Number(v), cur)} (${pct((p.payload as Breakdown).share)})`, "Revenue"]} />
                <Bar dataKey="revenue" radius={[0, 4, 4, 0]}>
                  {(r.data ?? []).map((_, i) => <Cell key={i} fill={SERIES[i % SERIES.length]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </State>
        </Card>
        <Card title="What needs attention" subtitle="Generated from the numbers on this page">
          <State loading={recs.loading && !recs.data} error={recs.error} empty={recs.data?.length === 0}>
            <ul className="recs">
              {(recs.data ?? []).filter((x) => x.severity !== "info").slice(0, 4).map((x, i) => (
                <li key={i}><Badge tone={STATUS_TONE[x.severity]}>{x.area}</Badge> {x.finding}</li>
              ))}
            </ul>
          </State>
        </Card>
      </div>
    </div>
  );
}

function EmptyCompany() {
  return (
    <div className="page">
      <h1>Welcome</h1>
      <Card title="Your company has no sales data yet">
        <p>Go to <Link to="/data">Data</Link>, download the CSV template, fill it with your orders and upload it. The dashboards fill in as soon as the import finishes.</p>
      </Card>
    </div>
  );
}
