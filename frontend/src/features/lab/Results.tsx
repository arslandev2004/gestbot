/* Totals of the confirmed guided trials. Development and evaluation sessions
   are never added together. Nothing is shown that was not measured. */
import { ChartColumn, LoaderCircle, RefreshCw } from "lucide-react";
import { useState } from "react";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Facts } from "../../components/ui/Facts";
import { Panel } from "../../components/ui/Panel";
import { Select } from "../../components/ui/Select";
import { gestureName } from "../../lib/gestures";
import type { Controller, Summary } from "../../types/lab";
import { Bars, ExportButtons, ms, percent, Source, usePolled, Verdict } from "./shared";

const perMinute = (value: number | null) => (value === null ? "Not measured" : `${value} a minute`);

function Comparison({ summary }: { summary: Summary }) {
  const rows: [string, (c: Controller) => string | number][] = [
    ["Gesture trials giving exactly the right command", (c) => `${c.gesture_success} of ${c.gesture_trials}`],
    ["Robot command success rate", (c) => percent(c.success_rate)],
    ["False activations in no-command trials", (c) => c.false_activations],
    ["False activations per minute", (c) => perMinute(c.false_per_minute)],
  ];
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Command engine comparison">
      <table className="w-full text-left text-sm">
        <caption className="pb-2 text-left text-muted">
          The same recorded frames: every frame acted on at once, against the engine with holding, cooldown and release.
        </caption>
        <thead><tr className="border-b border-line">
          <th scope="col" className="p-2">Measure</th><th scope="col" className="p-2">Raw recognition</th>
          <th scope="col" className="p-2">Stabilised engine</th>
        </tr></thead>
        <tbody>
          {rows.map(([name, value]) => (
            <tr key={name} className="border-b border-line">
              <th scope="row" className="p-2 font-medium">{name}</th>
              <td className="p-2 tabular-nums">{value(summary.raw)}</td>
              <td className="p-2 tabular-nums">{value(summary.stabilized)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Results() {
  const [purpose, setPurpose] = useState("development");
  const { data: summary, error, reload } = usePolled<Summary>(`/results?purpose=${purpose}`, 0);
  const total = summary?.gestures;
  const excluded = Object.values(summary?.excluded ?? {}).reduce((a, b) => a + b, 0);
  return (
    <div className="grid min-w-0 gap-4">
      <Source title="Measured live results">
        Confirmed guided trials only, stored on this computer. Dataset results and simulations are not included.
      </Source>
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-56">
          <Select label="Sessions" value={purpose} onChange={(e) => setPurpose(e.target.value)}>
            <option value="development">Development</option>
            <option value="evaluation">Evaluation</option>
          </Select>
        </div>
        <Button onClick={() => void reload()}><RefreshCw aria-hidden /> Refresh</Button>
        <ExportButtons query={`data=guided&purpose=${purpose}`} name={`gestro_${purpose}_trials`}
          disabled={!summary?.sessions} />
      </div>
      {error && <p role="alert" className="text-sm text-error">{error}</p>}
      {!summary || !total ? !error && (
        <p role="status" className="flex items-center gap-2"><LoaderCircle className="animate-spin" aria-hidden /> Loading results…</p>
      ) : summary.valid_trials === 0 ? (
        <EmptyState icon={ChartColumn} title={`No ${purpose} trials yet`}>
          Run a guided test and confirm its trials. Figures appear only once they have been measured.
        </EmptyState>
      ) : (
        <>
          <Panel title="Overall">
            <Facts items={[
              ["Participants", summary.participants], ["Sessions", summary.sessions],
              ["Gesture trials", total.trials],
              ["Trial accuracy", `${percent(total.accuracy)} (${total.correct} of ${total.trials})`],
              ["Frame accuracy (frames are not independent)",
                `${percent(total.frame_accuracy)} (${total.correct_frames} of ${total.frames})`],
              ["Incorrect trials", total.incorrect],
              ["Rejected trials", `${total.rejected} (${percent(total.rejection_rate)})`],
              ["Missed detections", `${total.missed} (${percent(total.missed_rate)})`],
              ["Gesture stability", percent(summary.stability)],
              ["Frames per second", summary.fps ?? "Not measured"],
              ["Processing, median / p95", `${ms(summary.processing_ms.median)} / ${ms(summary.processing_ms.p95)}`],
              ["Gesture to command, median / p95",
                `${ms(summary.command_latency_ms.median)} / ${ms(summary.command_latency_ms.p95)}`],
              ["Excluded (documented) / interrupted", `${excluded} / ${summary.aborted}`],
              ["No-command recording", `${summary.no_command_minutes} minutes`],
            ]} />
          </Panel>
          <div className="grid min-w-0 items-start gap-4 xl:grid-cols-2">
            <Panel title="Accuracy by gesture">
              {total.trials ? (
                <Bars caption="Share of trials recognised correctly" rows={Object.entries(summary.per_gesture).map(
                  ([label, c]) => ({ name: gestureName(label), share: c.accuracy, detail: `${c.correct} of ${c.trials}` }))} />
              ) : <p className="text-sm text-muted">No gesture trials yet.</p>}
            </Panel>
            <div className="grid min-w-0 gap-4">
              <Panel title="Left and right hand">
                <Bars caption="By the hand that was asked for" rows={(["Left", "Right"] as const).map((side) => ({
                  name: side, share: summary.by_hand[side].accuracy,
                  detail: `${summary.by_hand[side].correct} of ${summary.by_hand[side].trials}` }))} />
              </Panel>
              <Panel title="Mistakes">
                {summary.confusions.length ? (
                  <ul className="list-disc pl-5 text-sm">
                    {summary.confusions.map((c) => (
                      <li key={`${c.expected}-${c.predicted}`}>
                        {gestureName(c.expected)} seen as {gestureName(c.predicted)}: {c.trials}
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-sm text-muted">No gesture was mistaken for another.</p>}
              </Panel>
            </div>
          </div>
          <Panel title="Raw against stabilised"><Comparison summary={summary} /></Panel>
          <Panel title="Reliability trials">
            {summary.reliability.length ? (
              <ul className="grid gap-2 text-sm">
                {summary.reliability.map((trial, index) => (
                  <li key={`${trial.title}-${index}`} className="flex flex-wrap items-center gap-3 border-b border-line pb-2">
                    <Verdict value={trial.passed ? "passed" : "failed"} />
                    <span className="font-medium">{trial.title}</span>
                    <span className="text-muted">
                      expected {trial.expected.join(", ") || "no command"}; issued {trial.issued.join(", ") || "none"}
                    </span>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-muted">None recorded. Tick "Add reliability trials" when creating a session.</p>}
          </Panel>
        </>
      )}
    </div>
  );
}
