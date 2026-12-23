import { useState } from "react";
import { useApp } from "../state";

function MultiSelect({ label, options, value, onChange }: { label: string; options: string[]; value: string[]; onChange: (v: string[]) => void }) {
  const [open, setOpen] = useState(false);
  const text = value.length === 0 ? `All ${label.toLowerCase()}` : value.length === 1 ? value[0] : `${value.length} ${label.toLowerCase()}`;
  return (
    <div className="multi" onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setOpen(false)}>
      <button type="button" className="select" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="muted small">{label}</span> {text} ▾
      </button>
      {open && (
        <div className="menu" tabIndex={-1}>
          {options.map((o) => (
            <label key={o} className="check">
              <input type="checkbox" checked={value.includes(o)}
                onChange={(e) => onChange(e.target.checked ? [...value, o] : value.filter((x) => x !== o))} />
              {o}
            </label>
          ))}
          {value.length > 0 && <button type="button" className="link" onClick={() => onChange([])}>Clear</button>}
        </div>
      )}
    </div>
  );
}

export default function FilterBar() {
  const { options, selection, setSelection } = useApp();
  const max = options.date_max ?? "";
  const presets: [string, () => { from: string; to: string }][] = [
    ["Last 12 months", () => {
      const e = new Date(max + "T00:00:00");
      const s = new Date(e.getFullYear() - 1, e.getMonth(), e.getDate() + 1);
      return { from: s.toLocaleDateString("en-CA"), to: max };
    }],
    ...[0, 1, 2].map((back): [string, () => { from: string; to: string }] => {
      const y = Number(max.slice(0, 4)) - back;
      return [String(y), () => ({ from: `${y}-01-01`, to: `${y}-12-31` })];
    }),
    ["All time", () => ({ from: options.date_min ?? "", to: max })],
  ];
  return (
    <div className="filterbar">
      <div className="presets">
        {presets.map(([label, f]) => {
          const r = f();
          const active = r.from === selection.from && r.to === selection.to;
          return (
            <button key={label} type="button" className={`chip ${active ? "active" : ""}`}
              onClick={() => setSelection({ ...selection, ...r })}>{label}</button>
          );
        })}
      </div>
      <input type="date" value={selection.from} min={options.date_min ?? undefined} max={selection.to}
        onChange={(e) => setSelection({ ...selection, from: e.target.value })} aria-label="From date" />
      <span className="muted">to</span>
      <input type="date" value={selection.to} min={selection.from} max={max}
        onChange={(e) => setSelection({ ...selection, to: e.target.value })} aria-label="To date" />
      <MultiSelect label="Regions" options={options.regions} value={selection.region} onChange={(v) => setSelection({ ...selection, region: v })} />
      <MultiSelect label="Categories" options={options.categories} value={selection.category} onChange={(v) => setSelection({ ...selection, category: v })} />
      <MultiSelect label="Channels" options={options.channels} value={selection.channel} onChange={(v) => setSelection({ ...selection, channel: v })} />
    </div>
  );
}
