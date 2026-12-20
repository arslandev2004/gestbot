/* Controlling the delivery mission with gestures: the mode switches, the live status (waiting, recognising,
   accepted, rejected, executing) and a guide that shows only the gestures that matter at this mission stage.
   The backend decides everything; this only shows and switches. */
import { useEffect, useState } from "react";
import { HandDrawing } from "../../components/hand/HandDrawing";
import { Button } from "../../components/ui/Button";
import { backend } from "../../lib/backend/client";
import { COMMAND_NAMES, type RobotCommand } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { createStore } from "../../lib/stores/createStore";
import { decisionStore, dynamicStore, robotStore } from "../../lib/stores/stores";
import { notify } from "../../lib/stores/ui";
import type { Decision, Interaction, LastAction, MissionStatus } from "../../types/api";

/* The latest known interaction settings: from a request's answer, or from the live recognition events. */
export const interactionStore = createStore<Interaction | null>(null);
dynamicStore.subscribe(() => { const i = dynamicStore.get()?.interaction; if (i) interactionStore.set(i); });

/* ---------- what the person should do now ---------- */
export interface GuideItem { key: string; label: string; action: string; hand?: string; motion?: string; highlight?: boolean; experimental?: boolean }

const MOVE: GuideItem[] = [
  { key: "forward", label: "Thumbs up", action: "Go forward", hand: "like" },
  { key: "backward", label: "Thumbs down", action: "Go backward", hand: "dislike" },
  { key: "left", label: "Point to your left", action: "Turn left", hand: "point_left" },
  { key: "right", label: "Point to your right", action: "Turn right", hand: "point_right" },
];
const SWIPES: GuideItem[] = [
  { key: "d-fwd", label: "Lift your open palm", action: "Go forward (class 03)", motion: "up", experimental: true },
  { key: "d-back", label: "Fold your palm down", action: "Go backward (class 04)", motion: "down", experimental: true },
  { key: "d-right", label: "Sweep your hand to YOUR right", action: "Turn right (class 02)", motion: "right", experimental: true },
  { key: "d-left", label: "Sweep your hand to YOUR left", action: "Turn left (class 01)", motion: "left", experimental: true },
];
export const STOP_ITEM: GuideItem = { key: "stop", label: "Open hand", action: "STOP", hand: "stop" };

/* Pure: the gestures relevant to the current mission stage. */
export function guideFor(mission: MissionStatus | null | undefined, interaction: Interaction | null): { title: string; items: GuideItem[]; note?: string } {
  const dynamic = !!interaction?.dynamic;
  const moves = [...MOVE, ...(dynamic ? SWIPES : [])];
  if (!interaction || interaction.mode !== "mission") {
    return { title: "Standard gestures", items: MOVE, note: "Turn on “Delivery mission gestures” to pick up and deliver with a Fist and an OK sign." };
  }
  if (!mission) return { title: "Connect to start the mission", items: moves };
  if (mission.state === "delivery_completed") return { title: "Delivery completed", items: [], note: "Press Reset mission to play again." };
  if (mission.can_pickup) return { title: "Ready to collect", items: [{ key: "pickup", label: "Closed fist", action: "Pick up", hand: "fist", highlight: true }, ...moves] };
  if (mission.can_deliver) return { title: "At the destination", items: [{ key: "deliver", label: "OK sign", action: "Deliver", hand: "ok", highlight: true }, ...moves] };
  if (mission.package === "on_robot") return { title: "Transporting: reach the orange spot", items: moves };
  return { title: "Navigate to the pickup zone", items: moves };
}

/* ---------- what is happening right now ---------- */
export interface Phase { key: "waiting" | "recognizing" | "accepted" | "rejected" | "executing" | "ready" | "stopped"; title: string; detail: string }
export const RESULT_MS = 2600;

export function derivePhase(o: { latched: boolean; action: string | null; last: LastAction | null; decision: Decision | null; now: number }): Phase {
  const name = (c: string) => COMMAND_NAMES[c as RobotCommand] ?? c;
  if (o.latched) return { key: "stopped", title: "Robot stopped", detail: "Press Resume robot to continue" };
  const age = o.last ? o.now - Date.parse(o.last.at) : Infinity;
  if (o.last && age > -2000 && age < RESULT_MS && o.last.source !== "button") {
    if (!o.last.accepted) return { key: "rejected", title: `Command rejected: ${name(o.last.command)}`, detail: o.last.message };
    return o.action ? { key: "executing", title: `Command accepted: ${name(o.last.command)}`, detail: "Robot executing" }
      : { key: "accepted", title: `Command accepted: ${name(o.last.command)}`, detail: o.last.message };
  }
  if (o.action) return { key: "executing", title: `Robot executing: ${name(o.action)}`, detail: "" };
  const k = o.decision?.kind;
  if (k === "holding" || k === "held") return { key: "recognizing", title: "Recognising…", detail: o.decision?.message ?? "" };
  if (k === "neutral" || k === "uncertain" || !k) return { key: "waiting", title: "Waiting for a gesture", detail: o.decision?.message ?? "Show a gesture" };
  return { key: "ready", title: "Ready for the next gesture", detail: "" };
}

const TONE: Record<Phase["key"], string> = {
  waiting: "border-line", ready: "border-line", recognizing: "border-info", accepted: "border-success", executing: "border-success",
  rejected: "border-error", stopped: "border-error",
};

/* The shown phase changes at most every 600 ms, so quick flips do not flicker. */
export function InteractionStatus() {
  const [shown, setShown] = useState<{ phase: Phase; at: number }>({ phase: { key: "waiting", title: "Waiting for a gesture", detail: "Show a gesture" }, at: 0 });
  useEffect(() => {
    const refresh = () => {
      const r = robotStore.get(), now = Date.now();
      const next = derivePhase({ latched: r.latched, action: r.action, last: r.last_action, decision: decisionStore.get(), now });
      const urgent = next.key === "stopped" || next.key === "rejected" || next.key === "accepted";
      setShown((cur) => {
        if (next.key === cur.phase.key && next.title === cur.phase.title && next.detail === cur.phase.detail) return cur;
        if (!urgent && now - cur.at < 600) return cur;
        return { phase: next, at: now };
      });
    };
    refresh();
    const id = window.setInterval(refresh, 250);
    const offs = [robotStore.subscribe(refresh), decisionStore.subscribe(refresh)];
    return () => { window.clearInterval(id); offs.forEach((off) => off()); };
  }, []);
  const p = shown.phase;
  return (
    <div role="status" aria-live="polite" data-testid="interaction-status" data-phase={p.key} className={`rounded-md border-l-4 bg-sunken px-3 py-2 ${TONE[p.key]}`}>
      <p className="text-sm font-semibold">{p.title}</p>
      {p.detail && <p className="text-xs text-muted">{p.detail}</p>}
    </div>
  );
}

/* ---------- the guide ---------- */
function Arrow({ dir }: { dir: string }) {
  const rot = { up: -90, down: 90, left: 180, right: 0 }[dir] ?? 0;
  return <svg viewBox="0 0 40 40" className="size-10" aria-hidden><g transform={`rotate(${rot} 20 20)`}><path d="M6 20h24M22 11l9 9-9 9" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" /></g></svg>;
}

export function MissionGuide() {
  const mission = useStore(robotStore, (r) => r.mission ?? null);
  const interaction = useStore(interactionStore);
  const guide = guideFor(mission, interaction);
  const items = [...guide.items, STOP_ITEM];
  return (
    <section aria-label="Gestures for this step" data-testid="mission-guide" className="grid gap-2">
      <h3 className="text-sm font-semibold" data-testid="guide-title">{guide.title}</h3>
      {guide.note && <p className="text-xs text-muted">{guide.note}</p>}
      <ul className="grid grid-cols-2 gap-2">
        {items.map((g) => (
          <li key={g.key} data-testid={`guide-${g.key}`} data-highlight={g.highlight || undefined}
            className={`flex items-center gap-2 rounded-md border px-2 py-1.5 ${g.key === "stop" ? "border-error" : g.highlight ? "border-primary bg-tint" : "border-line"}`}>
            {g.hand ? <HandDrawing label={g.hand} title="" className="h-14 w-12 shrink-0 text-text" /> : <span className="shrink-0 text-text"><Arrow dir={g.motion ?? "right"} /></span>}
            <span className="min-w-0 text-xs leading-tight"><strong className="block text-sm">{g.action}</strong>{g.label}{g.experimental && <em className="block text-warning">experimental</em>}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

/* ---------- the switches ---------- */
export function GestureControlSettings() {
  const current = useStore(interactionStore);
  const [busy, setBusy] = useState(false);
  useEffect(() => { backend.interaction().then((i) => interactionStore.set(i), () => undefined); }, []);
  const apply = (patch: Parameters<typeof backend.interaction>[0]) => {
    setBusy(true);
    backend.interaction(patch).then((i) => interactionStore.set(i), (e: Error) => notify(e.message, "error")).finally(() => setBusy(false));
  };
  if (!current) return null;
  return (
    <div className="grid gap-2 text-sm" data-testid="gesture-settings">
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={current.mode === "mission"} disabled={busy} onChange={(e) => apply({ mode: e.target.checked ? "mission" : "standard" })} />
        <span><strong>Delivery mission gestures</strong> <span className="text-muted">Fist = Pick up, OK = Deliver (a Fist no longer pauses)</span></span>
      </label>
      <label className="flex flex-wrap items-center gap-2">
        <span>Gestures used</span>
        <select className="rounded border border-edge bg-surface px-2 py-1" value={current.sources} disabled={busy} aria-label="Gestures used"
          onChange={(e) => apply({ sources: e.target.value as Interaction["sources"] })}>
          <option value="hybrid">Static + dynamic (arbitrated)</option>
          <option value="static">Static only</option>
          <option value="dynamic">Dynamic only</option>
        </select>
      </label>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={current.dynamic} disabled={busy || current.mode !== "mission"} onChange={(e) => apply({ dynamic: e.target.checked })} />
        <span><strong>Dynamic commands</strong> <span className="rounded border border-warning px-1 text-xs text-warning">EXPERIMENTAL</span> <span className="text-muted">palm lift / fold, sweeps. Off when the camera stops.</span></span>
      </label>
      {current.dynamic && (
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={current.swap_directions} disabled={busy} onChange={(e) => apply({ swap_directions: e.target.checked })} />
          <span>Swap directions <span className="text-muted">(use if a sweep to your right turns the robot left)</span></span>
        </label>
      )}
      {current.last && (
        <p className="text-xs text-muted" data-testid="dynamic-last">
          Last dynamic gesture: class {String(current.last.class_id).padStart(2, "0")} {current.last.accepted ? "→ " : "rejected: "}
          {current.last.accepted ? current.last.name : current.last.reason}
        </p>
      )}
      <Button className="justify-self-start" onClick={() => apply({ mode: "standard", dynamic: false, sources: "hybrid", swap_directions: false })}>Back to standard gestures</Button>
    </div>
  );
}

export function GestureControlPanel() {
  return (
    <div className="grid gap-4 p-4" data-testid="gesture-control">
      <InteractionStatus />
      <MissionGuide />
      <GestureControlSettings />
    </div>
  );
}
