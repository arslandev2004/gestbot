/* Real inference on training or validation images. The sealed test set cannot
   be chosen, and no photograph is shown: only the detected hand points. */
import { Database, Play, Square } from "lucide-react";
import { useState } from "react";
import { HandDrawing } from "../../components/hand/HandDrawing";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Facts } from "../../components/ui/Facts";
import { Panel } from "../../components/ui/Panel";
import { Select } from "../../components/ui/Select";
import { backend } from "../../lib/backend/client";
import { GESTURES, gestureName } from "../../lib/gestures";
import { notify } from "../../lib/stores/ui";
import type { DatasetRow, DatasetState } from "../../types/lab";
import { useSession } from "../studio/Live";
import { ExportButtons, ms, percent, ResultsTable, Source, usePolled, Verdict, type Column } from "./shared";

export function DatasetTest() {
  const { data: state, error, set } = usePolled<DatasetState>("/dataset", 700);
  const cameraOn = (useSession()?.state ?? "off") !== "off";
  const [partition, setPartition] = useState("validation");
  const [gesture, setGesture] = useState("");
  const [count, setCount] = useState(2);
  const [seed, setSeed] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);
  const running = state?.status === "running";
  const rows = state?.rows ?? [];
  const row = rows.find((r) => r.sample === selected) ?? rows.at(-1);
  const summary = state?.summary;

  function send(path: string, body?: unknown) {
    backend.lab<DatasetState>(path, "POST", body).then(set, (f: Error) => notify(f.message, "error"));
  }

  const columns: Column<DatasetRow>[] = [
    { title: "Sample", sort: (r) => r.sample, cell: (r) => (
      <button type="button" className="min-h-6 min-w-6 text-primary underline" onClick={() => setSelected(r.sample)}
        aria-label={`Show sample ${r.sample}`}>{r.sample}</button>) },
    { title: "Expected", cell: (r) => gestureName(r.expected), sort: (r) => r.expected },
    { title: "Predicted", cell: (r) => gestureName(r.predicted), sort: (r) => r.predicted ?? "" },
    { title: "Score", cell: (r) => r.score?.toFixed(2) ?? "—", sort: (r) => r.score ?? -1 },
    { title: "Hand", cell: (r) => r.handedness ?? "—" },
    { title: "Outcome", cell: (r) => <Verdict value={r.outcome} />, sort: (r) => r.outcome },
  ];

  return (
    <div className="grid min-w-0 gap-4">
      <Source title="Dataset results, not live">
        The images are processed now by hand detection and the E8 model. These figures say nothing about your camera.
        Training images were learned by the model, so their results are optimistic. The test set stays sealed.
      </Source>
      <Panel title="Choose images">
        <form className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" onSubmit={(e) => {
          e.preventDefault();
          setSelected(null);
          send("/dataset/run", { partition, gestures: gesture ? [gesture] : [], per_gesture: count, seed });
        }}>
          <Select label="Images from" value={partition} onChange={(e) => setPartition(e.target.value)}>
            <option value="validation">Validation (not used in training)</option>
            <option value="train">Training (seen by the model)</option>
          </Select>
          <Select label="Gesture" value={gesture} onChange={(e) => setGesture(e.target.value)}>
            <option value="">All 18 gestures</option>
            {GESTURES.map((g) => <option key={g.label} value={g.label}>{g.name}</option>)}
          </Select>
          <Select label="Images per gesture" value={count} onChange={(e) => setCount(Number(e.target.value))}>
            {[1, 2, 5, 10].map((n) => <option key={n}>{n}</option>)}
          </Select>
          <label className="grid content-start gap-1 text-sm font-medium">
            Selection number (same number, same images)
            <input type="number" min={0} max={1000000} value={seed} onChange={(e) => setSeed(Number(e.target.value))}
              className="min-h-11 w-full rounded-sm border border-edge bg-surface px-3" />
          </label>
          <div className="flex flex-wrap gap-2 sm:col-span-2 xl:col-span-4">
            <Button type="submit" variant="primary" loading={running} disabled={cameraOn}>
              <Play aria-hidden /> Run on these images
            </Button>
            <Button disabled={!running} onClick={() => send("/dataset/stop")}><Square aria-hidden /> Stop</Button>
          </div>
        </form>
        {cameraOn && <p className="mt-2 text-sm text-warning">Stop the camera first: both use the same sandbox.</p>}
        {running && (
          <div className="mt-3 grid gap-1">
            <p className="text-sm" role="status">
              {state.total ? `Processed ${state.done} of ${state.total}` : "Starting the secure sandbox…"}
            </p>
            <progress className="h-2 w-full accent-primary" aria-label="Dataset progress"
              max={state.total || 1} value={state.done} />
          </div>
        )}
        {(state?.error || error) && <p role="alert" className="mt-3 text-sm text-error">{state?.error ?? error}</p>}
      </Panel>
      {summary && row ? (
        <>
          <div className="grid min-w-0 items-start gap-4 lg:grid-cols-2">
            <Panel title={`Sample ${row.sample}`} aside={<Verdict value={row.outcome} />}>
              {row.points ? (
                <div className="rounded-md bg-stage p-2">
                  <HandDrawing label={row.expected} detected={row.points} className="h-56 w-full"
                    title={`Detected hand points of sample ${row.sample}`} />
                </div>
              ) : <p className="text-sm text-muted">No hand was matched in this image.</p>}
              <dl className="mt-3 grid grid-cols-2 gap-2">
                <div><dt className="text-sm text-muted">Expected</dt><dd className="font-semibold">{gestureName(row.expected)}</dd></div>
                <div><dt className="text-sm text-muted">Predicted</dt><dd className="font-semibold">{gestureName(row.predicted)}</dd></div>
              </dl>
            </Panel>
            <Panel title={`Summary: ${state?.partition === "train" ? "training" : "validation"} images`}>
              <Facts items={[
                ["Images", summary.samples],
                ["Correct, of all images", percent(summary.accuracy)],
                ["Correct, where a hand was found", percent(summary.accuracy_when_detected)],
                ["Incorrect", summary.incorrect], ["Rejected", summary.rejected], ["Missed", summary.missed],
                ["Detection time, median", ms(summary.detection_ms.median)],
                ["Detection time, p95", ms(summary.detection_ms.p95)],
              ]} />
              <div className="mt-3">
                <ExportButtons query="data=dataset" name={`gestro_dataset_${state?.partition}`} disabled={running} />
              </div>
            </Panel>
          </div>
          <Panel title="Results">
            <ResultsTable caption="Dataset results" columns={columns} rows={rows} rowKey={(r) => r.sample}
              group={(r) => r.outcome} empty="No results" />
          </Panel>
        </>
      ) : !running && (
        <EmptyState icon={Database} title="No dataset results yet">
          Choose images and run them. This needs the prepared HaGRID sample on this computer.
        </EmptyState>
      )}
    </div>
  );
}
