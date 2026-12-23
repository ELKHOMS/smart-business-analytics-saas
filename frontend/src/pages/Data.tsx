import { useState } from "react";
import { download, request } from "../api";
import { Card } from "../components/ui";
import { num } from "../format";
import { useApp } from "../state";

interface Report { rows: number; orders_added: number; lines_added: number; orders_skipped_existing: number; errors: string[]; error_count: number }

export default function Data() {
  const { me, query, refreshData } = useApp();
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  const canImport = me.role !== "viewer";

  async function upload() {
    if (!file) return;
    setBusy(true); setError(null); setReport(null);
    try {
      const body = new FormData();
      body.append("file", file);
      setReport(await request<Report>("/api/data/upload", { method: "POST", body }));
      refreshData();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <h1>Data</h1>
      <div className="grid two">
        <Card title="Import sales" subtitle="CSV or Excel, one row per order line. Orders already imported are skipped, so you can re-upload a file safely.">
          {canImport ? (
            <>
              <ol className="steps">
                <li><button className="link" onClick={() => download("/api/data/template", "sales_template.csv")}>Download the template</button> and fill it with your orders.</li>
                <li>Required columns: order_id, order_date, customer_id, region, sku, product_name, category, quantity, unit_price, unit_cost. Optional: customer_name, customer_segment, city, channel, discount (0.1 or 10 = 10%).</li>
              </ol>
              <div className="row">
                <input type="file" accept=".csv,.xlsx,.xls" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                <button className="primary" disabled={!file || busy} onClick={upload}>{busy ? "Importing…" : "Import"}</button>
              </div>
              {error && <div className="alert error">{error}</div>}
              {report && (
                <div className="alert success">
                  Imported {num(report.orders_added)} orders ({num(report.lines_added)} lines) from {num(report.rows)} rows.
                  {report.orders_skipped_existing > 0 && ` ${num(report.orders_skipped_existing)} orders were already there and were skipped.`}
                  {report.error_count > 0 && (
                    <details><summary>{num(report.error_count)} rows were rejected</summary>
                      <ul className="small">{report.errors.map((e) => <li key={e}>{e}</li>)}</ul>
                    </details>
                  )}
                </div>
              )}
            </>
          ) : (
            <p className="muted">Viewers can read dashboards. Ask an admin or analyst to import data.</p>
          )}
        </Card>
        <Card title="Export report" subtitle="Excel workbook with KPIs, monthly P&L, breakdowns, products, customer segments and the forecast, for the current filters.">
          <button className="primary" onClick={() => download(`/api/data/export?${query}`, "business_report.xlsx").catch((e) => setError(e.message))}>
            Download Excel report
          </button>
        </Card>
      </div>
    </div>
  );
}
