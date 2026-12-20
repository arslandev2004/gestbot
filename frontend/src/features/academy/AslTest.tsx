/* ASL Test: one place to try the pretrained ASL model. Pick a word, sign it, lower your hands, and see what the model
   heard; signing any ASL sign works, choosing a word is optional (it only adds a right/wrong check). Switching to this activity turns ASL recognition on (and pauses the hand-gesture models); leaving it, or
   stopping the camera, turns it off. The tally counts only what you pick as the target: it is YOUR test, not a score. */
import { useEffect, useRef, useState } from "react";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useStore } from "../../lib/stores/createStore";
import { aslStore } from "../../lib/stores/stores";
import { speak } from "../imitation/speech";
import { ASL_HOWTO, aslWords, setAsl, setAslTarget } from "./asl";
import { ASL_CANDIDATES } from "./aslVocabulary";
import { aslPageOpen, useAslGuidance } from "./useAslGuidance";

type Tally = Record<string, { correct: number; wrong: number; rejected: number }>;
type Heard = { id: string; confidence: number | null; accepted: boolean; at: string; count: number };
const CANDIDATES = Object.keys(ASL_CANDIDATES);

export function AslTest({ running }: { running: boolean }) {
  const runtime = useStore(aslStore);
  const [target, setTarget] = useState<string | null>(null); // null: free mode, any sign
  const [heard, setHeard] = useState<Heard[]>([]);
  const [tally, setTally] = useState<Tally>({});
  const [historyOpen, setHistoryOpen] = useState(true);
  const [copied, setCopied] = useState(false);
  const targetRef = useRef<string | null>(null);
  const seen = useRef<number>(aslStore.get()?.segments ?? 0);
  const guidance = useAslGuidance(running);
  useEffect(() => { aslPageOpen.set(true); return () => aslPageOpen.set(false); }, []); // the camera caption then always speaks about ASL
  const retry = () => { void setAsl(false).then(() => setAsl(true)); }; // "Try again": a fresh worker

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
    if (last.status === "accepted" && last.id) speak(ASL_CANDIDATES[last.id] ?? last.id.replace(/([a-z])([A-Z])/g, "$1 $2"));
    const guess = last.id ?? "?";
    const accepted = last.status === "accepted";
    setHeard((old) => { // the same result again straight away is one entry with a count, so repeats cannot flood the list
      const [top, ...rest] = old;
      const at = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      if (top && top.id === guess && top.accepted === accepted) return [{ ...top, confidence: last.confidence, at, count: top.count + 1 }, ...rest];
      return [{ id: guess, confidence: last.confidence, accepted, at, count: 1 }, ...old].slice(0, 12);
    });
    const wanted = targetRef.current;
    if (!wanted) return; // free mode: nothing to check against
    const outcome = last.status === "accepted" ? (last.id === wanted ? "correct" : "wrong") : "rejected";
    setTally((old) => {
      const row = old[wanted] ?? { correct: 0, wrong: 0, rejected: 0 };
      return { ...old, [wanted]: { ...row, [outcome]: row[outcome] + 1 } };
    });
  }), []);

  const pick = (id: string) => { const next = target === id ? null : id; targetRef.current = next; setTarget(next); void setAslTarget(next); };
  const word = target ? aslWords().find((w) => w.id === target) : undefined;
  const last = runtime?.last ?? null;
  const on = runtime?.active === true;
  /* One line from the shared guidance (the same source as the camera caption): what to do right now. */
  const state = guidance.stage === "retry" || guidance.stage === "starting" || guidance.stage === "switching" ? guidance.caption : guidance.instruction;
  const copyWords = () => { // isolated words, oldest first: a list of what the model heard, not a translated sentence
    const words = heard.filter((h) => h.accepted).reverse().map((h) => ASL_CANDIDATES[h.id] ?? h.id);
    void navigator.clipboard?.writeText(words.join(", ")).then(() => { setCopied(true); window.setTimeout(() => setCopied(false), 1500); }, () => undefined);
  };
  const rows = CANDIDATES.filter((id) => tally[id]);
  const sum = rows.reduce((t, id) => { const r = tally[id] as Tally[string]; return { c: t.c + r.correct, w: t.w + r.wrong, r: t.r + r.rejected }; }, { c: 0, w: 0, r: 0 });

  return (
    <Panel title="ASL Test" aside={<StatusBadge tone={on && runtime?.state === "ready" ? "ok" : runtime?.state === "error" ? "error" : "off"}>
      {on && runtime?.state === "ready" ? "ASL recognition on" : "ASL recognition off"}</StatusBadge>}>
      <div className="grid gap-4" data-testid="asl-test">
        <ol className="grid gap-1 text-sm">
          <li><strong>1.</strong> Camera: {running ? "running" : "off. Press Start camera."}</li>
          <li><strong>2.</strong> ASL recognition switches on by itself while this tab is open. Hand-gesture recognition (poses, movements) is paused meanwhile.</li>
          <li><strong>3.</strong> Just sign any ASL word: raise your hand(s), sign it once, then <strong>lower your hands</strong>. The model decides the sign has ended when your hands drop. No word needs to be chosen.</li>
        </ol>
        <div role="status" className="grid gap-1 rounded-md bg-sunken p-2 text-sm">
          <p data-testid="asl-state">{state}{guidance.chip && <span className="ml-2 rounded bg-tint px-1.5 text-xs tabular-nums" data-testid="asl-timer">{guidance.chip}</span>}</p>
          {guidance.hint && <p className="text-xs text-warning" data-testid="asl-hint">{guidance.hint}</p>}
          {guidance.canRetry && (
            <div className="flex flex-wrap items-center gap-3"><Button variant="primary" className="min-h-9 px-3 text-sm" onClick={retry}>Try again</Button>
              {guidance.technical && <details className="min-w-0 text-xs text-muted"><summary className="cursor-pointer">Technical details</summary>
                <code className="block max-h-16 overflow-auto break-words whitespace-pre-wrap">{guidance.technical}</code></details>}</div>
          )}
        </div>

        <details className="rounded-md border border-line p-3 text-sm">
          <summary className="cursor-pointer font-semibold">Optional: check against a word{target ? ` (checking ${ASL_CANDIDATES[target]})` : ""}</summary>
          <div role="radiogroup" aria-label="Word to check against" className="mt-2 flex flex-wrap gap-2">
            {CANDIDATES.map((id) => (
              <button key={id} type="button" role="radio" aria-checked={target === id} onClick={() => pick(id)}
                className={`min-h-9 rounded-md border px-3 text-sm font-semibold ${target === id ? "border-primary bg-primary text-on-primary" : "border-line"}`}>
                {ASL_CANDIDATES[id]}</button>
            ))}
          </div>
          <p className="mt-1 text-xs text-muted">Click the chosen word again to go back to free mode.</p>
          {target && <div className="mt-2"><p><strong>{ASL_CANDIDATES[target]}</strong>: {ASL_HOWTO[target] ?? "No written description checked: open the video links."}</p>
            {word && <p className="mt-1 flex gap-3 text-xs"><a className="underline" href={word.lifeprint} target="_blank" rel="noreferrer">Lifeprint (video)</a>
              <a className="underline" href={word.savvy} target="_blank" rel="noreferrer">Signing Savvy</a></p>}</div>}
        </details>

        <div className="rounded-md border border-line p-3" aria-live="polite" data-testid="asl-result">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">What the model heard</p>
          {!last ? <p className="text-sm text-muted">Nothing yet.</p> : last.status === "accepted" ? (
            <p className="text-lg"><strong>{ASL_CANDIDATES[last.id ?? ""] ?? last.id}</strong> ({last.confidence?.toFixed(2)}){" "}
              {target && <span className={last.id === target ? "text-success" : "text-error"}>{last.id === target ? "matches the word you are checking" : `not ${ASL_CANDIDATES[target]}`}</span>}</p>
          ) : (
            <p className="text-lg">Not accepted <span className="text-sm text-muted">({last.reason === "too_short" ? "too short: sign for about a second" : last.reason === "low_confidence" ? "the model was not sure" : last.reason})</span></p>
          )}
          {last && last.top.length > 0 && <p className="text-xs text-muted">Closest: {last.top.map((t) => `${t.id} ${t.confidence.toFixed(2)}`).join(", ")} · {last.frames} frames · model {last.inference_ms ?? "-"} ms</p>}
        </div>

        {heard.length > 0 && (
          <div data-testid="asl-heard" className="rounded-md border border-line">
            <div className="flex items-center gap-1 px-3 py-1.5">
              <button type="button" aria-expanded={historyOpen} aria-controls="asl-history" onClick={() => setHistoryOpen((o) => !o)}
                className="flex min-h-9 flex-1 items-center gap-2 text-left text-sm font-semibold">
                <span aria-hidden className={`inline-block text-xs text-muted transition-transform duration-200 motion-reduce:transition-none ${historyOpen ? "rotate-90" : ""}`}>▶</span>
                Recently heard <span className="text-xs font-normal text-muted">({heard.length})</span></button>
              <Button variant="quiet" className="min-h-9 px-3 text-xs" disabled={!heard.some((h) => h.accepted)} onClick={copyWords}
                aria-label="Copy recognised words" title="Copy the accepted words, oldest first">{copied ? "Copied" : "Copy"}</Button>
              <Button variant="quiet" className="min-h-9 px-3 text-xs" onClick={() => setHeard([])} aria-label="Clear history" title="Clear the list below (your check table is kept)">Clear</Button>
            </div>
            {historyOpen && (
              <ul id="asl-history" className="grid gap-0.5 border-t border-line px-3 py-2 text-sm">
                {heard.map((h) => (
                  <li key={`${h.id}-${h.at}`} className="rise-in flex items-baseline gap-2">
                    <time className="w-20 shrink-0 text-xs tabular-nums text-muted">{h.at}</time>
                    {h.accepted ? <strong>{ASL_CANDIDATES[h.id] ?? h.id}</strong> : <span className="text-muted">not accepted (closest {h.id})</span>}
                    {h.confidence != null && <span className="text-xs text-muted">{h.confidence.toFixed(2)}</span>}
                    {h.count > 1 && <span className="rounded-full bg-sunken px-1.5 text-xs text-muted">×{h.count}</span>}
                  </li>))}
                <li className="pt-1 text-xs text-muted">Single words the model heard, one by one: not a translated sentence.</li>
              </ul>
            )}
          </div>
        )}
        <div>
          <div className="flex items-center justify-between"><p className="text-sm font-semibold">Your check so far</p>
            <Button onClick={() => { setTally({}); setHeard([]); }} disabled={rows.length === 0 && heard.length === 0}>Reset</Button></div>
          {rows.length === 0 ? <p className="text-sm text-muted">Only used if you choose a word to check against.</p> : (
            <table className="mt-1 w-full text-left text-sm" data-testid="asl-tally">
              <thead className="text-xs text-muted"><tr><th>Word</th><th>Correct</th><th>Wrong word</th><th>Not accepted</th></tr></thead>
              <tbody>{rows.map((id) => { const r = tally[id] as Tally[string]; return (
                <tr key={id}><td>{ASL_CANDIDATES[id]}</td><td>{r.correct}</td><td>{r.wrong}</td><td>{r.rejected}</td></tr>); })}
                <tr className="font-semibold"><td>All</td><td>{sum.c}</td><td>{sum.w}</td><td>{sum.r}</td></tr></tbody>
            </table>
          )}
        </div>
        {runtime && <p className="text-xs text-muted">Processing {runtime.processing_fps ?? "-"} frames/s · landmarks {runtime.extract_ms ?? "-"} ms · model {runtime.inference_ms ?? "-"} ms ·
          acceptance threshold {runtime.threshold}. Accuracy of this model at a webcam is not established: this table is your own small test.</p>}
      </div>
    </Panel>
  );
}
