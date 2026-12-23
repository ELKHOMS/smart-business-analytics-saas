import type { Recommendation } from "../api";
import { Badge, Card, State, STATUS_TONE } from "../components/ui";
import { useApi, useApp } from "../state";

const ORDER = { high: 0, medium: 1, info: 2 };

export default function Insights() {
  const { query } = useApp();
  const r = useApi<Recommendation[]>(`/api/analytics/recommendations?${query}`);
  const recs = [...(r.data ?? [])].sort((a, b) => ORDER[a.severity] - ORDER[b.severity]);
  return (
    <div className="page">
      <h1>Insights and recommendations</h1>
      <p className="muted">Each item comes from a rule checked against your numbers for the selected period, with the figures that triggered it. Nothing is shown without data behind it.</p>
      <State loading={r.loading && !r.data} error={r.error} empty={recs.length === 0}>
        <div className="insights">
          {recs.map((x, i) => (
            <Card key={i}>
              <div className="row"><Badge tone={STATUS_TONE[x.severity]}>{x.severity === "info" ? "Good to know" : `${x.severity} priority`}</Badge><strong>{x.area}</strong></div>
              <p>{x.finding}</p>
              <p className="action">→ {x.action}</p>
            </Card>
          ))}
        </div>
      </State>
    </div>
  );
}
