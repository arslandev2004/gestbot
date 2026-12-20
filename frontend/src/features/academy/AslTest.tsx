/* ASL Recognition: the camera and the word the pretrained ASL model heard, front and centre.
   Sign any ASL sign, then lower your hands; the model decides the sign has ended when they drop. Words are shown one at a time,
   exactly as recognised: this is not a translation and never forms sentences. Opening this page turns ASL recognition on
   (and pauses the hand-gesture models); leaving it, or stopping the camera, turns it off. The optional word check counts
   only what you pick as the target: it is YOUR test, not a score. */
import { Check, ChevronDown, Clipboard, Eraser, ExternalLink, Hand, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { ImmersiveStage } from "../../components/immersive/ImmersiveStage";
import { Button } from "../../components/ui/Button";
import { cx } from "../../lib/format";
import { useStore } from "../../lib/stores/createStore";
import { aslStore } from "../../lib/stores/stores";
import { announce } from "../../lib/stores/ui";
import { speak } from "../imitation/speech";
import { CameraButtons, Preview, useSession, Waiting } from "../studio/Live";
import { ASL_HOWTO, aslWords, setAsl, setAslTarget } from "./asl";
import { ASL_CANDIDATES } from "./aslVocabulary";
import { aslPageOpen, useAslGuidance } from "./useAslGuidance";

type Tally = Record<string, { correct: number; wrong: number; rejected: number }>;
type Heard = { key: number; id: string; confidence: number | null; at: string; count: number; stamp: number };
const CANDIDATES = Object.keys(ASL_CANDIDATES);
const REPEAT_MS = 3000; // the same word again within this time is one entry, counted, not a new row
const FRESH_MS = 4000; // how long the newest result stays the headline
const HISTORY = 40;
const nameOf = (id: string | null | undefined) => (id ? ASL_CANDIDATES[id] ?? id.replace(/([a-z])([A-Z])/g, "$1 $2") : "");

type Moment = "off" | "starting" | "waiting" | "detecting" | "recognized" | "uncertain" | "error";
const MOMENTS: Record<Moment, { label: string; tone: string }> = {
  off: { label: "Camera off", tone: "bg-black/60 text-white" }, starting: { label: "Starting ASL", tone: "bg-black/60 text-white" },
  waiting: { label: "Waiting for a sign", tone: "bg-black/60 text-white" }, detecting: { label: "Detecting…", tone: "bg-primary text-on-primary" },
  recognized: { label: "Recognised", tone: "bg-success text-on-primary" }, uncertain: { label: "Not sure", tone: "bg-warning text-black" },
  error: { label: "ASL stopped", tone: "bg-error text-on-primary" },
};

export function AslTest({ running }: { running: boolean }) {
  const runtime = useStore(aslStore);
  const session = useSession();
  const [target, setTarget] = useState<string | null>(null); // null: free mode, any sign
  const [heard, setHeard] = useState<Heard[]>([]);
  const [fresh, setFresh] = useState(false); // the newest result is still the headline
  const [open, setOpen] = useState(true);
  const [copied, setCopied] = useState(false);
  const [tally, setTally] = useState<Tally>({});
  const targetRef = useRef<string | null>(null);
  const seen = useRef<number>(aslStore.get()?.segments ?? 0);
  const keyRef = useRef(0);

  const guidance = useAslGuidance(running);
  useEffect(() => { aslPageOpen.set(true); return () => aslPageOpen.set(false); }, []); // the camera caption then always speaks about ASL
  /* "Try again": switch the engine off and on, which starts a fresh worker. */
  const retry = () => { void setAsl(false).then(() => setAsl(true)); };

  useEffect(() => {
    if (!running) return undefined;
    void setAsl(true);
    return () => { void setAsl(false); };
  }, [running]);

  useEffect(() => aslStore.subscribe(() => {
    const now = aslStore.get();
    if (!now?.last || now.segments === seen.current) return;
    if (now.segments < seen.current) { seen.current = now.segments; return; } // counters restarted
    seen.current = now.segments;
    const { last } = now;
    const accepted = last.status === "accepted" && !!last.id;
    if (accepted) speak(nameOf(last.id));
    setFresh(true);
    if (accepted) {
      const stamp = Date.now();
      setHeard((old) => {
        const top = old[0];
        if (top && top.id === last.id && stamp - top.stamp < REPEAT_MS) return [{ ...top, count: top.count + 1, stamp, confidence: last.confidence }, ...old.slice(1)];
        return [{ key: ++keyRef.current, id: last.id as string, confidence: last.confidence, at: new Date().toLocaleTimeString(), count: 1, stamp }, ...old].slice(0, HISTORY);
      });
    }
    const wanted = targetRef.current;
    if (!wanted) return; // free mode: nothing to check against
    const outcome = last.status === "accepted" ? (last.id === wanted ? "correct" : "wrong") : "rejected";
    setTally((old) => {
      const row = old[wanted] ?? { correct: 0, wrong: 0, rejected: 0 };
      return { ...old, [wanted]: { ...row, [outcome]: row[outcome] + 1 } };
    });
  }), []);
  useEffect(() => { // the headline gives way to "waiting" a few seconds after the last result
    if (!fresh) return undefined;
    const timer = window.setTimeout(() => setFresh(false), FRESH_MS);
    return () => window.clearTimeout(timer);
  }, [fresh, runtime?.segments]);

  const pick = (id: string) => { const next = target === id ? null : id; targetRef.current = next; setTarget(next); void setAslTarget(next); };
  const word = target ? aslWords().find((w) => w.id === target) : undefined;
  const last = runtime?.last ?? null;
  const stage = guidance.stage;
  const moment: Moment = !running ? "off" : stage === "error" ? "error" : stage === "switching" || stage === "starting" ? "starting"
    : stage === "signing" || stage === "deciding" ? "detecting" : fresh && last ? (last.status === "accepted" ? "recognized" : "uncertain") : "waiting";
  /* One line, from the shared guidance: what to do right now (a reason and next step when a sign was not accepted). */
  const guide = stage === "retry" ? guidance.caption : stage === "starting" || stage === "switching" ? guidance.caption : guidance.instruction;
  const headline = moment === "recognized" ? nameOf(last?.id) : null;
  const rows = CANDIDATES.filter((id) => tally[id]);
  const sum = rows.reduce((t, id) => { const r = tally[id] as Tally[string]; return { c: t.c + r.correct, w: t.w + r.wrong, r: t.r + r.rejected }; }, { c: 0, w: 0, r: 0 });
  const copy = () => {
    const text = [...heard].reverse().map((h) => nameOf(h.id)).join(", ");
    void navigator.clipboard?.writeText(text).then(() => { setCopied(true); announce("Recognised words copied."); window.setTimeout(() => setCopied(false), 1800); }, () => undefined);
  };
  const m = MOMENTS[moment];

  return (
    <div className="grid min-w-0 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_21rem]" data-testid="asl-test">
      <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-1">
        <ImmersiveStage label="camera">
          <div className="relative grid h-[clamp(20rem,calc(100vh-15rem),44rem)] w-full place-items-center overflow-hidden bg-well text-on-well max-sm:h-80 [[data-immersive=true]_&]:h-full">
            <Waiting session={session} />
            <Preview running={running} />
            <span className={cx("absolute top-3 left-3 inline-flex items-center gap-2 rounded-full px-3 py-1 text-sm font-semibold backdrop-blur-sm transition-colors duration-300", m.tone)}
              data-testid="asl-moment" data-moment={moment}>
              <span aria-hidden className={cx("size-2 rounded-full bg-current", (moment === "detecting" || guidance.busy) && "animate-pulse")} />{m.label}
              {guidance.chip && <span className="rounded bg-black/25 px-1.5 text-xs tabular-nums" data-testid="asl-timer">{guidance.chip}</span>}
            </span>
            {/* The word, large, with room reserved so nothing jumps when it changes. */}
            <div role="status" aria-live="polite" data-testid="asl-result" className="pointer-events-none absolute inset-x-0 bottom-0 grid min-h-28 content-end gap-1 bg-gradient-to-t from-black/80 via-black/50 to-transparent px-5 pt-10 pb-4 text-white">
              {headline ? (
                <p key={runtime?.segments} className="rise-in flex flex-wrap items-baseline gap-x-4">
                  <span className="text-5xl leading-none font-semibold tracking-tight sm:text-6xl" data-testid="asl-word">{headline}</span>
                  <span className="text-lg text-white/80 tabular-nums">{Math.round((last?.confidence ?? 0) * 100)}%</span>
                  {target && <span className={cx("inline-flex items-center gap-1 text-sm font-medium", last?.id === target ? "text-success" : "text-warning")}>
                    {last?.id === target ? <><Check className="size-4" aria-hidden /> matches {nameOf(target)}</> : `not ${nameOf(target)}`}</span>}
                </p>
              ) : <p data-testid="asl-state" className="text-lg text-white/90">{guide}</p>}
              {headline && <p className="text-xs text-white/70" data-testid="asl-state">{guide}</p>}
              {guidance.hint && <p className="text-xs text-warning" data-testid="asl-hint">{guidance.hint}</p>}
              {guidance.canRetry && (
                <div className="pointer-events-auto mt-1 flex flex-wrap items-center gap-3">
                  <Button variant="primary" className="min-h-9 px-3 text-sm" onClick={retry}>Try again</Button>
                  {guidance.technical && <details className="min-w-0 text-xs text-white/70"><summary className="cursor-pointer">Technical details</summary>
                    <code className="block max-h-16 overflow-auto break-words whitespace-pre-wrap">{guidance.technical}</code></details>}
                </div>
              )}
              {last && last.top.length > 0 && moment !== "off" && <p className="truncate text-xs text-white/60">Closest: {last.top.map((t) => `${nameOf(t.id)} ${Math.round(t.confidence * 100)}%`).join(" · ")}</p>}
            </div>
            <div className="absolute top-3 right-14 [[data-immersive=true]_&]:hidden"><CameraButtons className="min-h-9 px-3 text-sm" /></div>
          </div>
        </ImmersiveStage>
      </div>

      <div className="grid min-w-0 gap-4">
        <section aria-label="Recognised words" className="overflow-hidden rounded-xl border border-line bg-surface">
          <div className="flex items-center gap-1 px-3 py-2">
            <button type="button" aria-expanded={open} aria-controls="asl-history" onClick={() => setOpen((o) => !o)}
              className="flex min-w-0 flex-1 items-center gap-2 rounded-md py-1 text-left font-semibold whitespace-nowrap hover:text-primary">
              <ChevronDown className={cx("size-4 shrink-0 text-muted transition-transform duration-200", !open && "-rotate-90")} aria-hidden />
              Recognised words <span className="rounded-full bg-sunken px-2 text-xs font-medium text-muted tabular-nums">{heard.length}</span>
            </button>
            <Button variant="quiet" className="min-h-9 min-w-9 px-2" disabled={heard.length === 0} onClick={copy} aria-label="Copy recognised words" title={copied ? "Copied" : "Copy the words"}>
              {copied ? <Check className="text-success" aria-hidden /> : <Clipboard aria-hidden />}</Button>
            <Button variant="quiet" className="min-h-9 min-w-9 px-2" disabled={heard.length === 0 && rows.length === 0} aria-label="Clear history" title="Clear the words"
              onClick={() => { setHeard([]); setTally({}); }}><Eraser aria-hidden /></Button>
          </div>
          <div id="asl-history" className={cx("grid transition-[grid-template-rows] duration-200 motion-reduce:transition-none", open ? "grid-rows-[1fr]" : "grid-rows-[0fr]")}>
            <div className="min-h-0 overflow-hidden" inert={!open}>
              <div className="border-t border-line px-3 py-2" data-testid="asl-heard">
                {heard.length === 0 ? <p className="py-3 text-sm text-muted">Words appear here as you sign them.</p> : (
                  <ol className="max-h-[min(24rem,40vh)] overflow-y-auto pr-1">
                    {heard.map((h) => (
                      <li key={h.key} className="rise-in relative flex items-baseline gap-3 border-l-2 border-line py-1.5 pl-4 before:absolute before:top-3 before:-left-[5px] before:size-2 before:rounded-full before:bg-primary">
                        <strong className="min-w-0 flex-1 truncate text-base">{nameOf(h.id)}{h.count > 1 && <span className="ml-1.5 text-xs font-medium text-muted">×{h.count}</span>}</strong>
                        {h.confidence != null && <span className="text-xs text-muted tabular-nums">{Math.round(h.confidence * 100)}%</span>}
                        <time className="text-xs text-muted tabular-nums">{h.at}</time>
                      </li>
                    ))}
                  </ol>
                )}
                <p className="mt-1 text-[11px] text-muted">Single signs, one at a time. Not a translation.</p>
              </div>
            </div>
          </div>
        </section>

        <section aria-label="Demonstrations" className="rounded-xl border border-line bg-surface p-3">
          <div className="mb-2 flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base"><Hand className="size-4 text-primary" aria-hidden /> Demonstrations</h2>
            <Link to="/library?section=asl" className="inline-flex items-center gap-1 text-xs font-medium text-primary underline">Library <ExternalLink className="size-3" aria-hidden /></Link>
          </div>
          <div role="radiogroup" aria-label="Word to check against" className="flex flex-wrap gap-1.5">
            {CANDIDATES.map((id) => (
              <button key={id} type="button" role="radio" aria-checked={target === id} onClick={() => pick(id)}
                className={cx("min-h-8 rounded-full border px-3 text-sm font-medium transition-colors", target === id ? "border-primary bg-primary text-on-primary" : "border-line hover:bg-sunken")}>
                {ASL_CANDIDATES[id]}</button>
            ))}
          </div>
          {target ? (
            <div className="mt-2 grid gap-1 text-sm">
              <p><strong>{ASL_CANDIDATES[target]}</strong>: {ASL_HOWTO[target] ?? "Open the video links to see the sign."}</p>
              {word && <p className="flex gap-3 text-xs"><a className="underline" href={word.lifeprint} target="_blank" rel="noreferrer">Lifeprint (video)</a>
                <a className="underline" href={word.savvy} target="_blank" rel="noreferrer">Signing Savvy</a></p>}
              <p className="text-xs text-muted">Sign it and the result is checked against it. Pick it again to stop checking.</p>
            </div>
          ) : <p className="mt-2 text-xs text-muted">Pick a word to see how it is signed and to check your signing against it.</p>}
          {rows.length > 0 && (
            <div className="mt-3 border-t border-line pt-2">
              <table className="w-full text-left text-xs" data-testid="asl-tally">
                <thead className="text-muted"><tr><th>Word</th><th>Correct</th><th>Wrong word</th><th>Not accepted</th></tr></thead>
                <tbody>{rows.map((id) => { const r = tally[id] as Tally[string]; return (
                  <tr key={id}><td>{ASL_CANDIDATES[id]}</td><td>{r.correct}</td><td>{r.wrong}</td><td>{r.rejected}</td></tr>); })}
                  <tr className="font-semibold"><td>All</td><td>{sum.c}</td><td>{sum.w}</td><td>{sum.r}</td></tr></tbody>
              </table>
              <Button variant="quiet" className="mt-1 min-h-8 px-2 text-xs" onClick={() => setTally({})}><Trash2 aria-hidden /> Reset check</Button>
            </div>
          )}
        </section>

        {runtime && (
          <details className="rounded-xl border border-line bg-surface px-3 py-2 text-xs text-muted">
            <summary className="cursor-pointer font-medium text-text">Technical details</summary>
            <p className="mt-1">Processing {runtime.processing_fps ?? "-"} frames/s · landmarks {runtime.extract_ms ?? "-"} ms · model {runtime.inference_ms ?? "-"} ms · acceptance threshold {runtime.threshold}.
              Accuracy of this model at a webcam is not established: the check table is your own small test.</p>
          </details>
        )}
      </div>
    </div>
  );
}
