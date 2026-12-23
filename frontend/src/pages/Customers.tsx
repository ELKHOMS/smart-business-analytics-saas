import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CustomerRow, SegmentRow } from "../api";
import { Card, State } from "../components/ui";
import { money, num, pct, SERIES } from "../format";
import { useApi, useApp } from "../state";

export default function Customers() {
  const { query, me } = useApp();
  const seg = useApi<{ summary: SegmentRow[] }>(`/api/analytics/segments?${query}`);
  const top = useApi<CustomerRow[]>(`/api/analytics/customers?n=15&${query}`);
  const rows = seg.data?.summary ?? [];
  return (
    <div className="page">
      <h1>Customers</h1>
      <p className="muted">RFM segmentation: each customer gets 1-5 points for how recently (R) and how often (F) they bought and how much they spent (M), within the selected period.</p>
      <div className="grid two">
        <Card title="Revenue share by segment">
          <State loading={seg.loading && !seg.data} error={seg.error} empty={rows.length === 0}>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={rows} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tickFormatter={(v) => pct(v, 0)} />
                <YAxis type="category" dataKey="segment" width={130} />
                <Tooltip formatter={(v, _n, p) => [`${pct(Number(v))} · ${num((p.payload as SegmentRow).customers)} customers`, "Revenue share"]} />
                <Bar dataKey="revenue_share" radius={[0, 4, 4, 0]}>
                  {rows.map((_, i) => <Cell key={i} fill={SERIES[i % SERIES.length]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </State>
        </Card>
        <Card title="What to do with each segment">
          <State loading={seg.loading && !seg.data} error={seg.error} empty={rows.length === 0}>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Segment</th><th>Customers</th><th>Revenue</th><th>Days since last order</th><th>Suggested action</th></tr></thead>
                <tbody>
                  {rows.map((s) => (
                    <tr key={s.segment}>
                      <td><strong>{s.segment}</strong></td><td>{num(s.customers)}</td><td>{pct(s.revenue_share)}</td>
                      <td>{num(s.avg_recency_days)}</td><td className="small">{s.action}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </State>
        </Card>
        <Card title="Top customers" className="span2">
          <State loading={top.loading && !top.data} error={top.error} empty={top.data?.length === 0}>
            <div className="table-wrap">
              <table>
                <thead><tr><th>#</th><th>Customer</th><th>Type</th><th>Revenue</th><th>Gross profit</th><th>Orders</th><th>Last order</th></tr></thead>
                <tbody>
                  {(top.data ?? []).map((c, i) => (
                    <tr key={c.customer + i}>
                      <td>{i + 1}</td><td>{c.customer}</td><td>{c.segment ?? "–"}</td><td>{money(c.revenue, me.currency)}</td>
                      <td>{num(c.profit)}</td><td>{num(c.orders)}</td><td>{c.last_order}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </State>
        </Card>
      </div>
    </div>
  );
}
