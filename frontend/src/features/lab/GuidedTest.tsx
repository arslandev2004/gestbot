/* The guided test. The backend runs it and keeps the results; this screen
   shows no prediction until the participant has confirmed the trial. */
import { Circle, LoaderCircle, Pause, Play, SkipForward, Square } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { HandDrawing } from "../../components/hand/HandDrawing";
import { RobotStage } from "../../components/robot/RobotStage";
import { Button, ButtonLink } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Panel } from "../../components/ui/Panel";
import { Select } from "../../components/ui/Select";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { backend } from "../../lib/backend/client";
import { GESTURES, gestureName } from "../../lib/gestures";
import { announce, notify } from "../../lib/stores/ui";
import type { GuidedState, LabTrial } from "../../types/lab";
import { LiveCameraPanel, useSession } from "../studio/Live";
import { ms, percent, ResultsTable, Source, usePolled, Verdict, type Column } from "./shared";

const COMMAND_GESTURES = GESTURES.filter((g) => g.command);
const REASONS = [
  ["wrong_gesture_performed", "A different gesture was performed"],
  ["wrong_hand", "The wrong hand was used"],
  ["interrupted", "The participant was interrupted or not ready"],
  ["camera_or_software_fault", "Camera or software fault"],
  ["other", "Other (describe it)"],
] as const;
const SOUNDS: Partial<Record<GuidedState["phase"], string>> = {
  countdown: "Get ready.", recording: "Recording. Hold it.", confirm: "Recording finished. Please confirm.",
  finished: "The test is finished.",
};
const INPUT = "min-h-11 w-full rounded-sm border border-edge bg-surface px-3";

function Setup({ send, previous }: { send: (path: string, body?: unknown) => void; previous: boolean }) {
  const [all, setAll] = useState(true);
  const [chosen, setChosen] = useState<string[]>([]);
  const [hands, setHands] = useState("both");
  const [repetitions, setRepetitions] = useState(2);
  const [purpose, setPurpose] = useState("development");
  const [extras, setExtras] = useState(false);
  const gestures = all ? COMMAND_GESTURES.length : chosen.length;
  const total = gestures * (hands === "both" ? 2 : 1) * repetitions;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const field = new FormData(event.currentTarget);
    const text = (name: string) => String(field.get(name) ?? "");
    send("/guided", {
      participant: text("participant").toUpperCase(), purpose, hands, repetitions,
      gestures: all ? [] : chosen, shuffle: field.has("shuffle"), include_reliability: extras,
      conditions: { lighting: text("lighting"), background: text("background"),
        distance: text("distance"), notes: text("notes") },
    });
  }

  return (
    <Panel title={previous ? "Set up the next session" : "Set up a guided session"}>
      <form className="grid gap-4" onSubmit={submit}>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="grid content-start gap-1 text-sm font-medium">
            Participant code (no names)
            <input name="participant" required defaultValue="P01" pattern="[Pp][0-9]{2,3}" maxLength={4}
              className={INPUT} aria-describedby="code-help" />
            <span id="code-help" className="font-normal text-muted">P followed by two or three digits.</span>
          </label>
          <Select label="Session purpose" value={purpose} onChange={(e) => setPurpose(e.target.value)}>
            <option value="development">Development (may guide tuning)</option>
            <option value="evaluation">Evaluation (never used for tuning)</option>
          </Select>
          <Select label="Hand" value={hands} onChange={(e) => setHands(e.target.value)}>
            <option value="both">Right and left</option>
            <option value="Right">Right only</option>
            <option value="Left">Left only</option>
          </Select>
          <Select label="Repetitions of each gesture" value={repetitions}
            onChange={(e) => setRepetitions(Number(e.target.value))}>
            {[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}
          </Select>
          <Select label="Lighting" name="lighting" defaultValue="normal">
            <option value="bright">Bright</option><option value="normal">Normal</option><option value="dim">Dim</option>
          </Select>
          <Select label="Background" name="background" defaultValue="plain">
            <option value="plain">Plain</option><option value="cluttered">Cluttered</option>
          </Select>
          <Select label="Distance from the camera" name="distance" defaultValue="medium">
            <option value="near">Near (about 40 cm)</option><option value="medium">Medium (about 70 cm)</option>
            <option value="far">Far (over 1 m)</option>
          </Select>
          <label className="grid content-start gap-1 text-sm font-medium">
            Notes about conditions (optional, no names)
            <input name="notes" maxLength={200} className={INPUT} />
          </label>
        </div>

        <fieldset>
          <legend className="font-semibold">Gestures</legend>
          <label className="flex min-h-11 items-center gap-3">
            <input type="checkbox" className="size-5 accent-primary" checked={all}
              onChange={(e) => setAll(e.target.checked)} />
            All {COMMAND_GESTURES.length} command gestures
          </label>
          {!all && (
            <div className="grid grid-cols-2 gap-x-4 sm:grid-cols-3 xl:grid-cols-4">
              {COMMAND_GESTURES.map((g) => (
                <label key={g.label} className="flex min-h-11 items-center gap-3 text-sm">
                  <input type="checkbox" className="size-5 accent-primary" checked={chosen.includes(g.label)}
                    onChange={(e) => setChosen(e.target.checked
                      ? [...chosen, g.label] : chosen.filter((x) => x !== g.label))} />
                  {g.name}
                </label>
              ))}
            </div>
          )}
        </fieldset>

        <div>
          <label className="flex min-h-11 items-center gap-3">
            <input type="checkbox" name="shuffle" defaultChecked className="size-5 accent-primary" />
            Random order
          </label>
          <label className="flex min-h-11 items-center gap-3">
            <input type="checkbox" className="size-5 accent-primary" checked={extras}
              onChange={(e) => setExtras(e.target.checked)} />
            Add reliability trials (no hand, ordinary movements, unknown shapes, two hands, changing gestures)
          </label>
          {purpose === "evaluation" && (
            <label className="flex min-h-11 items-center gap-3">
              <input type="checkbox" required className="size-5 accent-primary" />
              The participant has given informed consent, and the study is approved
            </label>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" variant="primary" disabled={gestures === 0}>
            <Play aria-hidden /> Create session
          </Button>
          <p className="text-sm text-muted tabular-nums">
            {total} gesture trials{extras ? " plus reliability trials" : ""}.
          </p>
        </div>
      </form>
    </Panel>
  );
}

function Confirm({ send }: { send: (path: string, body?: unknown) => void }) {
  const [excluding, setExcluding] = useState(false);
  const [reason, setReason] = useState<string>(REASONS[0][0]);
  const [note, setNote] = useState("");
  const yes = useRef<HTMLButtonElement>(null);
  useEffect(() => yes.current?.focus(), []);
  return (
    <div className="grid gap-3">
      <p className="font-semibold">Did you perform it as asked?</p>
      <p className="text-sm text-muted">
        The result stays hidden until you answer. A gesture the system got wrong or missed still counts.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button ref={yes} variant="primary" onClick={() => send("/guided/confirm", { performed: true })}>
          Yes, record it
        </Button>
        <Button aria-expanded={excluding} onClick={() => setExcluding(!excluding)}>
          No, there was a procedural error
        </Button>
      </div>
      {excluding && (
        <div className="grid gap-2">
          <Select label="Documented reason" value={reason} onChange={(e) => setReason(e.target.value)}>
            {REASONS.map(([value, words]) => <option key={value} value={value}>{words}</option>)}
          </Select>
          <label className="grid gap-1 text-sm font-medium">
            Note{reason === "other" ? "" : " (optional)"}
            <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} className={INPUT} />
          </label>
          <Button disabled={reason === "other" && !note.trim()}
            onClick={() => send("/guided/confirm", { performed: false, reason, note })}>
            Exclude and repeat the trial
          </Button>
        </div>
      )}
    </div>
  );
}

function Current({ state, send, cameraOn }:
  { state: GuidedState; send: (path: string, body?: unknown) => void; cameraOn: boolean }) {
  const trial = state.trial;
  const start = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (state.phase === "ready" && !state.paused && cameraOn) start.current?.focus();
  }, [state.phase, state.index, state.paused, cameraOn]);
  if (!trial) return null;
  const left = state.remaining_s ?? 0;
  const side = trial.hand ?? "Right";
  const shown = trial.kind === "gesture" ? trial.expected.slice(0, 1) : trial.expected;
  return (
    <Panel title="Current trial" aside={
      <StatusBadge tone={state.paused ? "warning" : state.phase === "recording" ? "error" : "info"}>
        {state.paused ? "Paused" : state.phase === "recording" ? "Recording"
          : state.phase === "countdown" ? "Get ready" : state.phase === "confirm" ? "Confirm" : "Ready"}
      </StatusBadge>}>
      <div className="grid gap-3">
        <div>
          <h3 className="text-lg">
            {trial.kind === "gesture" ? `${gestureName(trial.expected[0])}, ${side.toLowerCase()} hand` : trial.title}
          </h3>
          <p className="text-sm">{trial.instruction}</p>
        </div>
        {shown.length > 0 && (
          <div className="flex justify-center gap-4 rounded-md bg-stage p-2">
            {shown.map((label, index) => (
              <HandDrawing key={`${label}-${index}`} label={label} mirrored={side === "Right"}
                className="h-44 min-w-0 flex-1" title={`Drawing of ${gestureName(label)}, ${side.toLowerCase()} hand`} />
            ))}
          </div>
        )}
        {(state.phase === "countdown" || state.phase === "recording") && (
          <div className="grid gap-1">
            <p className="text-2xl font-semibold tabular-nums">
              {state.phase === "countdown" ? `Starting in ${Math.ceil(left)}` : `Hold it: ${left.toFixed(1)} s`}
            </p>
            <progress className="h-3 w-full accent-primary" aria-label={state.phase === "countdown"
              ? "Countdown" : "Recording progress"} max={state.duration_s ?? 1} value={(state.duration_s ?? 1) - left} />
          </div>
        )}
        {state.notice && <p role="alert" className="text-sm text-warning">{state.notice}</p>}
        {state.phase === "confirm" && !state.paused ? <Confirm key={state.index} send={send} /> : (
          <div className="flex flex-wrap gap-2">
            <Button ref={start} variant="primary" disabled={state.phase !== "ready" || state.paused || !cameraOn}
              onClick={() => send("/guided/trial")}><Circle aria-hidden /> Start trial</Button>
          </div>
        )}
        {!cameraOn && <p className="text-sm text-warning">Start the camera to record a trial.</p>}
        <div className="flex flex-wrap gap-2 border-t border-line pt-3">
          {state.paused
            ? <Button onClick={() => send("/guided/resume")}><Play aria-hidden /> Resume test</Button>
            : <Button onClick={() => send("/guided/pause")}><Pause aria-hidden /> Pause test</Button>}
          <Button disabled={state.phase !== "ready" || state.paused} onClick={() => send("/guided/skip")}>
            <SkipForward aria-hidden /> Skip
          </Button>
          <ConfirmDialog title="Stop this test session?" confirmLabel="Stop session"
            description="Confirmed trials are kept. A trial in progress is not recorded."
            onConfirm={() => send("/guided/end")}
            trigger={<Button><Square aria-hidden /> Stop test</Button>} />
        </div>
      </div>
    </Panel>
  );
}

const COLUMNS: Column<LabTrial>[] = [
  { title: "#", cell: (t) => t.number, sort: (t) => t.number },
  { title: "Expected", cell: (t) => t.expected.map(gestureName).join(" + ") || t.title, sort: (t) => t.title },
  { title: "Hand", cell: (t) => t.requested_hand ?? "Any" },
  { title: "Predicted", cell: (t) => t.predicted?.split("+").map((p) =>
    p === "uncertain" ? "Uncertain" : p === "no hand" ? "No hand" : gestureName(p)).join(" + ") ?? "None" },
  { title: "Result", cell: (t) => t.status === "excluded"
    ? <StatusBadge tone="off">Excluded</StatusBadge> : <Verdict value={t.verdict} />,
  sort: (t) => t.verdict },
  { title: "Command", cell: (t) => t.commands.map((c) => c.command).join(", ") || "none" },
  { title: "Score", cell: (t) => t.score?.toFixed(2) ?? "—", sort: (t) => t.score ?? -1 },
  { title: "Stability", cell: (t) => percent(t.stability), sort: (t) => t.stability ?? -1 },
  { title: "Latency", cell: (t) => ms(t.command_latency_ms), sort: (t) => t.command_latency_ms ?? -1 },
];

export function GuidedTest() {
  const { data: state, error, set, reload } = usePolled<GuidedState>("/guided", 250);
  const session = useSession();
  const last = useRef<string>("");
  useEffect(() => {
    const phase = state?.phase ?? "";
    if (phase !== last.current) {
      last.current = phase;
      const words = SOUNDS[phase as GuidedState["phase"]];
      if (words) announce(words);
    }
  }, [state?.phase]);

  function send(path: string, body?: unknown) {
    backend.lab<GuidedState>(path, "POST", body).then(set, (failure: Error) => {
      notify(failure.message, "error");
      void reload();
    });
  }

  if (!state) {
    return error
      ? <EmptyState icon={Square} title="The test could not be loaded">{error}</EmptyState>
      : <p role="status" className="flex items-center gap-2"><LoaderCircle className="animate-spin" aria-hidden /> Loading the test…</p>;
  }
  const open = state.phase !== "none" && state.phase !== "finished";
  const done = state.results.filter((t) => t.status === "valid");
  const latest = state.results.at(-1);
  return (
    <div className="grid min-w-0 gap-4">
      <Source title="Live, guided">
        Real camera predictions, hidden while you record. Joint does not follow gestures during a session; the
        Stop gesture and button still stop a moving robot.
      </Source>
      {open && state.session ? (
        <>
          <div className="grid gap-1">
            <p className="flex flex-wrap justify-between gap-2 text-sm tabular-nums">
              <span><strong>Trial {state.index + 1} of {state.total}</strong> · {state.session.participant} · {state.session.purpose}</span>
              <span>{done.length} recorded, {state.results.length - done.length} excluded</span>
            </p>
            <progress className="h-2 w-full accent-primary" aria-label="Session progress"
              max={state.total} value={state.index} />
          </div>
          <div className="grid min-w-0 items-start gap-4 lg:grid-cols-2">
            <LiveCameraPanel />
            <Current state={state} send={send} cameraOn={session?.state === "running"} />
          </div>
        </>
      ) : (
        <>
          {state.phase === "finished" && (
            <Panel title="Session finished" aside={<StatusBadge tone="ok">Saved</StatusBadge>}>
              <p className="mb-3 text-sm">
                {done.length} valid trials. Totals, per-gesture figures and export are under Results.
              </p>
              <ButtonLink to="/practice?section=results">Open results</ButtonLink>
            </Panel>
          )}
          <Setup send={send} previous={state.phase === "finished"} />
        </>
      )}
      <div className="grid min-w-0 items-start gap-4 lg:grid-cols-2">
        <Panel title="Last confirmed trial">
          {latest ? (
            <dl className="grid grid-cols-2 gap-3">
              <div><dt className="text-sm text-muted">Expected</dt>
                <dd className="font-semibold">{latest.expected.map(gestureName).join(" + ") || latest.title}</dd></div>
              <div><dt className="text-sm text-muted">Predicted</dt>
                <dd className="font-semibold">{COLUMNS[3]?.cell(latest)}</dd></div>
              <div><dt className="text-sm text-muted">Result</dt><dd>{COLUMNS[4]?.cell(latest)}</dd></div>
              <div><dt className="text-sm text-muted">Command issued</dt>
                <dd className="font-semibold">{COLUMNS[5]?.cell(latest)}</dd></div>
            </dl>
          ) : <p className="text-sm text-muted">Nothing confirmed yet.</p>}
        </Panel>
        <Panel title="Virtual robot: Joint" aside={<StatusBadge tone={open ? "off" : "info"}>{open ? "Held still" : "Virtual"}</StatusBadge>} flush>
          <RobotStage />
        </Panel>
      </div>
      <Panel title="Session trials">
        <ResultsTable caption="Confirmed trials of this session" columns={COLUMNS} rows={state.results}
          rowKey={(t) => t.number} group={(t) => t.verdict} empty="No confirmed trials yet" />
      </Panel>
    </div>
  );
}
