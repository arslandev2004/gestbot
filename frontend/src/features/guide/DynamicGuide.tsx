import { ArrowLeft, Info, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { StatusBadge, type Tone } from "../../components/ui/StatusBadge";
import { backend } from "../../lib/backend/client";
import {
  CATEGORY_NAMES, MAPPING_NAMES, RELIABILITY_NAMES, VERIFICATION_NAMES, filterGestures, loadCatalogue, useCatalogue,
  type CatalogueGesture, type Category, type ReliabilityLevel,
} from "../../lib/catalogue";
import { DYNAMIC_SOURCE } from "../../lib/dynamicClasses";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore } from "../../lib/stores/stores";
import { MotionDiagram } from "./MotionDiagram";

const VERIFY_TONE: Record<string, Tone> = { verified: "ok", provisional: "info", needs_review: "warning" };
const RELIABILITY_TONE: Record<string, Tone> = { good: "ok", moderate: "warning", low: "error", experimental: "off" };

/* A looping demonstration clip with speed buttons; it plays only when pressed (no autoplay, no sound). */
function Clip({ number, title }: { number: number; title: string }) {
  const video = useRef<HTMLVideoElement>(null);
  const [rate, setRate] = useState(1);
  function speed(next: number) {
    setRate(next);
    if (video.current) video.current.playbackRate = next;
  }
  return (
    <div className="grid gap-1">
      <video ref={video} src={backend.dynamicVideoUrl(number)} controls loop muted playsInline preload="metadata"
        aria-label={`Training recording of ${title}`} className="aspect-video w-full rounded-sm border border-line bg-well" />
      <div className="flex flex-wrap items-center gap-2 text-sm" role="group" aria-label="Playback speed">
        <span className="text-muted">Speed</span>
        {[1, 0.5, 0.25].map((r) => (
          <Button key={r} aria-pressed={rate === r} onClick={() => speed(r)}>{r}×</Button>
        ))}
      </div>
    </div>
  );
}

export function GestureBadges({ gesture }: { gesture: CatalogueGesture }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      <StatusBadge tone={VERIFY_TONE[gesture.verification] ?? "off"}>{VERIFICATION_NAMES[gesture.verification]}</StatusBadge>
      <StatusBadge tone={RELIABILITY_TONE[gesture.reliability.level] ?? "off"}>{RELIABILITY_NAMES[gesture.reliability.level]}</StatusBadge>
    </div>
  );
}

/* The learn-it view of one gesture; the Model test reuses it. */
export function GestureLearn({ gesture, compact = false }: { gesture: CatalogueGesture; compact?: boolean }) {
  return (
    <div className="grid gap-3" data-testid="gesture-learn">
      <MotionDiagram motion={gesture.motion} name={gesture.name} />
      <p className="text-sm">{gesture.summary}</p>
      <ol className="grid list-decimal gap-1 pl-5 text-sm">{gesture.instructions.map((s) => <li key={s}>{s}</li>)}</ol>
      {!compact && (
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="text-xs text-muted">Starting hand position</dt><dd>{gesture.starting_position}</dd></div>
          <div><dt className="text-xs text-muted">Hand orientation</dt><dd>{gesture.orientation}</dd></div>
          <div><dt className="text-xs text-muted">What it represents</dt><dd>{gesture.robot_meaning}</dd></div>
          <div><dt className="text-xs text-muted">Robot response</dt>
            <dd data-testid="robot-state">{MAPPING_NAMES[gesture.robot.state]}{gesture.robot.action ? `: ${gesture.robot.action}` : ""}. {gesture.robot.note}</dd></div>
        </dl>
      )}
    </div>
  );
}

function Detail({ gesture, live, hasVideo, hasFrames, back }: { gesture: CatalogueGesture; live: boolean; hasVideo: boolean; hasFrames: boolean; back: () => void }) {
  const r = gesture.reliability;
  return (
    <article className="grid gap-4 rounded-lg border border-line bg-surface p-4" data-testid="gesture-detail" aria-label={`${gesture.functional_name} details`}>
      <Button onClick={back}><ArrowLeft aria-hidden /> All gestures</Button>
      <header className="grid gap-2">
        <p className="text-xs text-muted">{CATEGORY_NAMES[gesture.category]} · Class {String(gesture.class_id).padStart(2, "0")}</p>
        <h2 className="text-xl font-semibold">{gesture.functional_name}</h2>
        <p className="text-sm text-muted">Physical gesture: {gesture.name}</p>
        <GestureBadges gesture={gesture} />
        <p className="text-xs text-muted">The name is a provisional project label based on training recordings, not an official dataset name.</p>
      </header>
      <div className="grid gap-4 md:grid-cols-2">
        <GestureLearn gesture={gesture} />
        <div className="grid content-start gap-3">
          {live && hasVideo ? <Clip number={gesture.class_id} title={gesture.name} />
            : live && hasFrames ? <img src={backend.dynamicExampleUrl(gesture.class_id)} loading="lazy" width={1440} height={135}
              alt={`Six frames of a training recording of ${gesture.name}, in time order`} className="h-auto w-full rounded-sm border border-line" />
              : <p className="grid min-h-16 place-items-center rounded-sm border border-dashed border-line text-sm text-muted">{live ? "No demonstration on this computer" : "Demonstration not loaded"}</p>}
          <section aria-label="Recognition status" className="grid gap-1 text-sm">
            <h3 className="font-semibold">How well is it recognised?</h3>
            <p data-testid="reliability-text">
              In cross-validation on training data the model chose this class for {Math.round(r.cv_recall * 100)}% of its recordings, and
              {" "}{Math.round(r.cv_accepted_share * 100)}% were confident enough to be accepted. This is not live accuracy.
              {r.accepted_wrong > 0 ? ` It was accepted wrongly ${r.accepted_wrong} time${r.accepted_wrong > 1 ? "s" : ""}.` : ""}
            </p>
          </section>
          {gesture.limitations.length > 0 && (
            <section aria-label="Limitations" className="grid gap-1 text-sm">
              <h3 className="font-semibold">Limitations</h3>
              <ul className="list-disc pl-5">{gesture.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
            </section>
          )}
        </div>
      </div>
    </article>
  );
}

/* The 27 dynamic gestures, from the backend catalogue: search, filters, cards, and a detail view. */
export function DynamicGuide() {
  const live = useStore(linkStore, isLive);
  const { status, catalogue } = useCatalogue(live);
  const [available, setAvailable] = useState<number[] | null>(null);
  const [videos, setVideos] = useState<number[]>([]);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<Category | "all">("all");
  const [reliability, setReliability] = useState<ReliabilityLevel | "all">("all");
  const [open, setOpen] = useState<number | null>(null);
  useEffect(() => {
    if (!live) return;
    let current = true;
    backend.dynamicExamples().then((r) => { if (current) { setAvailable(r.available); setVideos(r.videos ?? []); } }, () => { if (current) setAvailable([]); });
    return () => { current = false; };
  }, [live]);
  const shown = useMemo(() => filterGestures(catalogue?.gestures ?? [], query, category, reliability), [catalogue, query, category, reliability]);
  const selected = catalogue?.gestures.find((g) => g.class_id === open);

  return (
    <div className="grid gap-4">
      <p className="flex gap-2 border-l-3 border-info py-1 pl-3 text-sm">
        <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
        <span>
          Learn the 27 dynamic gestures. The dataset gives its classes numbers only, so every name here is a <strong>provisional project label</strong> written
          from training recordings and still waiting for human verification. Dynamic gestures run in <strong>shadow mode</strong>: they are shown and counted, and never move the robot.
        </span>
      </p>
      <p className="text-xs text-muted">{DYNAMIC_SOURCE} The recordings show study participants and stay on this computer.</p>
      {!live && <p role="status" className="text-sm">Connect to the backend to load the gesture catalogue and demonstrations.</p>}
      {live && status === "loading" && <p role="status" className="text-sm">Loading the gesture catalogue…</p>}
      {live && status === "error" && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-sm border border-error p-3 text-sm">
          The gesture catalogue could not be loaded. <Button onClick={() => loadCatalogue(true)}>Try again</Button>
        </div>
      )}
      {selected ? (
        <Detail gesture={selected} live={live} hasVideo={videos.includes(selected.class_id)} hasFrames={!!available?.includes(selected.class_id)} back={() => setOpen(null)} />
      ) : catalogue && (
        <>
          <div className="flex flex-wrap items-end gap-3" role="search">
            <label className="grid min-w-56 flex-1 gap-1 text-sm">Search by name or class number
              <span className="relative"><Search className="pointer-events-none absolute left-2 top-2.5 size-4 text-muted" aria-hidden />
                <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="e.g. wave or 12"
                  className="w-full rounded-sm border border-line bg-surface py-2 pl-8 pr-2" /></span>
            </label>
            <label className="grid gap-1 text-sm">Category
              <select value={category} onChange={(e) => setCategory(e.target.value as Category | "all")} className="rounded-sm border border-line bg-surface px-2 py-2">
                <option value="all">All categories</option>
                {Object.entries(CATEGORY_NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
            <label className="grid gap-1 text-sm">Recognition
              <select value={reliability} onChange={(e) => setReliability(e.target.value as ReliabilityLevel | "all")} className="rounded-sm border border-line bg-surface px-2 py-2">
                <option value="all">Any</option>
                {Object.entries(RELIABILITY_NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
          </div>
          <p className="text-sm text-muted" aria-live="polite" data-testid="gesture-count">{shown.length} of {catalogue.gestures.length} gestures</p>
          {shown.length === 0 ? (
            <EmptyState icon={Search} title="No gesture matches">Try another name, a class number, or clear the filters.</EmptyState>
          ) : (
            <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,16rem),1fr))] gap-3">
              {shown.map((g) => (
                <li key={g.label} data-testid={`dynamic-guide-${g.class_id}`}>
                  <button type="button" onClick={() => setOpen(g.class_id)} aria-label={`${g.functional_name}, class ${g.class_id}`}
                    className="grid h-full w-full content-start gap-2 rounded-lg border border-line bg-surface p-3 text-left hover:border-info focus-visible:outline-2">
                    <MotionDiagram motion={g.motion} name={g.name} size="sm" />
                    <span className="flex items-baseline justify-between gap-2"><span className="text-md font-semibold">{g.functional_name}</span>
                      <span className="text-xs text-muted">Class {String(g.class_id).padStart(2, "0")}</span></span>
                    <span className="text-xs text-muted">Physical gesture: {g.name}</span>
                    <span className="text-sm text-muted">{g.summary}</span>
                    <span className="text-xs">{CATEGORY_NAMES[g.category]}</span>
                    <GestureBadges gesture={g} />
                    <span className="text-xs text-muted" data-testid="card-robot">Robot: {g.robot.state === "proposed" ? `${g.action_name ?? g.robot.action} (proposed, not enabled)` : "no action enabled"}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
