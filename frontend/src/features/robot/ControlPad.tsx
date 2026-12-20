/* The pieces of the Robot Controls panel, shared by the page and by the fullscreen dock. Every button sends
   the same commands as a gesture would; a stop is released only by Resume. */
import { Eye, Frown, Hand, LocateFixed, Octagon, Pause, PartyPopper, Play, RotateCcw, RotateCw, Smile, Music, ThumbsUp, Volume2, VolumeX, ArrowDown, ArrowUp } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";
import { useRobotActions } from "../../components/robot/useRobotActions";
import { Button } from "../../components/ui/Button";
import { cx } from "../../lib/format";
import { type RobotCommand } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";

const pad = "grid size-12 place-items-center rounded-lg border border-edge bg-surface text-text transition-colors " +
  "enabled:hover:bg-tint enabled:active:bg-primary enabled:active:text-on-primary disabled:cursor-not-allowed disabled:opacity-50 [&>svg]:size-6";

export function Heading({ children }: { children: ReactNode }) {
  return <h3 className="text-xs font-semibold tracking-wide text-muted uppercase">{children}</h3>;
}

/* Four directions around one STOP. Stopping never waits and never asks. */
export function DPad({ className }: { className?: string }) {
  const { latched, state } = useStore(robotStore);
  const { run, stop } = useRobotActions();
  const locked = latched || state === "paused";
  return (
    <div role="group" aria-label="Move and turn" className={cx("grid w-fit grid-cols-3 gap-1.5 rounded-2xl border border-line bg-sunken p-2", className)}>
      <span />
      <button type="button" className={pad} aria-label="Go forward" title="Go forward" disabled={locked} onClick={() => run("forward")}><ArrowUp aria-hidden /></button>
      <span />
      <button type="button" className={pad} aria-label="Turn left" title="Turn left" disabled={locked} onClick={() => run("rotate_left")}><RotateCcw aria-hidden /></button>
      <button type="button" aria-label="Stop robot" title="Stop robot (Ctrl+.)" aria-keyshortcuts="Control+." onClick={stop}
        className="grid size-12 place-items-center rounded-full border-2 border-danger bg-danger text-on-danger shadow-1 transition-[filter] hover:brightness-110 active:brightness-90 [&>svg]:size-6">
        <Octagon aria-hidden />
      </button>
      <button type="button" className={pad} aria-label="Turn right" title="Turn right" disabled={locked} onClick={() => run("rotate")}><RotateCw aria-hidden /></button>
      <span />
      <button type="button" className={pad} aria-label="Go backward" title="Go backward" disabled={locked} onClick={() => run("backward")}><ArrowDown aria-hidden /></button>
      <span />
    </div>
  );
}

const SPEED_WORDS = ["Slow", "Medium", "Fast"];

/* One slider for the three speeds. Moving it sends the same "faster" and "slower" commands the gestures use. */
export function SpeedSlider() {
  const { speed, latched } = useStore(robotStore);
  const run = useRobotActions().run;
  const id = useId();
  const asked = useRef<number>(speed);
  useEffect(() => { asked.current = speed; }, [speed]);
  const change = (value: number) => {
    const steps = value - asked.current;
    asked.current = value;
    for (let i = 0; i < Math.abs(steps); i += 1) run(steps > 0 ? "faster" : "slower");
  };
  return (
    <div className="grid gap-1">
      <div className="flex items-baseline justify-between text-sm">
        <label htmlFor={id} className="font-medium">Speed</label>
        <span className="text-muted tabular-nums">{SPEED_WORDS[speed - 1]} · {speed} of 3</span>
      </div>
      <input id={id} type="range" min={1} max={3} step={1} value={speed} disabled={latched} className="speed-range"
        style={{ "--fill": `${((speed - 1) / 2) * 100}%` } as React.CSSProperties}
        aria-valuetext={`${SPEED_WORDS[speed - 1]}, ${speed} of 3`} onChange={(e) => change(Number(e.target.value))} />
      <div aria-hidden className="flex justify-between text-xs text-muted">{SPEED_WORDS.map((w) => <span key={w}>{w}</span>)}</div>
    </div>
  );
}

const EXPRESSIONS: { command: RobotCommand; label: string; icon: typeof Hand }[] = [
  { command: "greet", label: "Say hello", icon: Hand }, { command: "happy", label: "Happy", icon: Smile },
  { command: "disappointed", label: "Sad", icon: Frown }, { command: "celebrate", label: "Celebrate", icon: PartyPopper },
  { command: "dance", label: "Dance", icon: Music },
];

export function Expressions({ className }: { className?: string }) {
  const { latched, state } = useStore(robotStore);
  const { run } = useRobotActions();
  const locked = latched || state === "paused";
  return (
    <div role="group" aria-label="Expressions" className={cx("grid grid-cols-6 gap-2", className)}>
      {EXPRESSIONS.map(({ command, label, icon: Icon }, i) => (
        <Button key={command} disabled={locked} onClick={() => run(command)} className={cx("min-h-14 flex-col gap-1 px-1 text-sm [&>svg]:size-5", i < 3 ? "col-span-2" : "col-span-3")}><Icon aria-hidden />{label}</Button>
      ))}
    </div>
  );
}

/* Start or pause (one button that says which), look up, nod, mute, and the way home. */
export function Actions({ className }: { className?: string }) {
  const { latched, state, muted } = useStore(robotStore);
  const { run } = useRobotActions();
  const paused = state === "paused";
  const locked = latched || paused;
  const idle = state === "idle";
  return (
    <div role="group" aria-label="Actions" className={cx("grid grid-cols-2 gap-2", className)}>
      {idle || locked
        ? <Button variant="primary" disabled={locked} onClick={() => run("start")}><Play aria-hidden /> Start robot</Button>
        : <Button onClick={() => run("pause")}><Pause aria-hidden /> Pause robot</Button>}
      <Button className="px-2 text-sm" disabled={locked} onClick={() => run("home")}><LocateFixed aria-hidden /> Return to centre</Button>
      <Button disabled={locked} onClick={() => run("attention")}><Eye aria-hidden /> Pay attention</Button>
      <Button disabled={locked} onClick={() => run("confirm")}><ThumbsUp aria-hidden /> Nod yes</Button>
      <Button className="col-span-2" disabled={latched} aria-pressed={muted} onClick={() => run("mute")}>
        {muted ? <VolumeX aria-hidden /> : <Volume2 aria-hidden />} {muted ? "Sound is off" : "Mute sound"}
      </Button>
    </div>
  );
}

/* The one place that releases a stop or a pause. */
export function Release() {
  const { latched, state } = useStore(robotStore);
  const { resume } = useRobotActions();
  if (!latched && state !== "paused") return null;
  return (
    <div role="status" className="flex flex-wrap items-center justify-between gap-2 rounded-lg border-2 border-danger bg-sunken p-3">
      <p className="text-sm font-medium">{latched ? "Stopped. Gestures cannot release this." : "Paused."}</p>
      <Button variant="primary" onClick={resume}><Play aria-hidden /> Resume robot</Button>
    </div>
  );
}
