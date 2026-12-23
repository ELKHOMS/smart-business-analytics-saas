import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Forecast as F } from "../api";
import { Card, Kpi, State } from "../components/ui";
import { COLORS, money, monthLabel, pct } from "../format";
import { useApi, useApp } from "../state";

export default function Forecast() {
  const { selection, me } = useApp();
  const p = new URLSearchParams();
  selection.region.forEach((r) => p.append("region", r));
  selection.category.forEach((c) => p.append("category", c));
  selection.channel.forEach((c) => p.append("channel", c));
  const f = useApi<F>(`/api/analytics/forecast?horizon=6&${p}`);
  const cur = me.currency;
  const d = f.data;
  const chart = d?.ok
    ? [
        ...d.history!.slice(-24).map((h) => ({ month: h.month, actual: h.revenue })),
        ...d.forecast!.map((x) => ({ month: x.month, forecast: x.revenue, band: [x.low, x.high] as [number, number] })),
      ]
    : [];
  return (
    <div className="page">
      <h1>Revenue forecast</h1>
      <p className="muted">Uses all the sales history (date filter ignored); region, category and channel filters apply.</p>
      <State loading={f.loading && !d} error={f.error}>
        {d && !d.ok && <div className="alert">{d.reason}</div>}
        {d?.ok && (
          <>
            <div className="kpis">
              <Kpi label="Next 3 months (forecast)" value={money(d.next_quarter_total, cur, true)} />
              {d.backtest && <Kpi label="Back-test error (MAPE)" value={pct(d.backtest.mape)}
                hint={`Model trained without the last ${d.backtest.months} months, then scored on them`} />}
              <Kpi label="Method" value={d.method!.split(" (")[0]} hint={d.method} />
            </div>
            <Card title="Monthly revenue: last 24 months and the next 6" subtitle="Shaded area = 95% prediction interval">
              <ResponsiveContainer width="100%" height={340}>
                <ComposedChart data={chart}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="month" tickFormatter={monthLabel} />
                  <YAxis tickFormatter={(v) => money(v, "", true)} width={60} />
                  <Tooltip formatter={(v) => (Array.isArray(v) ? `${money(v[0], cur)} – ${money(v[1], cur)}` : money(Number(v), cur))}
                    labelFormatter={(l) => monthLabel(String(l))} />
                  <Legend />
                  <Area dataKey="band" name="Interval" fill={COLORS.orange} fillOpacity={0.15} stroke="none" />
                  <Line dataKey="actual" name="Actual" stroke={COLORS.blue} strokeWidth={2.5} dot={false} />
                  <Line dataKey="forecast" name="Forecast" stroke={COLORS.orange} strokeWidth={2.5} strokeDasharray="6 4" />
                </ComposedChart>
              </ResponsiveContainer>
            </Card>
            {d.backtest && (
              <Card title="How accurate was it?" subtitle="Hold-out back-test: forecast for months the model did not see">
                <table>
                  <thead><tr><th>Month</th><th>Actual</th><th>Predicted</th><th>Error</th></tr></thead>
                  <tbody>
                    {d.backtest.points.map((x) => (
                      <tr key={x.month}><td>{monthLabel(x.month)}</td><td>{money(x.actual, cur)}</td><td>{money(x.predicted, cur)}</td>
                        <td>{pct((x.predicted - x.actual) / x.actual)}</td></tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            )}
          </>
        )}
      </State>
    </div>
  );
}
