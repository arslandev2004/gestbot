import type { ReactNode } from "react";

/* Label and value pairs. A missing measurement is said in words, never as 0. */
export function Facts({ items }: { items: readonly (readonly [string, ReactNode])[] }) {
  return (
    <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
      {items.map(([term, value]) => (
        <div key={term} className="min-w-0 border-b border-line pb-2">
          <dt className="text-sm text-muted">{term}</dt>
          <dd className="font-medium break-words tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
