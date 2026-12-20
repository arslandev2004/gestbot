/* Teach & Replay: records the gestures Gestro accepted (identifiers, order, duration) and replays them on the humanoid.
   This is a sequence recorder. It does not train or change any model, and it stores no camera footage. */
import { useCallback, useEffect, useRef, useState } from "react";
import { useBlocker } from "react-router";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import type { LiveImitation } from "./live";
import { listSaved, parse, plan, Recorder, remove, save, type Cue, type Recording, type Step } from "./sequence";
import { findEntry } from "./registry";

const seconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`;

export function Teach({ controller, running, latched, onCue }:
  { controller: LiveImitation; running: boolean; latched: boolean; onCue: (id: string | null | "live") => void }) {
  const recorder = useRef(new Recorder());
  const [recording, setRecording] = useState(false);
  const [steps, setSteps] = useState<readonly Step[]>([]);
  const [current, setCurrent] = useState<Recording | null>(null);
  const [saved, setSaved] = useState<Recording[]>(listSaved);
  const [name, setName] = useState("My sequence");
  const [playing, setPlaying] = useState<number | null>(null); // index of the cue being shown
  const [note, setNote] = useState("");
  const [unsaved, setUnsaved] = useState(false);
  const dirty = recording || unsaved;
  const blocker = useBlocker(dirty);
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const confirmLoss = () => !unsaved || window.confirm("This sequence is not saved. Discard it?");
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  useEffect(() => controller.subscribe((shown, now) => {
    recorder.current.change(shown, now);
    setSteps([...recorder.current.timeline]);
  }), [controller]);

  const stopReplay = useCallback(() => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
    setPlaying(null);
    onCue("live");
  }, [onCue]);
  const [seenLatch, setSeenLatch] = useState(latched);
  if (latched !== seenLatch) { setSeenLatch(latched); if (latched) setPlaying(null); } // STOP ends the replay display
  useEffect(() => {
    if (!latched) return;
    timers.current.forEach(clearTimeout); // STOP cancels every pending cue
    timers.current = [];
    onCue("live");
  }, [latched, onCue]);
  useEffect(() => () => { timers.current.forEach(clearTimeout); }, []);

  const start = () => { if (!confirmLoss()) return; setUnsaved(false); recorder.current.start(performance.now()); setCurrent(null); setSteps([]); setRecording(true); setNote(""); };
  const stop = () => {
    const rec = recorder.current.stop(performance.now(), name);
    setRecording(false);
    setCurrent(rec);
    setUnsaved(rec.steps.length > 0);
    setSteps(rec.steps);
    setNote(rec.steps.length ? "" : "Nothing was recorded. Show gestures to the camera while recording.");
  };
  const replay = (rec: Recording) => {
    stopReplay();
    const { cues, skipped } = plan(rec);
    if (!cues.length) { setNote("None of these gestures has a humanoid animation, so there is nothing to replay."); return; }
    setNote(skipped.length ? `Skipped, no animation: ${skipped.map((s) => s.name).join(", ")}.` : "");
    cues.forEach((cue: Cue, i) => {
      timers.current.push(setTimeout(() => { setPlaying(i); onCue(cue.id); }, cue.at));
    });
    const end = cues.at(-1);
    timers.current.push(setTimeout(() => { setPlaying(null); onCue("live"); }, (end?.at ?? 0) + (end?.hold ?? 0) + 300));
  };
  const keep = () => { if (current) { const named = { ...current, name: name.trim() || current.name }; setCurrent(named); setSaved(save(named)); setUnsaved(false); setNote("Saved on this computer."); } };
  const exportFile = (rec: Recording) => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(rec, null, 2)], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `${rec.name.replace(/\W+/g, "_")}.json` });
    a.click();
    URL.revokeObjectURL(url);
  };
  const importFile = async (file: File | undefined) => {
    if (!confirmLoss()) return;
    const rec = file ? parse(await file.text()) : null;
    if (!rec) { setNote("That file is not a Gestro sequence."); return; }
    setCurrent(rec); setUnsaved(false); setSteps(rec.steps); setName(rec.name); setNote("Loaded. Press Replay.");
  };
  const clear = () => { if (!confirmLoss()) return; setUnsaved(false); stopReplay(); recorder.current.stop(performance.now()); setRecording(false); setCurrent(null); setSteps([]); setNote(""); };

  const shown = current?.steps ?? steps;
  return (
    <div className="grid gap-4">
      {blocker.state === "blocked" && (
        <div role="alertdialog" aria-labelledby="leave-title" className="rounded-lg border border-warning bg-surface p-4" data-testid="leave-guard">
          <h2 id="leave-title" className="font-semibold">Leave without saving?</h2>
          <p className="mt-1 text-sm text-muted">{recording ? "A recording is in progress." : "This sequence is not saved."} Leaving discards it.</p>
          <div className="mt-3 flex gap-2">
            <Button onClick={() => blocker.reset()} data-testid="leave-stay">Stay and keep it</Button>
            <Button onClick={() => blocker.proceed()} data-testid="leave-go">Leave and discard</Button>
          </div>
        </div>
      )}
      <Panel title="Teach & Replay">
        <p className="mb-3 text-sm text-muted">Stores recognised gesture events only: no footage, no new model weights.</p>
        <div className="flex flex-wrap gap-2">
          {!recording ? <Button variant="primary" disabled={!running || latched} onClick={start} data-testid="rec-start">Start recording</Button>
            : <Button variant="primary" onClick={stop} data-testid="rec-stop">Stop recording</Button>}
          <Button disabled={!current || recording || playing !== null || latched} onClick={() => current && replay(current)} data-testid="rec-replay">Replay</Button>
          {playing !== null && <Button onClick={stopReplay}>Stop replay</Button>}
          <Button disabled={!current && !recording && shown.length === 0} onClick={clear} data-testid="rec-clear">Clear</Button>
        </div>
        {!running && <p className="mt-2 text-sm text-warning" role="status">Start the camera to record. Saved sequences can still be replayed.</p>}
        {recording && <p className="mt-2 text-sm" role="status">Recording… {shown.length} gesture{shown.length === 1 ? "" : "s"} so far.</p>}
        {recording && !running && <p className="mt-2 text-sm text-warning" role="status">The camera stopped. Stop the recording to keep what was captured.</p>}
        {note && <p className="mt-2 text-sm" role="status" data-testid="rec-note">{note}</p>}
      </Panel>

      <Panel title={`Timeline${current ? `: ${current.name}` : ""}`}>
        {shown.length === 0 ? <p className="text-sm text-muted">No gestures yet.</p> : (
          <ol className="grid gap-2" data-testid="timeline">
            {shown.map((s, i) => {
              const animated = !!findEntry(s.id)?.animation;
              return (
                <li key={`${s.at_ms}-${s.id}`} className="flex flex-wrap items-center gap-3 rounded-md border border-line px-3 py-2 text-sm">
                  <span className="w-7 text-muted tabular-nums">{i + 1}</span>
                  <strong className="min-w-0 flex-1">{s.name}</strong>
                  <span className="text-muted">{s.category === "static" ? "pose" : "movement"} · at {seconds(s.at_ms)} · lasted {seconds(s.duration_ms)}</span>
                  {!animated && <span className="rounded bg-sunken px-1.5 text-xs text-muted">no animation</span>}
                </li>
              );
            })}
          </ol>
        )}
        {current && !recording && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <input aria-label="Sequence name" value={name} onChange={(e) => setName(e.target.value)} className="min-h-11 rounded-md border border-line bg-bg px-3" />
            <Button onClick={keep}>Save</Button>
            <Button onClick={() => exportFile(current)}>Export file</Button>
          </div>
        )}
        <label className="mt-3 block text-sm">Load a sequence file{" "}
          <input type="file" accept="application/json" onChange={(e) => void importFile(e.target.files?.[0])} />
        </label>
      </Panel>

      {saved.length > 0 && (
        <Panel title={`Saved on this computer (${saved.length})`}>
          <ul className="grid gap-2">
            {saved.map((r) => (
              <li key={r.created} className="flex flex-wrap items-center gap-2 text-sm">
                <strong className="min-w-0 flex-1">{r.name}</strong>
                <span className="text-muted">{r.steps.length} gestures</span>
                <Button onClick={() => { if (!confirmLoss()) return; setUnsaved(false); setCurrent(r); setSteps(r.steps); setName(r.name); }}>Open</Button>
                <Button onClick={() => setSaved(remove(r.created))}>Delete</Button>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  );
}
