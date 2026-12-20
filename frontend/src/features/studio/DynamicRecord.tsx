/* Record one dynamic gesture from the Live Studio: a countdown, then a timed recording that the backend classifies once.
   Needed because the live movement gate cannot see finger-only gestures. Shadow mode: the result never moves the robot. */
import { Circle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "../../components/ui/Button";
import { backend } from "../../lib/backend/client";
import { recordUiStore } from "../../lib/liveView";
import { gestureName, type GestureCatalogue } from "../../lib/catalogue";
import { useStore } from "../../lib/stores/createStore";
import { dynamicStore } from "../../lib/stores/stores";
import type { DynamicCapture } from "../../types/api";

const SECONDS = 2.5;
const COUNTDOWN = 3;

export function describeCapture(c: DynamicCapture, catalogue: GestureCatalogue | null, threshold: number | null | undefined): string {
  const limit = threshold ? ` (needs ${Math.round(threshold * 100)}%)` : "";
  if (c.state === "accepted" && c.label) return `Recognised: ${gestureName(catalogue, c.label)} at ${Math.round((c.confidence ?? 0) * 100)}%.`;
  if (c.state === "low_confidence") return `Confidence too low${limit}: no gesture given. Perform it more slowly and clearly.${c.closest_label ? ` Closest: ${gestureName(catalogue, c.closest_label)} at ${Math.round((c.closest_confidence ?? 0) * 100)}%, not accepted.` : ""}`;
  if (c.state === "insufficient_data") return "No hand detected for most of the recording. Keep your whole hand in view.";
  if (c.state === "unavailable") return "The dynamic model is not available.";
  return "No result this time. Try again.";
}

export function DynamicRecord({ catalogue }: { catalogue: GestureCatalogue | null }) {
  const capture = useStore(dynamicStore, (d) => d?.capture ?? null);
  const threshold = useStore(dynamicStore, (d) => d?.threshold);
  const ready = useStore(dynamicStore, (d) => d?.model === "loaded");
  const [count, setCount] = useState<number | null>(null);
  const [id, setId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => { clearTimeout(timer.current); recordUiStore.set({ count: null }); }, []);

  function start() {
    setError(null); setId(null);
    let left = COUNTDOWN;
    setCount(left); recordUiStore.set({ count: left });
    const tick = () => {
      left -= 1;
      if (left > 0) { setCount(left); recordUiStore.set({ count: left }); timer.current = setTimeout(tick, 1000); return; }
      setCount(null); recordUiStore.set({ count: null });
      backend.startDynamicCapture(SECONDS).then((r) => setId(r.id), (e: Error) => setError(e.message));
    };
    timer.current = setTimeout(tick, 1000);
  }

  const mine = capture && id !== null && capture.id === id ? capture : null; // only the recording this press asked for
  const busy = count !== null || (id !== null && (!mine || mine.phase !== "done"));
  const message = count !== null ? `Get ready: ${count}` : mine?.phase === "recording" ? "Recording: perform the gesture now"
    : mine?.phase === "classifying" ? "Working out the result…" : id !== null && !mine ? "Starting the recording…" : "";
  return (
    <div className="grid gap-2 rounded-sm border border-line p-3" data-testid="dynamic-record">
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="primary" disabled={busy || !ready} onClick={start}><Circle aria-hidden /> Precise test: record a gesture</Button>
        <span role="status" aria-live="polite" className="font-semibold" data-testid="record-phase">{message}</span>
      </div>
      {!ready && <p className="text-sm text-warning">The dynamic model is not ready yet.</p>}
      <p className="text-xs text-muted">Live listening needs no button. Use this for a controlled test: press it, wait for the countdown, and perform the gesture for {SECONDS} s.</p>
      {error && <p role="alert" className="text-sm text-error">{error}</p>}
      {mine?.phase === "done" && <p className="font-medium" data-testid="record-result">{describeCapture(mine, catalogue, threshold)}</p>}
    </div>
  );
}
