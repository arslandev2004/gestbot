/* Immersive mode: one reusable wrapper that lets any scene (the robot, the neighbourhood, the humanoid) fill the whole
   screen. The scene is the SAME element before and after, so nothing is rebuilt and the camera session and robot state
   carry on untouched. Native fullscreen where the browser has it, a full-window layer where it does not. */
import { Maximize2, Minimize2, Play } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { cx } from "../../lib/format";
import { findGesture } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { predictionStore, robotStore } from "../../lib/stores/stores";
import { toastStore } from "../../lib/stores/ui";
import { StopButton } from "../robot/StopControls";
import { useRobotActions } from "../robot/useRobotActions";
import { useRobotPose } from "../robot/useRobotPose";
import { FloatingCamera } from "./FloatingCamera";
import { immersiveStore } from "./store";

const IDLE_MS = 3000;

function CompactFeedback() {
  const { words } = useRobotPose();
  const last = useStore(robotStore, (r) => r.last_action);
  const label = useStore(predictionStore, (p) => p.find((x) => x.label !== null)?.label ?? null);
  const speed = useStore(robotStore, (r) => r.speed);
  const [cleared, setCleared] = useState<string | null>(null);
  useEffect(() => { // an action's result stays on screen for a few seconds, then clears
    if (!last) return undefined;
    const timer = window.setTimeout(() => setCleared(last.at), 4000);
    return () => window.clearTimeout(timer);
  }, [last]);
  const recent = last && cleared !== last.at ? last : null;
  return (
    <div role="status" aria-live="polite" data-testid="immersive-feedback"
      className="pointer-events-auto grid max-w-[min(26rem,60vw)] gap-0.5 rounded-lg border border-line bg-surface/85 px-3 py-2 text-sm shadow-1 backdrop-blur-sm">
      <p className="flex flex-wrap items-center gap-x-2 font-semibold">{words}<span className="text-xs font-normal text-muted">Speed {speed} of 3</span></p>
      {label && <p className="text-xs text-muted">Gesture: {findGesture(label)?.name ?? label}</p>}
      {recent && <p className={cx("text-xs", recent.accepted ? "text-success" : "text-warning")}>{recent.accepted ? "✓" : "✕"} {recent.message}</p>}
    </div>
  );
}

function ReleaseChip() {
  const latched = useStore(robotStore, (r) => r.latched);
  const { resume } = useRobotActions();
  if (!latched) return null;
  return (
    <button type="button" onClick={resume}
      className="pointer-events-auto inline-flex min-h-11 items-center gap-2 rounded-md border border-primary bg-primary px-4 font-medium text-on-primary">
      <Play className="size-5" aria-hidden /> Resume robot
    </button>
  );
}

export function ImmersiveStage({ children, camera, dock, label = "scene" }:
  { children: ReactNode; camera?: ReactNode; dock?: ReactNode; label?: string }) {
  const root = useRef<HTMLDivElement>(null);
  const native = useRef(false);
  const [on, setOn] = useState(false);
  const [awake, setAwake] = useState(true);
  const error = useStore(toastStore, (list) => list.filter((t) => t.kind === "error").at(-1)?.message ?? null);

  const enter = useCallback(() => {
    setOn(true);
    immersiveStore.set(true);
    const el = root.current;
    if (el?.requestFullscreen) {
      el.requestFullscreen({ navigationUI: "hide" }).then(() => { native.current = true; }, () => { native.current = false; });
    }
  }, []);
  const exit = useCallback(() => {
    setOn(false);
    immersiveStore.set(false);
    if (native.current && document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
    native.current = false;
  }, []);

  useEffect(() => () => { immersiveStore.set(false); }, []);
  useEffect(() => {
    if (!on) return undefined;
    const onChange = () => { if (native.current && !document.fullscreenElement) exit(); }; // Escape in native fullscreen
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") exit(); };               // and in the full-window fallback
    document.addEventListener("fullscreenchange", onChange);
    window.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("fullscreenchange", onChange); window.removeEventListener("keydown", onKey); };
  }, [on, exit]);

  /* Nonessential controls fade after a few quiet seconds and return on any movement, touch or key. */
  useEffect(() => {
    if (!on) return undefined;
    let timer = 0;
    const wake = () => { setAwake(true); window.clearTimeout(timer); timer = window.setTimeout(() => setAwake(false), IDLE_MS); };
    wake();
    const el = root.current;
    el?.addEventListener("pointermove", wake);
    el?.addEventListener("pointerdown", wake);
    window.addEventListener("keydown", wake);
    return () => { window.clearTimeout(timer); el?.removeEventListener("pointermove", wake); el?.removeEventListener("pointerdown", wake); window.removeEventListener("keydown", wake); };
  }, [on]);

  const fade = cx("transition-opacity duration-300 motion-reduce:transition-none", !awake && "pointer-events-none opacity-0 focus-within:pointer-events-auto focus-within:opacity-100");
  return (
    <div ref={root} data-immersive={on} data-testid="immersive-root"
      className={cx("min-w-0", on ? "fixed inset-0 z-300 overflow-hidden bg-stage" : "relative", on && !awake && "cursor-none")}>
      <div className={on ? "absolute inset-0 overflow-hidden" : undefined}>{children}</div>

      {!on && (
        <button type="button" onClick={enter} aria-label={`Fullscreen ${label}`} title="Fullscreen"
          className="absolute top-2 right-2 z-10 grid size-9 place-items-center rounded-md border border-line bg-surface/80 text-text backdrop-blur-sm transition-colors hover:bg-surface">
          <Maximize2 className="size-4" aria-hidden />
        </button>
      )}

      {on && (
        <div className="pointer-events-none absolute inset-0 z-20" data-testid="immersive-overlay">
          <div className="absolute top-3 left-3"><CompactFeedback /></div>
          <div className="absolute top-3 right-3 flex items-center gap-2">
            <div className="pointer-events-auto"><ReleaseChip /></div>
            <div className="pointer-events-auto"><StopButton /></div>
            <button type="button" onClick={exit} aria-label="Exit fullscreen" title="Exit fullscreen (Esc)"
              className="pointer-events-auto grid size-11 place-items-center rounded-md border border-edge bg-surface/90 text-text backdrop-blur-sm hover:bg-surface">
              <Minimize2 className="size-5" aria-hidden />
            </button>
          </div>
          {camera && <FloatingCamera boundary={root} awake={awake}>{camera}</FloatingCamera>}
          {dock && <div className={cx("absolute inset-x-0 bottom-4 flex justify-center px-3", fade)}><div className="pointer-events-auto max-w-full">{dock}</div></div>}
          {error && <p role="alert" className="pointer-events-auto absolute bottom-4 left-4 max-w-sm rounded-md border border-error bg-surface px-3 py-2 text-sm text-error">{error}</p>}
        </div>
      )}
    </div>
  );
}
