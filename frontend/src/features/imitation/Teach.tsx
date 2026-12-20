/* Teach & Replay: records the gestures Gestro accepted (identifiers, order, duration) and replays them on the humanoid.
   This is a sequence recorder. It does not train or change any model, and it stores no camera footage. */
import { Circle, FolderOpen, Move, Play, Square, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useBlocker } from "react-router";
import { Button } from "../../components/ui/Button";
import { HandIllustration } from "../../components/hand/HandIllustration";
import { cx } from "../../lib/format";
import type { LiveImitation } from "./live";
import { listSaved, parse, plan, Recorder, remove, save, type Cue, type Recording, type Step } from "./sequence";
import { findEntry } from "./registry";

const seconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`;

export function Teach({ controller, running, latched, onCue, lead, floating }:
  { controller: LiveImitation; running: boolean; latched: boolean; onCue: (id: string | null | "live") => void;
    /* The page's own controls (camera, mode, mirror…), shown at the left of the toolbar. `floating` lays the whole thing over the stage. */
    lead?: ReactNode; floating?: boolean }) {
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
  const removeStep = (index: number) => {
    if (!current || recording) return;
    const next = current.steps.filter((_, i) => i !== index);
    setCurrent({ ...current, steps: next });
    setSteps(next);
    setUnsaved(true);
  };
  const openSaved = (r: Recording) => { if (!confirmLoss()) return; setUnsaved(false); setCurrent(r); setSteps(r.steps); setName(r.name); };
  const btn = "min-h-10 px-3 text-sm";
  const status = recording ? (running ? `Recording… ${shown.length} gesture${shown.length === 1 ? "" : "s"}` : "The camera stopped. Stop to keep what was captured.")
    : !running && !current ? "Start the camera to record." : note;
  return (
    <div className={cx("grid gap-2", floating && "pointer-events-none absolute inset-x-0 bottom-0 z-10 p-3")}>
      {blocker.state === "blocked" && (
        <div role="alertdialog" aria-labelledby="leave-title" className="pointer-events-auto rounded-lg border border-warning bg-surface p-4" data-testid="leave-guard">
          <h2 id="leave-title" className="font-semibold">Leave without saving?</h2>
          <p className="mt-1 text-sm text-muted">{recording ? "A recording is in progress." : "This sequence is not saved."} Leaving discards it.</p>
          <div className="mt-3 flex gap-2">
            <Button onClick={() => blocker.reset()} data-testid="leave-stay">Stay and keep it</Button>
            <Button onClick={() => blocker.proceed()} data-testid="leave-go">Leave and discard</Button>
          </div>
        </div>
      )}

      {/* The sequence, as cards you can play one by one or remove. */}
      {shown.length > 0 && (
        <ol data-testid="timeline" aria-label={current ? `Sequence: ${current.name}` : "Recorded gestures"}
          className="pointer-events-auto rise-in mx-auto flex max-w-full gap-2 overflow-x-auto rounded-2xl border border-line bg-surface/90 p-2 shadow-2 backdrop-blur-sm">
          {shown.map((step, i) => {
            const animated = !!findEntry(step.id)?.animation;
            return (
              <li key={`${step.at_ms}-${step.id}`} data-playing={playing === i || undefined}
                className={cx("group relative grid w-24 shrink-0 justify-items-center gap-0.5 rounded-xl border bg-sunken px-1.5 pt-2 pb-1.5 text-center transition-colors duration-200",
                  playing === i ? "border-primary bg-tint shadow-[0_0_0_2px_var(--color-primary)]" : "border-line")}
                title={`At ${seconds(step.at_ms)}, lasted ${seconds(step.duration_ms)}${animated ? "" : ". No humanoid animation"}`}>
                <button type="button" aria-label={`Play ${step.name}`} disabled={latched || playing !== null} onClick={() => onCue(step.id)}
                  className="grid h-12 w-full place-items-center rounded-md hover:bg-surface disabled:cursor-not-allowed">
                  {step.category === "static" ? <HandIllustration label={step.id} title="" className="h-11 w-10" /> : <Move className="size-7 text-primary" aria-hidden />}
                </button>
                <span className="w-full truncate text-[11px] font-semibold"><span className="text-muted tabular-nums">{i + 1}. </span>{step.name}</span>
                <span className="text-[10px] text-muted tabular-nums">{seconds(step.duration_ms)}{animated ? "" : " · no animation"}</span>
                <button type="button" aria-label={`Remove ${step.name}`} disabled={recording || !current} onClick={() => removeStep(i)}
                  className="absolute -top-1.5 -right-1.5 grid size-5 place-items-center rounded-full border border-line bg-surface text-muted opacity-0 transition-opacity hover:text-error focus-visible:opacity-100 group-hover:opacity-100 disabled:hidden">
                  <X className="size-3" aria-hidden />
                </button>
              </li>
            );
          })}
        </ol>
      )}

      <div role="toolbar" aria-label="Teach and replay" className="pointer-events-auto mx-auto flex max-w-full flex-wrap items-center justify-center gap-1.5 rounded-2xl border border-line bg-surface/90 p-1.5 shadow-2 backdrop-blur-sm">
        {lead}
        {lead && <span aria-hidden className="mx-0.5 h-6 w-px bg-line" />}
        {!recording
          ? <Button variant="primary" className={btn} disabled={!running || latched} onClick={start} data-testid="rec-start"><Circle className="fill-current" aria-hidden /> Record</Button>
          : <Button variant="danger" className={btn} onClick={stop} data-testid="rec-stop"><Square className="fill-current" aria-hidden /> Stop</Button>}
        {playing !== null
          ? <Button className={btn} onClick={stopReplay}><Square aria-hidden /> Stop replay</Button>
          : <Button className={btn} disabled={!current || recording || latched} onClick={() => current && replay(current)} data-testid="rec-replay"><Play aria-hidden /> Replay</Button>}
        <Button className={btn} disabled={!current && !recording && shown.length === 0} onClick={clear} data-testid="rec-clear"><Trash2 aria-hidden /> Clear</Button>
        <details className="relative">
          <summary className="grid min-h-10 cursor-pointer list-none place-items-center rounded-md border border-edge bg-surface px-3 text-sm font-medium hover:bg-sunken [&::-webkit-details-marker]:hidden">
            <span className="flex items-center gap-2"><FolderOpen className="size-5" aria-hidden /> Save{saved.length ? ` · ${saved.length}` : ""}</span>
          </summary>
          <div className="absolute right-0 bottom-full z-20 mb-2 grid w-72 max-w-[85vw] gap-3 rounded-xl border border-line bg-surface p-3 text-sm shadow-2">
            {current && !recording ? (
              <div className="flex flex-wrap items-center gap-2">
                <input aria-label="Sequence name" value={name} onChange={(e) => setName(e.target.value)} className="min-h-10 min-w-0 flex-1 rounded-md border border-line bg-bg px-3" />
                <Button className={btn} onClick={keep}>Save</Button>
                <Button className={btn} onClick={() => exportFile(current)}>Export</Button>
              </div>
            ) : <p className="text-muted">Record or open a sequence to save it.</p>}
            <label className="block text-xs text-muted">Load a sequence file
              <input type="file" accept="application/json" className="mt-1 block w-full text-sm" onChange={(e) => void importFile(e.target.files?.[0])} />
            </label>
            {saved.length > 0 && (
              <ul className="grid max-h-40 gap-1 overflow-y-auto">
                {saved.map((r) => (
                  <li key={r.created} className="flex items-center gap-2">
                    <strong className="min-w-0 flex-1 truncate">{r.name}</strong>
                    <span className="text-xs text-muted">{r.steps.length}</span>
                    <Button className="min-h-8 px-2 text-xs" onClick={() => openSaved(r)}>Open</Button>
                    <Button className="min-h-8 px-2 text-xs" aria-label={`Delete ${r.name}`} onClick={() => setSaved(remove(r.created))}>Delete</Button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </details>
      </div>
      <p role="status" data-testid="rec-note" className={cx("pointer-events-none mx-auto max-w-full truncate rounded-full bg-surface/80 px-3 py-0.5 text-xs backdrop-blur-sm", !status && "invisible")}>{status || "\u00a0"}</p>
    </div>
  );
}
