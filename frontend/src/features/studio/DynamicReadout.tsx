import { Button } from "../../components/ui/Button";
import { backend } from "../../lib/backend/client";
import { DynamicRecord } from "./DynamicRecord";
import { gestureName, useCatalogue } from "../../lib/catalogue";
import { useStore } from "../../lib/stores/createStore";
import { dynamicStore, isLive, linkStore, systemStore } from "../../lib/stores/stores";
import type { DynamicState } from "../../types/api";

const STATE: Record<DynamicState, string> = {
  unavailable: "Dynamic model not available",
  loading: "Dynamic model loading…",
  idle: "Listening: perform a gesture",
  collecting: "Hand is moving: collecting",
  accepted: "Recognised (shadow)",
  low_confidence: "Not confident enough: no result",
  no_gesture: "No gesture",
  insufficient_data: "Hand missing too often: not classified",
  error: "Could not classify",
};

const ROUTE: Record<string, string> = {
  static: "Static gesture (E8)", dynamic: "Dynamic gesture", stop: "Stop gesture (instant)", none: "Nothing to act on",
};

/* Dynamic gestures in SHADOW MODE: shown for evaluation only. Classes are dataset numbers
   (no verified names) and nothing here can move the robot. */
export function DynamicReadout() {
  const live = useStore(linkStore, isLive);
  const running = useStore(systemStore, (s) => s?.session.state === "running");
  const dynamic = useStore(dynamicStore);
  const { catalogue } = useCatalogue(live && running);
  if (!live || !running) return null;
  const shown = dynamic?.label ? gestureName(catalogue, dynamic.label) : "—";
  const classNumber = dynamic?.label ? dynamic.label.replace("class_", "Class ") : null;
  const confidence = dynamic?.confidence;
  const listening = dynamic?.live_listening ?? true;
  return (
    <section aria-label="Dynamic gesture (shadow mode)" className="grid gap-3 border-b border-line py-4">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold">Dynamic gesture</h3>
        <span className="rounded border border-info px-2 py-0.5 text-xs" data-testid="dynamic-shadow-badge">
          Shadow mode: never moves the robot
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Button aria-pressed={listening} onClick={() => { backend.setDynamicLive(!listening).catch(() => undefined); }}>
          Live listening: {listening ? "on" : "off"}
        </Button>
        <span className="text-xs text-muted" data-testid="live-note">
          {listening ? "Just perform a gesture; a result appears about a second after you finish it. Experimental: it can also report a gesture you did not mean."
            : "Off: only the movement detector and the recording button find dynamic gestures."}
        </span>
      </div>
      <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <dt className="text-xs text-muted">Recognition type now</dt>
          <dd className="font-semibold" data-testid="dynamic-route">{dynamic ? ROUTE[dynamic.route] ?? dynamic.route : "—"}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Dynamic gesture (provisional name)</dt>
          <dd className="text-xl font-semibold" data-testid="dynamic-class">{shown}{classNumber && shown !== classNumber ? <span className="block text-xs font-normal text-muted">{classNumber}</span> : null}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Confidence (probability, accepted from {dynamic?.threshold?.toFixed(2) ?? "—"})</dt>
          <dd className="tabular-nums" data-testid="dynamic-confidence">
            {typeof confidence === "number" ? `${Math.round(confidence * 100)}%` : "—"}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Dynamic state</dt>
          <dd className="font-semibold break-words" data-testid="dynamic-state">{dynamic ? STATE[dynamic.state] : "Waiting"}</dd>
        </div>
      </dl>
      <DynamicRecord catalogue={catalogue} />
      <p className="text-xs text-muted">
        Names are provisional project labels; no dynamic gesture is linked to a robot command here.
        {dynamic?.would_mask_static ? " The hand is moving, so static results are not trusted right now (shown only; the robot is unaffected)." : ""}
      </p>
    </section>
  );
}
