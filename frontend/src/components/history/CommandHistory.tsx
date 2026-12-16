import { History } from "lucide-react";
import type { ReactNode } from "react";
import { formatTime } from "../../lib/format";
import { useStore } from "../../lib/stores/createStore";
import { commandStore } from "../../lib/stores/stores";
import { EmptyState } from "../ui/EmptyState";

export function CommandHistory({ limit = 8, action }: { limit?: number; action?: ReactNode }) {
  const entries = useStore(commandStore);
  if (entries.length === 0) {
    return (
      <EmptyState icon={History} title="No commands yet" action={action}>
        Commands to the robot appear here.
      </EmptyState>
    );
  }
  return (
    <ol className="text-sm">
      {entries.slice(0, limit).map((entry) => (
        <li key={entry.id} className="flex flex-wrap gap-x-3 border-b border-line py-2">
          <time dateTime={entry.time} className="text-muted tabular-nums">{formatTime(entry.time)}</time>
          <strong>{entry.title}</strong>
          <span className="text-muted">{entry.detail}</span>
        </li>
      ))}
    </ol>
  );
}
