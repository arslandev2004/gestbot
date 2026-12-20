/* Test one model at a time: choose it, choose the gesture you will perform, press Start.
   An attempt only listens AFTER its countdown, so an earlier gesture can never be scored. */
import { Download, RotateCcw, Play } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import { Select } from "../../components/ui/Select";
import { Switch } from "../../components/ui/Switch";
import { StatusBadge, type Tone } from "../../components/ui/StatusBadge";
import {
  attemptsToCsv, judgeDynamic, judgeStatic, tally, type Attempt, type Judgement, type TestModel,
} from "../../lib/attempts";
import { backend } from "../../lib/backend/client";
import { MAPPING_NAMES, findGestureByLabel, gestureName, useCatalogue, useRegistry } from "../../lib/catalogue";
import { DYNAMIC_CLASSES, DYNAMIC_SOURCE } from "../../lib/dynamicClasses";
import { GestureLearn } from "../guide/DynamicGuide";
import { GESTURES, findGesture } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { dynamicStore, predictionStore, robotStore, systemStore } from "../../lib/stores/stores";
import { testRequestStore } from "../../lib/testRequest";
import { notify } from "../../lib/stores/ui";
import type { Prediction } from "../../types/api";
import { LiveCameraPanel } from "../studio/Live";
import { diagnose, type Finding } from "./diagnosis";
import { Source } from "./shared";

type Phase = "idle" | "countdown" | "settling" | "listening";
const TONE: Record<string, [Tone, string]> = {
  correct: ["ok", "Correct"], incorrect: ["error", "Incorrect"], rejected: ["warning", "Rejected"], no_result: ["off", "No result"],
};
const FIRST_STATIC = GESTURES[0]?.label ?? "call";
const FIRST_DYNAMIC = DYNAMIC_CLASSES[0]?.label ?? "class_01";
/* Plain-language feedback for one attempt. Confidence is the model's score, not its accuracy. */
export function feedbackFor(a: Attempt, catalogue: ReturnType<typeof useCatalogue>["catalogue"]): string {
  const name = (l: string | null) => gestureName(catalogue, l);
  if (a.outcome === "correct") return `Correct gesture recognised: ${name(a.predicted)}.`;
  if (a.outcome === "incorrect") return `A different gesture was detected: ${name(a.predicted)} instead of ${name(a.expected)}. Check the starting position and try again.`;
  if (a.status === "insufficient_data") return "No hand detected for most of the recording. Keep your whole hand in view.";
  if (a.outcome === "rejected") return "Confidence too low: the model was not sure enough, so no gesture is given. Perform it slowly and clearly.";
  if (a.status === "timeout") return "No stable prediction yet. Start the movement right at \"Go\" and finish it clearly.";
  return "No result this time. Check the camera and the dynamic model status, then try again.";
}
const toneOf = (outcome: string): [Tone, string] => TONE[outcome] ?? ["off", outcome];
const STALE_MS = 300; // predictions this soon after "Go" may still describe the moment before it

export interface Timing { countdownSeconds: number; listenMs: number; timeoutMs: number; captureSeconds: number }
export const DEFAULT_TIMING: Timing = { countdownSeconds: 3, listenMs: 3000, timeoutMs: 12000, captureSeconds: 2.5 };

export function ModelTest({ timing = DEFAULT_TIMING }: { timing?: Timing }) {
  const running = useStore(systemStore, (s) => s?.session.state === "running");
  const dynamicModel = useStore(dynamicStore, (d) => d?.model ?? null);
  const [request] = useState(() => testRequestStore.get()); // "Try gesture" in the guide: open with that gesture chosen
  const [model, setModel] = useState<TestModel>(request?.model ?? "static_e8");
  const [expected, setExpected] = useState(request?.expected ?? FIRST_STATIC);
  const [phase, setPhase] = useState<Phase>("idle");
  const [count, setCount] = useState(0);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [last, setLast] = useState<Attempt | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [robotMode, setRobotMode] = useState(false); // dynamic SVM + opt-in robot command preview
  const [armed, setArmed] = useState(false); // this page asked the backend to let the chosen gesture drive the robot
  const armedRef = useRef(false);
  const { catalogue } = useCatalogue(model === "dynamic_svm");
  const { registry } = useRegistry(robotMode);
  const robotState = useStore(robotStore, (r) => r.state);
  const lastRobotMessage = useStore(robotStore, (r) => r.last_action?.message ?? null);
  const nextId = useRef(1);
  const run = useRef<{ cleanup: () => void } | null>(null);

  const options = useMemo(() => (model === "static_e8"
    ? GESTURES.map((g) => ({ value: g.label, text: `${g.name} (${g.label})` }))
    : (robotMode
      ? (catalogue?.gestures ?? []).filter((g) => g.robot.action && g.robot.state !== "disabled" && g.reliability.level !== "low")
        .map((g) => ({ value: g.label, text: `${g.functional_name} → ${registry?.actions[g.robot.action ?? ""]?.name ?? g.robot.action}` }))
      : DYNAMIC_CLASSES.map((c) => ({ value: c.label, text: catalogue ? `${gestureName(catalogue, c.label)} (${c.title})` : c.title })))), [model, catalogue, robotMode, registry]);

  const stop = useCallback(() => { run.current?.cleanup(); run.current = null; }, []);
  useEffect(() => stop, [stop]);
  /* Switch the robot test off whenever it is no longer needed: leaving the page, another gesture or mode, no camera. */
  const disarm = useCallback(() => {
    if (!armedRef.current) return;
    armedRef.current = false; setArmed(false);
    backend.setDynamicInteraction(false, []).catch(() => undefined);
  }, []);
  useEffect(() => disarm, [disarm]);
  useEffect(() => { if (!running) disarm(); }, [running, disarm]);
  useEffect(() => { testRequestStore.set(null); }, []); // the "Try gesture" request is used once
  useEffect(() => { if (!running) { stop(); queueMicrotask(() => setPhase("idle")); } }, [running, stop]);

  function changeModel(next: TestModel | "robot_interaction") {
    stop(); disarm(); setPhase("idle");
    const robot = next === "robot_interaction";
    setRobotMode(robot); setModel(robot ? "dynamic_svm" : next);
    setExpected(next === "static_e8" ? FIRST_STATIC : robot ? "class_12" : FIRST_DYNAMIC);
  }

  async function arm(on: boolean) {
    if (!on) { disarm(); return; }
    try {
      await backend.setDynamicInteraction(true, [Number(expected.slice(6))]);
      armedRef.current = true; setArmed(true);
    } catch (error) {
      notify((error as Error).message || "Could not enable the robot test.", "error");
    }
  }

  function finish(judgement: Judgement, startedAt: number, kind: TestModel, wanted: string, command?: Attempt["command"]) {
    stop();
    const attempt: Attempt = { ...judgement, id: nextId.current++, time: new Date().toISOString(), model: kind,
      expected: wanted, seconds: Math.max(0, (performance.now() - startedAt) / 1000), command };
    setAttempts((list) => [...list, attempt]);
    setLast(attempt);
    setPhase("idle");
  }

  function start() {
    stop();
    setLast(null);
    const kind = model, wanted = expected;
    const timers: ReturnType<typeof setTimeout>[] = [];
    const unsubscribe: (() => void)[] = [];
    run.current = { cleanup: () => { timers.forEach(clearTimeout); unsubscribe.forEach((u) => u()); } };
    let remaining = timing.countdownSeconds;
    setPhase("countdown"); setCount(remaining);

    const listen = () => {
      const began = performance.now();
      if (kind === "static_e8") {
        const frames: Prediction[][] = [];
        setPhase("listening");
        unsubscribe.push(predictionStore.subscribe(() => {
          if (performance.now() - began >= STALE_MS) frames.push(predictionStore.get());
        }));
        timers.push(setTimeout(() => finish(judgeStatic(wanted, frames), began, kind, wanted), timing.listenMs));
        return;
      }
      // Dynamic: ask the backend to record the next few seconds and classify them once (no movement gate).
      // The result is tied to this request's id, so no earlier result can be taken for it.
      let id: number | null = null;
      setPhase("settling");
      const check = () => {
        const c = dynamicStore.get()?.capture;
        if (!c || id === null || c.id !== id) return;
        if (c.phase === "recording") { setPhase("listening"); return; }
        if (c.phase === "classifying") { setPhase("settling"); return; }
        setFindings(diagnose(wanted, c));
        finish(judgeDynamic(wanted, { state: c.state ?? "error", label: c.label ?? null, confidence: c.confidence ?? null, reason: c.reason,
          closest_label: c.closest_label, closest_confidence: c.closest_confidence }), began, kind, wanted, c.command);
      };
      unsubscribe.push(dynamicStore.subscribe(check));
      backend.startDynamicCapture(timing.captureSeconds).then(
        (started) => { id = started.id; setPhase("listening"); check(); },
        (error: Error) => finish({ predicted: null, confidence: null, outcome: "no_result", status: "error", detail: error.message }, began, kind, wanted));
      timers.push(setTimeout(() => finish(judgeDynamic(wanted, null), began, kind, wanted), timing.timeoutMs));
    };

    const tick = () => {
      remaining -= 1;
      if (remaining <= 0) { setCount(0); listen(); return; }
      setCount(remaining);
      timers.push(setTimeout(tick, 1000));
    };
    timers.push(setTimeout(tick, 1000));
  }

  function reset() { stop(); setPhase("idle"); setAttempts([]); setLast(null); nextId.current = 1; }

  function exportCsv() {
    const url = URL.createObjectURL(new Blob([attemptsToCsv(attempts)], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url; link.download = `gestro_model_test_${model}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    notify("CSV saved to your downloads.", "success");
  }

  const totals = tally(attempts);
  const predictedGesture = last && model === "dynamic_svm" ? findGestureByLabel(catalogue, last.predicted ?? undefined) : undefined;
  const gesture = model === "static_e8" ? findGesture(expected) : undefined;
  const chosen = findGestureByLabel(catalogue, expected);
  const busy = phase !== "idle";
  const dynamicReady = model === "static_e8" || dynamicModel === "loaded";
  const message = phase === "countdown" ? `Get ready: ${count}`
    : phase === "settling" ? (model === "static_e8" ? "…" : "Working out the result…")
    : phase === "listening" ? (model === "static_e8" ? "Hold the gesture now" : "Recording: perform the gesture now") : "";

  return (
    <div className="grid min-w-0 gap-4">
      <Source title="Live, scored attempts">
        Pick a model and the gesture you will perform, then press Start. After a short countdown the next result is
        scored against your choice. Results are kept in this page and saved only when you export them.
      </Source>
      <div className="grid min-w-0 gap-4 lg:grid-cols-2">
        <LiveCameraPanel />
        <Panel title="Test setup">
          <div className="grid gap-3">
            <Select label="Model" value={robotMode ? "robot_interaction" : model} disabled={busy} onChange={(e) => changeModel(e.target.value as TestModel | "robot_interaction")}>
              <option value="static_e8">Static: E8 (robot responds as usual)</option>
              <option value="dynamic_svm">Dynamic: DHG SVM (shadow mode, never moves the robot)</option>
              <option value="robot_interaction">Robot interaction: dynamic gesture → robot command (opt-in)</option>
            </Select>
            <Select label="Gesture you will perform" value={expected} disabled={busy} onChange={(e) => { disarm(); setExpected(e.target.value); }}>
              {options.map((o) => <option key={o.value} value={o.value}>{o.text}</option>)}
            </Select>
            <div className="rounded-sm border border-line p-3 text-sm" data-testid="instructions">
              {gesture ? (
                <p><strong>{gesture.name}:</strong> {gesture.description} Configured robot action: {gesture.action}.</p>
              ) : model === "static_e8" ? null : (
                chosen ? (
                  <div className="grid gap-2">
                    <p className="font-semibold">Step 2: learn {chosen.name} ({DYNAMIC_CLASSES.find((c) => c.label === expected)?.title})</p>
                    <GestureLearn gesture={chosen} compact />
                    <p className="text-xs text-muted">Name is provisional. Robot action: none (shadow mode). {DYNAMIC_SOURCE}</p>
                  </div>
                ) : (
                  <p>
                    <strong>{DYNAMIC_CLASSES.find((c) => c.label === expected)?.title}:</strong> no verified description is loaded.
                    Copy the movement in its demonstration (Gesture Guide, Dynamic tab) during the 2.5 s recording, starting at "Go". Robot action: none. {DYNAMIC_SOURCE}
                  </p>
                )
              )}
            </div>
            {robotMode && (
              <RobotPanel gesture={chosen} registry={registry} armed={armed} onArm={arm} robotState={robotState} message={lastRobotMessage} disabled={busy || !running} />
            )}
            {model === "dynamic_svm" && (
              <p className="text-xs text-muted" data-testid="capture-note">
                Dynamic test = a timed recording. The backend searches the recording for the most confident movement window, so it
                finds finger gestures the live movement gate misses, but it is more permissive than live use and can accept
                a non-gesture. Treat it as a way to check the model, not as its calibrated accuracy.
              </p>
            )}
            {!running && <p role="status" className="text-sm text-warning">Start the camera first.</p>}
            {model === "dynamic_svm" && running && !dynamicReady && (
              <p role="status" className="text-sm text-warning">The dynamic model is not available, so dynamic attempts cannot be scored.</p>
            )}
            <div className="flex flex-wrap gap-2">
              <Button variant="primary" disabled={!running || busy || !dynamicReady} onClick={start}><Play aria-hidden /> Start test</Button>
              <Button onClick={reset}><RotateCcw aria-hidden /> Reset</Button>
              <Button disabled={attempts.length === 0} onClick={exportCsv}><Download aria-hidden /> Export CSV</Button>
            </div>
            <p role="status" aria-live="polite" className="min-h-6 text-lg font-semibold" data-testid="test-phase">{message}</p>
          </div>
        </Panel>
      </div>
      <Panel title="Latest attempt" aside={last && <StatusBadge tone={toneOf(last.outcome)[0]}>{toneOf(last.outcome)[1]}</StatusBadge>}>
        {last ? (
          <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-4" data-testid="last-attempt">
            <div><dt className="text-xs text-muted">Expected</dt><dd className="font-semibold">{last.expected}</dd></div>
            <div><dt className="text-xs text-muted">Predicted</dt><dd className="font-semibold" data-testid="last-predicted">{last.predicted ?? "none"}</dd></div>
            <div><dt className="text-xs text-muted">Confidence</dt><dd className="tabular-nums">{last.confidence === null ? "—" : `${Math.round(last.confidence * 100)}%`}</dd></div>
            <div><dt className="text-xs text-muted">Detail</dt><dd className="text-sm">{last.detail}</dd></div>
            {last.command && (
              <div className="sm:col-span-4"><dt className="text-xs text-muted">Robot response</dt>
                <dd data-testid="robot-response">{last.command.executed ? `Sent to the robot: ${registry?.actions[last.command.action ?? ""]?.name ?? last.command.action}. ${last.command.reason}` : `Not sent to the robot: ${last.command.reason}`}</dd></div>
            )}
            {last.model === "dynamic_svm" && <>
              <div><dt className="text-xs text-muted">Expected gesture</dt><dd data-testid="expected-name">{gestureName(catalogue, last.expected)}</dd></div>
              <div><dt className="text-xs text-muted">Predicted gesture</dt><dd data-testid="predicted-name">{last.predicted ? (predictedGesture?.functional_name ?? gestureName(catalogue, last.predicted)) : "none (rejected or not seen)"}</dd></div>
              <div><dt className="text-xs text-muted">Accepted?</dt><dd data-testid="accepted">{last.predicted ? "Accepted (score at or above 0.647685)" : "Rejected"}</dd></div>
              <div><dt className="text-xs text-muted">Matches your choice?</dt><dd data-testid="matches">{last.outcome === "correct" ? "Yes" : "No"}</dd></div>
            </>}
          </dl>
        ) : <p className="text-sm text-muted">No attempt yet.</p>}
        {last && (
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <p role="status" data-testid="feedback" className="text-sm font-medium">{feedbackFor(last, catalogue)}</p>
            <Button disabled={!running || busy || !dynamicReady} onClick={start}><RotateCcw aria-hidden /> Try again</Button>
          </div>
        )}
      </Panel>
      {model === "dynamic_svm" && findings.length > 0 && (
        <Panel title="Diagnosis of the last recording">
          <ul className="grid gap-1.5 text-sm" data-testid="diagnosis">
            {findings.map((f, i) => (
              <li key={i} className={f.level === "problem" ? "text-warning" : f.level === "ok" ? "text-success" : ""}>
                <strong>{f.level === "problem" ? "Problem: " : f.level === "ok" ? "OK: " : ""}</strong>{f.text}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">
            This is a controlled recording judged by the same frozen model. Results you save with Export CSV are for diagnosis only:
            if they are ever used to tune thresholds or train, they can no longer be quoted as independent accuracy.
          </p>
        </Panel>
      )}
      {model === "dynamic_svm" && <SvmExplainer />}
      <Panel title={`Attempt history (${totals.total}): ${totals.correct} correct, ${totals.incorrect} incorrect, ${totals.rejected} rejected, ${totals.noResult} no result`}>
        {attempts.length === 0 ? <p className="text-sm text-muted">Nothing recorded yet.</p> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-left text-sm">
              <thead><tr className="text-muted"><th className="py-1 pr-3">#</th><th className="pr-3">Model</th><th className="pr-3">Expected</th>
                <th className="pr-3">Predicted</th><th className="pr-3">Confidence</th><th className="pr-3">Result</th><th>Detail</th></tr></thead>
              <tbody>
                {[...attempts].reverse().map((a) => (
                  <tr key={a.id} className="border-t border-line">
                    <td className="py-1 pr-3 tabular-nums">{a.id}</td><td className="pr-3">{a.model === "static_e8" ? "Static E8" : "Dynamic SVM"}</td>
                    <td className="pr-3">{a.expected}</td><td className="pr-3">{a.predicted ?? "none"}</td>
                    <td className="pr-3 tabular-nums">{a.confidence === null ? "—" : `${Math.round(a.confidence * 100)}%`}</td>
                    <td className="pr-3"><StatusBadge tone={toneOf(a.outcome)[0]}>{toneOf(a.outcome)[1]}</StatusBadge></td><td>{a.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}

/* A short, plain explanation of the dynamic classifier. */
function SvmExplainer() {
  return (
    <Panel title="How the dynamic recognition works">
      <div className="grid gap-2 text-sm" data-testid="svm-explainer">
        <p><strong>What is an SVM?</strong> A Support Vector Machine is a classifier that learned, from many recorded examples, where the boundaries lie between the 27 movement types.</p>
        <p><strong>How Gestro uses it.</strong> The camera finds your hand, Gestro measures how the hand and fingers move over about one second, and the SVM compares that movement with what it learned.</p>
        <p><strong>Why perform clearly?</strong> The model sees the whole movement, so a clear start, a smooth motion and a short pause at the end give it the best chance. Keep your whole hand in view.</p>
        <p><strong>The confidence score.</strong> It is how strongly the model prefers one gesture over the others. It is <em>not</em> accuracy. Gestro only accepts a result at or above 0.647685.</p>
        <p><strong>Why low scores are rejected.</strong> A wrong answer is worse than no answer, so an unsure result is shown as "rejected" rather than guessed. Dynamic gestures never move the robot in this version.</p>
      </div>
    </Panel>
  );
}

/* Safe command preview and the per-test opt-in. Nothing here is on by default or survives leaving the page. */
function RobotPanel({ gesture, registry, armed, onArm, robotState, message, disabled }: {
  gesture: ReturnType<typeof findGestureByLabel>; registry: ReturnType<typeof useRegistry>["registry"]; armed: boolean;
  onArm: (on: boolean) => void; robotState: string; message: string | null; disabled: boolean;
}) {
  const action = gesture?.robot.action ? registry?.actions[gesture.robot.action] : undefined;
  return (
    <div className="grid gap-2 rounded-sm border border-line p-3 text-sm" data-testid="robot-panel">
      <p className="font-semibold">Command preview</p>
      {gesture && action ? (
        <p data-testid="command-preview">
          If <strong>{gesture.functional_name}</strong> is recognised (score at or above {gesture.min_confidence}), Joint will:{" "}
          <strong>{action.name}</strong>. {action.response} Mapping: {MAPPING_NAMES[gesture.robot.state]}.
        </p>
      ) : <p>No supported robot command for this gesture.</p>}
      <Switch label="Let this gesture move the robot (this test only)" checked={armed} onChange={(on) => { if (!disabled) onArm(on); }}
        hint="Off: the test only previews. It switches itself off when you leave, change gesture or stop the camera. Stop always works first." />
      <p className="text-xs text-muted" data-testid="robot-live">Robot now: {robotState}{message ? ` · ${message}` : ""}</p>
    </div>
  );
}
