import { useMemo, useState } from "react";
import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis, Cell, ReferenceLine } from "recharts";
import type { ProductRow } from "../api";
import { Badge, Card, State, STATUS_TONE } from "../components/ui";
import { COLORS, money, num, pct } from "../format";
import { useApi, useApp } from "../state";

const STATUS_COLOR: Record<string, string> = { Star: COLORS.green, "Loss-making": COLORS.red, Declining: COLORS.orange, "Low margin": COLORS.purple, Steady: COLORS.slate };
type SortKey = "revenue" | "profit" | "margin" | "units" | "growth";

export default function Products() {
  const { query, me } = useApp();
  const p = useApi<ProductRow[]>(`/api/analytics/products?${query}`);
  const [sort, setSort] = useState<SortKey>("revenue");
  const [status, setStatus] = useState<string>("");
  const rows = useMemo(() => [...(p.data ?? [])]
    .filter((r) => !status || r.status === status)
    .sort((a, b) => (b[sort] ?? -Infinity) - (a[sort] ?? -Infinity)), [p.data, sort, status]);
  const counts = (p.data ?? []).reduce<Record<string, number>>((a, r) => ({ ...a, [r.status]: (a[r.status] ?? 0) + 1 }), {});

  return (
    <div className="page">
      <h1>Products</h1>
      <div className="row wrap">
        <button className={`chip ${status === "" ? "active" : ""}`} onClick={() => setStatus("")}>All ({p.data?.length ?? 0})</button>
        {Object.entries(counts).map(([s, n]) => (
          <button key={s} className={`chip ${status === s ? "active" : ""}`} onClick={() => setStatus(s)}>{s} ({n})</button>
        ))}
      </div>
      <div className="grid two">
        <Card title="Revenue vs margin" subtitle="Bubble size = units sold. Below the red line, the product loses money." className="span2">
          <State loading={p.loading && !p.data} error={p.error} empty={rows.length === 0}>
            <ResponsiveContainer width="100%" height={320}>
              <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" dataKey="revenue" name="Revenue" tickFormatter={(v) => money(v, "", true)} />
                <YAxis type="number" dataKey="margin" name="Margin" tickFormatter={(v) => pct(v, 0)} />
                <ZAxis type="number" dataKey="units" range={[60, 600]} />
                <ReferenceLine y={0} stroke={COLORS.red} strokeDasharray="4 4" />
                <Tooltip cursor={{ strokeDasharray: "3 3" }} content={({ payload }) => {
                  const r = payload?.[0]?.payload as ProductRow | undefined;
                  return r ? <div className="tip"><strong>{r.product}</strong><br />{money(r.revenue, me.currency)} · margin {pct(r.margin)}<br />{r.status}</div> : null;
                }} />
                <Scatter data={rows}>
                  {rows.map((r) => <Cell key={r.product} fill={STATUS_COLOR[r.status] ?? COLORS.slate} />)}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </State>
        </Card>
        <Card title="Product performance" subtitle="Growth = last 90 days of the period vs the 90 days before" className="span2"
          actions={<select value={sort} onChange={(e) => setSort(e.target.value as SortKey)} aria-label="Sort by">
            {["revenue", "profit", "margin", "units", "growth"].map((k) => <option key={k} value={k}>Sort by {k}</option>)}
          </select>}>
          <State loading={p.loading && !p.data} error={p.error} empty={rows.length === 0}>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Product</th><th>Category</th><th>Revenue</th><th>Gross profit</th><th>Margin</th><th>Units</th><th>Avg discount</th><th>Growth</th><th>Status</th></tr></thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.product}>
                      <td>{r.product}</td><td>{r.category}</td><td>{num(r.revenue)}</td>
                      <td className={r.profit < 0 ? "neg" : ""}>{num(r.profit)}</td><td>{pct(r.margin)}</td><td>{num(r.units)}</td>
                      <td>{pct(r.avg_discount, 0)}</td>
                      <td className={r.growth != null && r.growth < 0 ? "neg" : "pos"}>{r.growth == null ? "–" : `${r.growth >= 0 ? "+" : ""}${pct(r.growth, 0)}`}</td>
                      <td><Badge tone={STATUS_TONE[r.status]}>{r.status}</Badge></td>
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
