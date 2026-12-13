import { ScanLine } from "lucide-react";
import { formatScore, formatTime } from "../../lib/format";
import { gestureName } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { predictionHistoryStore } from "../../lib/stores/stores";
import { EmptyState } from "../ui/EmptyState";

export function PredictionHistory({ limit = 8 }: { limit?: number }) {
  const history = useStore(predictionHistoryStore);
  if (history.length === 0) {
    return <EmptyState icon={ScanLine} title="No predictions yet">Predictions appear here.</EmptyState>;
  }
  return (
    <ol className="text-sm">
      {history.slice(0, limit).map((p) => (
        <li key={p.prediction_id} className="flex flex-wrap gap-x-3 border-b border-line py-2">
          <time dateTime={p.timestamp} className="text-muted tabular-nums">{formatTime(p.timestamp)}</time>
          <strong>{gestureName(p.label)}</strong>
          <span className="tabular-nums">{formatScore(p.score)}</span>
          <span className="text-muted">{p.accepted ? "accepted" : "rejected"}, {p.handedness ?? "unknown"} hand</span>
        </li>
      ))}
    </ol>
  );
}
