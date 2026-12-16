import { formatScore } from "../../lib/format";
import { THRESHOLD } from "../../lib/gestures";

export function ScoreMeter({ score }: { score: number | null }) {
  return (
    <div>
      <p className="text-lg tabular-nums">{score === null ? "—" : `${Math.round(score * 100)}%`}</p>
      <div role="meter" aria-label="Model score" aria-valuemin={0} aria-valuemax={1} aria-valuenow={score ?? 0}
        aria-valuetext={score === null ? "no score" : `${formatScore(score)}, accepted from ${THRESHOLD.toFixed(2)}`}
        className="relative mt-1 h-2 rounded-full border border-edge bg-sunken">
        <span className="absolute inset-y-0 left-0 rounded-full bg-primary" style={{ width: `${(score ?? 0) * 100}%` }} />
        <span className="absolute -inset-y-1.5 w-0.5 bg-text" style={{ left: `${THRESHOLD * 100}%` }} />
      </div>
    </div>
  );
}
