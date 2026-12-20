/* The delivery mission around the stage: a flash for every accepted or rejected action, the objective with its
   five steps, the timer and counters, and the summary when the package is delivered. The backend owns all of
   this; the components only read it. */
import { Check, CircleAlert, Navigation, PackageCheck, PackageOpen, RefreshCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";
import type { MissionEvent, MissionState, MissionStatus } from "../../types/api";
import { Button } from "../ui/Button";
import { useRobotActions } from "./useRobotActions";

export const STEPS: { state: MissionState; label: string }[] = [
  { state: "ready", label: "Ready" },
  { state: "navigate_to_pickup", label: "Go to pickup" },
  { state: "package_collected", label: "Package collected" },
  { state: "transporting", label: "Transporting" },
  { state: "delivery_completed", label: "Delivered" },
];

export function formatTime(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/* Seconds since the mission began (live), or the final time once it is over. */
export function useElapsed(mission: MissionStatus | null | undefined): number {
  const started = mission?.started_at ? Date.parse(mission.started_at) : null;
  const done = mission?.elapsed_s ?? null;
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (started === null || done !== null) return undefined;
    const id = window.setInterval(() => setNow(Date.now()), 250);
    return () => window.clearInterval(id);
  }, [started, done]);
  if (done !== null) return done;
  return started === null ? 0 : Math.max(0, (now - started) / 1000);
}

/* A short flash over the floor: green when something worked, red when it was refused. */
export function MissionBanner() {
  const [shown, setShown] = useState<MissionEvent | null>(null);
  useEffect(() => {
    let seen = robotStore.get().mission?.last_event?.seq ?? 0;
    let timer = 0;
    const off = robotStore.subscribe(() => {
      const event = robotStore.get().mission?.last_event;
      if (!event || event.seq === seen) return;
      seen = event.seq;
      setShown(event);
      window.clearTimeout(timer);
      timer = window.setTimeout(() => setShown(null), 2600);
    });
    return () => { off(); window.clearTimeout(timer); };
  }, []);
  if (!shown) return null;
  const tone = shown.ok ? "border-success bg-surface text-text" : "border-error bg-surface text-text";
  const Icon = shown.ok ? Check : CircleAlert;
  return (
    <div role="status" data-testid="mission-feedback" data-ok={shown.ok} key={shown.seq}
      className={`pointer-events-none absolute left-1/2 top-24 z-10 flex max-w-[88%] -translate-x-1/2 items-center gap-2 rounded-full border px-4 py-2 text-sm font-semibold shadow-lg backdrop-blur ${tone}`}>
      <Icon className="size-4 shrink-0" aria-hidden />{shown.message}
    </div>
  );
}

/* The finished mission. */
export function MissionSummary() {
  const mission = useStore(robotStore, (r) => r.mission ?? null);
  const { reset } = useRobotActions();
  if (mission?.state !== "delivery_completed") return null;
  return (
    <div className="absolute inset-x-0 bottom-4 z-10 flex justify-center px-4" data-testid="mission-summary">
      <div className="w-full max-w-sm rounded-xl border border-success bg-surface p-4 shadow-2xl backdrop-blur">
        <h3 className="flex items-center gap-2 text-lg font-bold"><PackageCheck className="size-5 text-success" aria-hidden /> Delivery completed</h3>
        <dl className="mt-3 grid grid-cols-3 gap-2 text-center">
          <div><dt className="text-xs text-muted">Time</dt><dd className="text-xl font-bold tabular-nums" data-testid="summary-time">{formatTime(mission.elapsed_s ?? 0)}</dd></div>
          <div><dt className="text-xs text-muted">Commands</dt><dd className="text-xl font-bold tabular-nums" data-testid="summary-commands">{mission.commands}</dd></div>
          <div><dt className="text-xs text-muted">Blocked moves</dt><dd className="text-xl font-bold tabular-nums" data-testid="summary-blocked">{mission.blocked}</dd></div>
        </dl>
        <Button variant="primary" className="mt-3 w-full" onClick={reset}><RefreshCcw aria-hidden /> Reset mission</Button>
      </div>
    </div>
  );
}

/* The mission in three steps: pick up, navigate, deliver. The backend's five states fold into these. */
const PHASES = [
  { label: "Pickup", icon: PackageOpen, states: ["ready", "navigate_to_pickup"] },
  { label: "Navigate", icon: Navigation, states: ["package_collected", "transporting"] },
  { label: "Deliver", icon: PackageCheck, states: ["delivery_completed"] },
] as const;

/* Objective, progress, timer and counters. `hud` floats it over the top of the 3D view. */
export function MissionStrip({ hud }: { hud?: boolean }) {
  const mission = useStore(robotStore, (r) => r.mission ?? null);
  const elapsed = useElapsed(mission);
  const frame = hud ? "pointer-events-none absolute inset-0 z-10" : "grid gap-2 border-t border-line px-4 py-3 justify-items-center";
  const stepsAt = hud ? "absolute left-1/2 top-3 -translate-x-1/2" : "";
  const lineAt = hud ? "absolute left-1/2 bottom-3 w-max max-w-[60%] -translate-x-1/2" : "";
  if (!mission) {
    return (
      <div className={frame} data-testid="mission-strip">
        <p className={`${stepsAt} rounded-full border border-line bg-surface/85 px-3 py-1 text-xs text-muted backdrop-blur-sm`}>Connect to run the package mission.</p>
      </div>
    );
  }
  const at = Math.max(0, PHASES.findIndex((phase) => (phase.states as readonly string[]).includes(mission.state)));
  const done = mission.state === "delivery_completed";
  return (
    <div className={frame} data-testid="mission-strip" data-state={mission.state}>
      <ol aria-label="Mission progress" className={`${stepsAt} pointer-events-auto flex items-center gap-1 rounded-full border border-line bg-surface/90 p-1 shadow-1 backdrop-blur-sm`}>
        {PHASES.map((phase, i) => {
          const complete = done || i < at, current = !done && i === at;
          const Icon = complete ? Check : phase.icon;
          return (
            <li key={phase.label} aria-current={current ? "step" : undefined} data-step={complete ? "done" : current ? "current" : "todo"}
              className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-colors duration-300 ${complete ? "bg-success text-on-primary" : current ? "bg-primary text-on-primary" : "text-muted"}`}>
              <Icon className="size-3.5" aria-hidden />{phase.label}
            </li>
          );
        })}
      </ol>
      <p className={`${lineAt} flex max-w-full flex-wrap items-center justify-center gap-x-3 rounded-full border border-line bg-surface/90 px-3 py-1 text-xs backdrop-blur-sm`}>
        <span className="sr-only">Objective: </span><strong data-testid="mission-objective" className="truncate">{mission.objective}</strong>
        <span className="tabular-nums text-muted">
          <strong className="font-semibold text-text" data-testid="mission-time">{formatTime(elapsed)}</strong>
          <span aria-hidden> · </span><strong className="font-semibold text-text" data-testid="mission-commands">{mission.commands}</strong> commands
          <span aria-hidden> · </span><strong className="font-semibold text-text" data-testid="mission-blocked">{mission.blocked}</strong> blocked
        </span>
      </p>
    </div>
  );
}
