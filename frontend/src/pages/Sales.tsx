import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Breakdown, Month } from "../api";
import { Card, State } from "../components/ui";
import { COLORS, money, MONTHS, monthLabel, num, pct, SERIES } from "../format";
import { useApi, useApp } from "../state";

interface Yoy { years: number[]; rows: ({ month: number } & Record<string, number | null>)[] }

export default function Sales() {
  const { query, me } = useApp();
  const cur = me.currency;
  const m = useApi<Month[]>(`/api/analytics/monthly?${query}`);
  const yoy = useApi<Yoy>(`/api/analytics/yoy?${query}`);
  const cat = useApi<Breakdown[]>(`/api/analytics/breakdown?dim=category&${query}`);
  const chn = useApi<Breakdown[]>(`/api/analytics/breakdown?dim=channel&${query}`);
  const months = m.data ?? [];
  const total = months.reduce(
    (a, x) => ({ gross_sales: a.gross_sales + x.gross_sales, discounts: a.discounts + x.discounts, revenue: a.revenue + x.revenue, cogs: a.cogs + x.cogs, profit: a.profit + x.profit, orders: a.orders + x.orders }),
    { gross_sales: 0, discounts: 0, revenue: 0, cogs: 0, profit: 0, orders: 0 });

  return (
    <div className="page">
      <h1>Sales & profit and loss</h1>
      <div className="grid two">
        <Card title="Revenue by month, year over year" subtitle="All years in the data; region, category and channel filters apply" className="span2">
          <State loading={yoy.loading && !yoy.data} error={yoy.error} empty={yoy.data?.years.length === 0}>
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={yoy.data?.rows ?? []}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="month" tickFormatter={(v) => MONTHS[v - 1]} />
                <YAxis tickFormatter={(v) => money(v, "", true)} width={60} />
                <Tooltip formatter={(v) => money(Number(v), cur)} labelFormatter={(l) => MONTHS[Number(l) - 1]} />
                <Legend />
                {(yoy.data?.years ?? []).map((y, i) => (
                  <Line key={y} dataKey={String(y)} name={String(y)} stroke={SERIES[i % SERIES.length]} strokeWidth={2} dot={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </State>
        </Card>
        {[["Category", cat] as const, ["Channel", chn] as const].map(([label, q]) => (
          <Card key={label} title={`Revenue and margin by ${label.toLowerCase()}`}>
            <State loading={q.loading && !q.data} error={q.error} empty={q.data?.length === 0}>
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={q.data ?? []}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey={label.toLowerCase()} />
                  <YAxis tickFormatter={(v) => money(v, "", true)} width={60} />
                  <Tooltip formatter={(v, n, p) => (n === "Revenue" ? [`${money(Number(v), cur)} · margin ${pct((p.payload as Breakdown).margin)}`, n] : [money(Number(v), cur), n])} />
                  <Legend />
                  <Bar dataKey="revenue" name="Revenue" fill={COLORS.blue} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="profit" name="Gross profit" fill={COLORS.green} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </State>
          </Card>
        ))}
        <Card title="Monthly profit and loss" subtitle="Revenue = gross sales − discounts; gross profit = revenue − cost of goods" className="span2">
          <State loading={m.loading && !m.data} error={m.error} empty={months.length === 0}>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Month</th><th>Gross sales</th><th>Discounts</th><th>Revenue</th><th>Cost of goods</th><th>Gross profit</th><th>Margin</th><th>Orders</th></tr>
                </thead>
                <tbody>
                  {months.map((x) => (
                    <tr key={x.month}>
                      <td>{monthLabel(x.month)}</td><td>{num(x.gross_sales)}</td><td className="neg">−{num(x.discounts)}</td>
                      <td>{num(x.revenue)}</td><td className="neg">−{num(x.cogs)}</td>
                      <td className={x.profit < 0 ? "neg" : ""}>{num(x.profit)}</td><td>{pct(x.margin)}</td><td>{num(x.orders)}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <td>Total ({cur})</td><td>{num(total.gross_sales)}</td><td className="neg">−{num(total.discounts)}</td><td>{num(total.revenue)}</td>
                    <td className="neg">−{num(total.cogs)}</td><td>{num(total.profit)}</td><td>{pct(total.revenue ? total.profit / total.revenue : null)}</td><td>{num(total.orders)}</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </State>
        </Card>
      </div>
    </div>
  );
}
