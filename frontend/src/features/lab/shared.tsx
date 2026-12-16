/* Pieces used by several testing modes. */
import { Download, PlugZap } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { StatusBadge, type Tone } from "../../components/ui/StatusBadge";
import { backend } from "../../lib/backend/client";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore } from "../../lib/stores/stores";
import { notify } from "../../lib/stores/ui";
import { ConnectPanel } from "../studio/Live";

export const percent = (value: number | null | undefined) =>
  value === null || value === undefined ? "Not measured" : `${(value * 100).toFixed(1)}%`;
export const ms = (value: number | null | undefined) =>
  value === null || value === undefined ? "Not measured" : `${value} ms`;

export const VERDICTS: Record<string, [Tone, string]> = {
  correct: ["ok", "Correct"], passed: ["ok", "Passed"], incorrect: ["error", "Incorrect"],
  failed: ["error", "Failed"], false_command: ["error", "False command"], rejected: ["warning", "Rejected"],
  missed: ["off", "Missed"], invalid: ["error", "Invalid"], error: ["error", "Error"],
};

export function Verdict({ value }: { value: string }) {
  const [tone, words] = VERDICTS[value] ?? ["off", value];
  return <StatusBadge tone={tone}>{words}</StatusBadge>;
}

/* What kind of data is on screen; every mode starts with one of these. */
export const Source = ({ title, children }: { title: string; children: ReactNode }) => (
  <p className="border-l-3 border-info py-1 pl-3 text-sm"><strong>{title}.</strong> {children}</p>
);

export function NeedsBackend({ children }: { children: ReactNode }) {
  const live = useStore(linkStore, isLive);
  if (live) return children;
  return (
    <div className="grid gap-4">
      <EmptyState icon={PlugZap} title="Connect to the backend first">
        This mode uses the camera, the model or stored results, which only the local backend has.
      </EmptyState>
      <ConnectPanel />
    </div>
  );
}

/* Asks the backend again every `every` milliseconds while the screen is open. */
export function usePolled<Result>(path: string, every: number) {
  const [data, setData] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const alive = useRef(true);
  const load = useCallback(() => backend.lab<Result>(path).then(
    (value) => { if (alive.current) { setData(value); setError(null); } },
    (failure: Error) => { if (alive.current) setError(failure.message); },
  ), [path]);
  useEffect(() => {
    alive.current = true;
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    const loop = () => void load().finally(() => {
      if (!stopped && every) timer = setTimeout(loop, every);
    });
    loop();
    return () => {
      stopped = true;
      alive.current = false;
      clearTimeout(timer);
    };
  }, [load, every]);
  return { data, error, reload: load, set: setData };
}

export function ExportButtons({ query, name, disabled }:
  { query: string; name: string; disabled?: boolean }) {
  function save(format: "csv" | "json") {
    backend.labFile(`/export?${query}&format=${format}`).then((blob) => {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `${name}.${format}`;
      link.click();
      URL.revokeObjectURL(link.href);
    }, (error: Error) => notify(error.message, "error"));
  }
  return (
    <div className="flex flex-wrap gap-2">
      <Button disabled={disabled} onClick={() => save("csv")}><Download aria-hidden /> Export CSV</Button>
      <Button disabled={disabled} onClick={() => save("json")}><Download aria-hidden /> Export JSON</Button>
    </div>
  );
}

export interface Column<Row> {
  title: string;
  cell: (row: Row) => ReactNode;
  sort?: (row: Row) => string | number;
}

/* A table with sortable columns and one filter. Scrolls inside its own region. */
export function ResultsTable<Row>({ caption, columns, rows, rowKey, group, empty }:
  { caption: string; columns: Column<Row>[]; rows: Row[]; rowKey: (row: Row) => string | number;
    group?: (row: Row) => string; empty: string }) {
  const [order, setOrder] = useState<{ column: number; down: boolean } | null>(null);
  const [only, setOnly] = useState("");
  const groups = group ? [...new Set(rows.map(group))].sort() : [];
  const shown = rows.filter((row) => !only || group?.(row) === only);
  const key = order ? columns[order.column]?.sort : undefined;
  if (key) {
    shown.sort((a, b) => {
      const x = key(a), y = key(b);
      return (x < y ? -1 : x > y ? 1 : 0) * (order?.down ? -1 : 1);
    });
  }
  return (
    <div className="grid min-w-0 gap-2">
      {groups.length > 1 && (
        <label className="flex flex-wrap items-center gap-2 text-sm font-medium">
          Show
          <select value={only} onChange={(e) => setOnly(e.target.value)}
            className="min-h-11 rounded-sm border border-edge bg-surface px-3">
            <option value="">All results</option>
            {groups.map((value) => <option key={value} value={value}>{VERDICTS[value]?.[1] ?? value}</option>)}
          </select>
        </label>
      )}
      <div className="max-h-96 overflow-auto" tabIndex={0} role="region" aria-label={caption}>
        <table className="w-full text-left text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="border-b border-line">
              {columns.map((column, index) => (
                <th key={column.title} scope="col" className="sticky top-0 bg-surface p-2 whitespace-nowrap"
                  aria-sort={order?.column === index ? (order.down ? "descending" : "ascending") : undefined}>
                  {column.sort ? (
                    <button type="button" className="min-h-6 font-semibold underline decoration-dotted"
                      onClick={() => setOrder({ column: index, down: order?.column === index && !order.down })}>
                      {column.title}
                    </button>
                  ) : column.title}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((row) => (
              <tr key={rowKey(row)} className="border-b border-line">
                {columns.map((column) => <td key={column.title} className="p-2 tabular-nums">{column.cell(row)}</td>)}
              </tr>
            ))}
            {shown.length === 0 && <tr><td colSpan={columns.length} className="p-2 text-muted">{empty}</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/* One series, one hue: a bar per row with its value in text beside it. */
export function Bars({ caption, rows }:
  { caption: string; rows: { name: string; share: number | null; detail: string }[] }) {
  return (
    <table className="w-full text-left text-sm">
      <caption className="pb-2 text-left text-muted">{caption}</caption>
      <thead className="sr-only"><tr><th scope="col">Item</th><th scope="col">Share correct</th><th scope="col">Trials</th></tr></thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.name} title={`${row.name}: ${percent(row.share)}, ${row.detail}`}>
            <th scope="row" className="w-2/5 py-1 pr-3 font-medium sm:w-1/4">{row.name}</th>
            <td className="py-1">
              <div className="flex items-center gap-2">
                <div className="h-3 min-w-0 flex-1 border-l border-edge" aria-hidden>
                  <div className="h-full rounded-r-sm bg-primary" style={{ width: `${(row.share ?? 0) * 100}%` }} />
                </div>
                <span className="w-24 shrink-0 tabular-nums">{percent(row.share)}</span>
              </div>
            </td>
            <td className="py-1 pl-3 whitespace-nowrap text-muted tabular-nums">{row.detail}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
