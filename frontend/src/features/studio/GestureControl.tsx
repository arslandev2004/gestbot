/* Controlling the delivery mission with gestures: the mode switches, the live status (waiting, recognising,
   accepted, rejected, executing) and a guide that shows every gesture and when it can work.
   The backend decides everything; this only shows and switches. */
import { ChevronDown, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { HandIllustration } from "../../components/hand/HandIllustration";
import { Button } from "../../components/ui/Button";
import { backend } from "../../lib/backend/client";
import { DELIVERY_ACTIONS, availability, nextAction } from "../../lib/delivery";
import { COMMAND_NAMES, findGesture, type RobotCommand } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { createStore } from "../../lib/stores/createStore";
import { decisionStore, dynamicStore, isLive, linkStore, predictionStore, robotStore } from "../../lib/stores/stores";
import { notify } from "../../lib/stores/ui";
import type { Decision, Interaction, LastAction } from "../../types/api";

/* The latest known interaction settings: from a request's answer, or from the live recognition events. */
export const interactionStore = createStore<Interaction | null>(null);
dynamicStore.subscribe(() => { const i = dynamicStore.get()?.interaction; if (i) interactionStore.set(i); });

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

/* ---------- the Gesture Assistant: every Package Delivery gesture, whether it can work right now, and what to do next ---------- */
const SHORT: Record<string, string> = {
  forward: "Thumbs up. Hold to keep walking.", backward: "Thumbs down. Hold to step back.", left: "One finger up.", right: "Two fingers up.",
  around: "Three fingers up.", pickup: "Make a fist in the teal zone.", deliver: "OK sign on the orange spot.", depot: "Phone sign. Hold a moment.", stop: "Open hand. Works any time.",
};
const ASSISTANT_KEY = "gestro.assistant";
const assistantOpen = () => { try { return localStorage.getItem(ASSISTANT_KEY) !== "closed"; } catch { return true; } };

export function DeliveryGuide() {
  const robot = useStore(robotStore);
  const interaction = useStore(interactionStore);
  const live = useStore(linkStore, isLive);
  const seen = useStore(predictionStore, (list) => list.find((p) => p.status === "recognized")?.label ?? null);
  const [open, setOpen] = useState(assistantOpen);
  const toggle = () => setOpen((o) => { try { localStorage.setItem(ASSISTANT_KEY, o ? "closed" : "open"); } catch { /* storage can be blocked */ } return !o; });
  const next = nextAction(robot);
  const suggestion = DELIVERY_ACTIONS.find((a) => a.id === next);
  const off = live && interaction !== null && interaction.mode !== "mission";
  const now = robot.mission?.objective;
  return (
    <section aria-label="Package Delivery gestures" data-testid="delivery-guide" className="overflow-hidden rounded-xl border border-line bg-surface">
      <button type="button" onClick={toggle} aria-expanded={open} aria-controls="assistant-body"
        className="flex w-full min-w-0 items-center gap-3 px-4 py-2.5 text-left hover:bg-sunken">
        <Sparkles className="size-5 shrink-0 text-primary" aria-hidden />
        <span className="font-semibold">Gesture assistant</span>
        <span className="min-w-0 flex-1 truncate text-sm text-muted" data-testid="guide-suggestion">
          {suggestion ? <>Next: <strong className="text-text">{suggestion.name}</strong></> : now ? <strong className="text-text">{now}</strong> : "Show a gesture to the camera"}
        </span>
        <ChevronDown className={`size-5 shrink-0 text-muted transition-transform duration-200 ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>
      <div id="assistant-body" className={`grid transition-[grid-template-rows] duration-200 motion-reduce:transition-none ${open ? "grid-rows-[1fr]" : "grid-rows-[0fr]"}`}>
        <div className="min-h-0 overflow-hidden" inert={!open}>
          <div className="grid gap-3 border-t border-line p-3">
            {now && <p className="text-sm" data-testid="guide-now"><span className="text-muted">Objective: </span><strong>{now}</strong></p>}
            {off && (
              <p role="status" className="rounded-md border border-warning px-2 py-1.5 text-xs" data-testid="guide-off">
                Package Delivery gestures are off.{" "}
                <button type="button" className="font-semibold underline" onClick={() => void backend.interaction({ mode: "mission" }).then((i) => interactionStore.set(i), () => undefined)}>Turn them on</button>
              </p>
            )}
            <ul className="grid grid-cols-2 gap-2 md:grid-cols-3 2xl:grid-cols-5">
              {DELIVERY_ACTIONS.map((action) => {
                const can = availability(action, robot);
                const highlight = next === action.id;
                const stop = action.id === "stop";
                const active = seen !== null && action.gestures.includes(seen);
                return (
                  <li key={action.id} data-testid={`guide-${action.id}`} data-available={can.ok} data-highlight={highlight || undefined} data-active={active || undefined}
                    className={`flex min-w-0 items-center gap-2 rounded-lg border px-2 py-1.5 transition-[border-color,background-color,box-shadow] duration-200 ${
                      active ? "border-primary bg-tint shadow-[0_0_0_2px_var(--color-primary)]" : stop ? "border-error" : highlight ? "border-primary bg-tint" : "border-line"} ${can.ok || active ? "" : "opacity-65"}`}>
                    <span className="flex shrink-0 items-end -space-x-1.5 rounded-md bg-sunken px-1.5 pt-1">
                      {action.gestures.map((label, i) => (
                        <HandIllustration key={label} label={label} title={`${findGesture(label)?.name ?? label} hand`} className={i === 0 ? "h-12 w-10" : "h-9 w-8"} />
                      ))}
                    </span>
                    <span className="min-w-0 leading-tight">
                      <strong className="block truncate text-[13px]">{action.name}</strong>
                      <span className="block text-[11px] text-muted" title={action.how}>{SHORT[action.id] ?? action.how}</span>
                      <span className={`mt-0.5 line-clamp-2 block text-[11px] font-medium ${can.ok ? "text-success" : "text-muted"}`} data-testid={`guide-${action.id}-when`}>
                        {can.ok ? (highlight ? `Do it now: ${can.reason}` : can.reason) : `Not now: ${can.reason}`}
                      </span>
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}

/* Package Delivery uses its own gesture set while its page is open, and only then: other pages keep the standard one. */
export function useDeliveryGestures() {
  const live = useStore(linkStore, isLive);
  useEffect(() => {
    if (!live) return undefined;
    backend.interaction({ mode: "mission" }).then((i) => interactionStore.set(i), () => undefined);
    return () => { void backend.interaction({ mode: "standard", dynamic: false }).then((i) => interactionStore.set(i), () => undefined); };
  }, [live]);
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
        <span><strong>Package Delivery gestures</strong> <span className="text-muted">on by default: thumbs move, 1 / 2 / 3 fingers turn, Fist picks up, OK delivers, Call returns to the depot</span></span>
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
      <DeliveryGuide />
      <GestureControlSettings />
    </div>
  );
}
