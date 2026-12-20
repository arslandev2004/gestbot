/* Gesture Academy: browse gestures, see how each is done, try it in front of the camera and see whether the model
   recognised it. "Recognised" is a yes/no from the model owning that gesture. The model's confidence is shown on the
   live page as the model's own score, never as a grade of the user's gesture. */
import { useState } from "react";
import { Link } from "react-router";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import { clear, completed, totals, type Book } from "./attempts";
import { aslWords } from "./asl";
import { DIRECTION_NOTE, howTo } from "../imitation/guide";
import { findAsl, REGISTRY, type Entry } from "../imitation/registry";
import { WINDOW_MS, type Attempt } from "./usePractice";

export type Kind = "static" | "dynamic" | "asl";

export function PracticePanel({ target, attempt, running, latched, onStart, onClear }:
  { target: Entry | null; attempt: Attempt; running: boolean; latched: boolean; onStart: () => void; onClear: () => void }) {
  if (!target) {
    return <Panel title="Practice"><p className="text-sm text-muted">Choose a gesture below and press <strong>Practise</strong>. Then do it in front of the camera.</p></Panel>;
  }
  const seconds = (target.source === "dynamic" ? WINDOW_MS.dynamic : WINDOW_MS.static) / 1000;
  return (
    <Panel title="Practice" aside={<Button onClick={onClear}>Close</Button>}>
      <div className="grid gap-3" data-testid="practice-panel">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">{target.source === "dynamic" ? "Movement" : "Static pose"}</p>
          <h3 className="text-lg font-semibold">{target.name}</h3>
          <p className="text-sm">{howTo(target)}</p>
          {target.fidelity !== "modelled" && target.note && <p className="mt-1 text-xs text-muted">{target.note}</p>}
        </div>
        <Button variant="primary" disabled={!running || latched || attempt.state === "running"} onClick={onStart} data-testid="attempt-start">
          {attempt.state === "running" ? "Listening…" : `Start an attempt (${seconds} s)`}
        </Button>
        {!running && <p className="text-sm text-warning" role="status">Start the camera first.</p>}
        <div role="status" aria-live="polite" data-testid="attempt-result" className="text-sm">
          {attempt.state === "running" && <p>Do the gesture now. It counts as soon as the model recognises it.</p>}
          {attempt.state === "recognised" && <p className="font-semibold text-success">Recognised: the model identified {target.name}. This attempt is saved.</p>}
          {attempt.state === "missed" && (
            <p>Not recognised this time. {attempt.saw ? `The model saw something else. ` : "The model did not see a clear gesture. "}
              {attempt.advice ?? "Check the instructions, keep your whole hand in view and try again."}</p>
          )}
        </div>
      </div>
    </Panel>
  );
}

export function Browser({ book, target, onPreview, onPractice, latched, previewId, onClearBook }:
  { book: Book; target: Entry | null; onPreview: (e: Entry) => void; onPractice: (e: Entry) => void; latched: boolean;
    previewId: string | null; onClearBook: () => void }) {
  const [kind, setKind] = useState<Kind>("static");
  const [query, setQuery] = useState("");
  const sum = totals(book);
  const entries = REGISTRY.filter((e) => (kind === "dynamic" ? e.source === "dynamic" : e.source !== "dynamic"));
  const q = query.trim().toLowerCase();
  const shown = entries.filter((e) => !q || e.name.toLowerCase().includes(q) || e.id.includes(q));
  const asl = aslWords().filter((w) => !q || w.name.toLowerCase().includes(q) || w.id.toLowerCase().includes(q));

  return (
    <Panel title="Gesture Academy" aside={<span className="text-xs text-muted" data-testid="progress">
      {sum.attempts} attempts · {sum.recognised} recognised · {sum.completed} gestures completed (3 recognitions)</span>}>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <div role="tablist" aria-label="Gesture type" className="flex gap-2">
          {([["static", "Static poses"], ["dynamic", "Movements"], ["asl", "ASL signs"]] as const).map(([id, label]) => (
            <button key={id} type="button" role="tab" aria-selected={kind === id} onClick={() => setKind(id)}
              className={`min-h-11 rounded-md px-3 text-sm font-semibold ${kind === id ? "bg-primary text-on-primary" : "border border-line text-muted"}`}>{label}</button>
          ))}
        </div>
        <input type="search" aria-label="Search gestures" placeholder="Search" value={query} onChange={(e) => setQuery(e.target.value)}
          className="min-h-11 min-w-40 flex-1 rounded-md border border-line bg-bg px-3" />
        {sum.attempts > 0 && <Button onClick={onClearBook}>Reset progress</Button>}
      </div>

      {kind === "dynamic" && <p className="mb-3 text-xs text-muted">27 classes. Names are provisional: the dataset publishes class numbers only. {DIRECTION_NOTE}</p>}

      {kind !== "asl" ? (
        shown.length === 0 ? <p className="text-sm text-muted">No gesture matches.</p> : (
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" data-testid="previews">
            {shown.map((e) => {
              const tally = book[e.id];
              const ready = !!e.animation;
              return (
                <li key={e.id} className={`flex flex-col gap-2 rounded-lg border p-3 ${target?.id === e.id ? "border-primary" : "border-line"} ${ready ? "" : "opacity-60"}`}>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-sm font-semibold">{e.source === "dynamic" ? `${e.id.slice(6)} · ` : ""}{e.name}</h3>
                    {completed(tally) && <span className="rounded bg-tint px-1.5 text-xs font-semibold">completed</span>}
                    {e.fidelity === "approximate" && <span className="rounded bg-sunken px-1.5 text-xs text-muted" title={e.note}>approx.</span>}
                    {!ready && <span className="rounded bg-sunken px-1.5 text-xs text-muted">no animation</span>}
                  </div>
                  <p className="grow text-xs text-muted">{howTo(e)}</p>
                  {tally && <p className="text-xs">Practised {tally.attempts}× · recognised {tally.recognised}×</p>}
                  <div className="flex gap-2">
                    <Button data-testid={`preview-${e.id}`} disabled={!ready || latched} aria-pressed={previewId === e.id} onClick={() => onPreview(e)}>Show me</Button>
                    {e.source !== "pointing" && <Button data-testid={`practice-${e.id}`} variant={target?.id === e.id ? "primary" : undefined} disabled={!ready || latched} onClick={() => onPractice(e)}>Practise</Button>}
                  </div>
                </li>
              );
            })}
          </ul>
        )
      ) : (
        <div className="grid gap-3" data-testid="asl-tab">
          <AslContext />
          <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {asl.slice(0, q ? 250 : 60).map((w) => (
              <li key={w.id} className="flex flex-col gap-1 rounded-lg border border-line p-3 text-sm">
                <div className="flex items-center justify-between gap-2"><strong>{w.name}</strong>
                  {w.candidate && <span className="rounded bg-tint px-1.5 text-xs font-semibold">first test set</span>}</div>
                <p className="text-xs text-muted">{findAsl(w.id) ? "Humanoid shows a partial, text-based version" : "In the model vocabulary · reference links only"}</p>
                {findAsl(w.id) && <Button data-testid={`preview-${w.id}`} disabled={latched} aria-pressed={previewId === w.id} onClick={() => onPreview(findAsl(w.id) as Entry)}>Show me</Button>}
                <p className="flex gap-3 text-xs"><a className="underline" href={w.lifeprint} target="_blank" rel="noreferrer">Lifeprint</a>
                  <a className="underline" href={w.savvy} target="_blank" rel="noreferrer">Signing Savvy</a></p>
              </li>
            ))}
          </ul>
          {!q && <p className="text-xs text-muted">Showing 60 of 250. Search to find any sign.</p>}
        </div>
      )}
    </Panel>
  );
}

export const resetBook = (): Book => clear();


/* The ASL test lives in its own activity so that nothing here is mistaken for a hand-gesture test. */
function AslContext() {
  return (
    <div className="rounded-md border border-line bg-sunken p-3 text-sm" data-testid="asl-context">
      <p>Gesture Academy's static poses and movements are recognised by Gestro's own models. <strong>ASL words are recognised by a separate
        pretrained model</strong>, tested in its own activity.</p>
      <p className="mt-2"><Link className="font-semibold underline" to="/studio/signs">Open ASL Test</Link> to switch ASL recognition on and try the signs.
        This list is the model's vocabulary with reference links.</p>
    </div>
  );
}
