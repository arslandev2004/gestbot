/* The Gesture Library's building blocks: toolbar, cards, pager, the one-at-a-time clip player and the detail dialog.
   Every category (poses, movements, ASL, robot commands) is built from these, so they look and behave the same. */
import * as Dialog from "@radix-ui/react-dialog";
import { ChevronLeft, ChevronRight, Maximize, Pause, Play, RotateCcw, Search, VideoOff, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { HandIllustration } from "../../components/hand/HandIllustration";
import { backend } from "../../lib/backend/client";
import { cx } from "../../lib/format";
import { createStore, useStore } from "../../lib/stores/createStore";
import { testRequestStore, type TestModelKind } from "../../lib/testRequest";

export const PAGE_SIZE = 8;

/* "Practise" opens the Practice Lab with this gesture already chosen. */
export function usePractise() {
  const navigate = useNavigate();
  return (model: TestModelKind, expected: string) => {
    testRequestStore.set({ model, expected });
    navigate("/practice?section=advanced&mode=model");
  };
}

/* Which demonstration clips exist on this computer: null until known (or while offline). */
export function useClips(live: boolean): (n: number) => boolean | null {
  const [clips, setClips] = useState<number[] | null>(null);
  useEffect(() => {
    if (!live) return;
    let current = true;
    backend.dynamicExamples().then((r) => { if (current) setClips(r.videos ?? []); }, () => { if (current) setClips([]); });
    return () => { current = false; };
  }, [live]);
  return (n) => (live && clips ? clips.includes(n) : null);
}

/* ---------- paging: the page returns to 1 whenever the filters change ---------- */
export function usePaged<T>(items: readonly T[], resetKey: string) {
  const [state, setState] = useState({ page: 1, key: resetKey });
  const pages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
  const page = Math.min(state.key === resetKey ? state.page : 1, pages);
  if (state.key !== resetKey) setState({ page: 1, key: resetKey }); // the filters changed: start again from page 1
  return {
    page, pages,
    slice: items.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE),
    first: items.length ? (page - 1) * PAGE_SIZE + 1 : 0,
    last: Math.min(page * PAGE_SIZE, items.length),
    go: (next: number) => setState({ page: Math.min(Math.max(next, 1), pages), key: resetKey }),
  };
}

function pageList(page: number, pages: number): (number | "gap-a" | "gap-b")[] {
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1);
  const out: (number | "gap-a" | "gap-b")[] = [1];
  const from = Math.max(2, page - 1), to = Math.min(pages - 1, page + 1);
  if (from > 2) out.push("gap-a");
  for (let n = from; n <= to; n += 1) out.push(n);
  if (to < pages - 1) out.push("gap-b");
  out.push(pages);
  return out;
}

const PAGE_BUTTON = "grid size-9 place-items-center rounded-md border text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-40";

export function Pager({ page, pages, go }: { page: number; pages: number; go: (page: number) => void }) {
  if (pages <= 1) return null;
  return (
    <nav aria-label="Pagination" className="flex flex-wrap items-center justify-center gap-1.5">
      <button type="button" aria-label="Previous page" disabled={page === 1} onClick={() => go(page - 1)}
        className={cx(PAGE_BUTTON, "border-line bg-surface enabled:hover:border-edge enabled:hover:bg-sunken")}><ChevronLeft className="size-4" aria-hidden /></button>
      {pageList(page, pages).map((n) => typeof n === "string" ? <span key={n} aria-hidden className="px-1 text-muted">…</span> : (
        <button key={n} type="button" aria-label={`Page ${n}`} aria-current={n === page ? "page" : undefined} onClick={() => go(n)}
          className={cx(PAGE_BUTTON, n === page ? "border-primary bg-primary font-semibold text-on-primary" : "border-line bg-surface enabled:hover:border-edge enabled:hover:bg-sunken")}>{n}</button>
      ))}
      <button type="button" aria-label="Next page" disabled={page === pages} onClick={() => go(page + 1)}
        className={cx(PAGE_BUTTON, "border-line bg-surface enabled:hover:border-edge enabled:hover:bg-sunken")}><ChevronRight className="size-4" aria-hidden /></button>
    </nav>
  );
}

/* ---------- search and filters ---------- */
export function Toolbar({ query, onQuery, label, filters, value, onFilter, count, note }: {
  query: string; onQuery: (q: string) => void; label: string;
  filters: { id: string; label: string }[]; value: string; onFilter: (id: string) => void;
  count: string; note?: string;
}) {
  return (
    <div className="grid gap-2.5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2" role="search">
        <label className="relative block w-full sm:w-64">
          <span className="sr-only">{label}</span>
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
          <input type="search" value={query} onChange={(e) => onQuery(e.target.value)} placeholder={label}
            className="h-10 w-full rounded-full border border-edge bg-surface pr-3 pl-9 text-sm transition-colors placeholder:text-muted focus-visible:border-primary" />
        </label>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Category">
          {filters.map((f) => (
            <button key={f.id} type="button" aria-pressed={value === f.id} onClick={() => onFilter(f.id)}
              className={cx("h-8 rounded-full border px-3 text-sm transition-colors",
                value === f.id ? "border-primary bg-primary font-medium text-on-primary" : "border-line bg-surface text-muted hover:border-edge hover:text-text")}>
              {f.label}
            </button>
          ))}
        </div>
        <p role="status" data-testid="gesture-count" className="text-sm text-muted sm:ml-auto">{count}</p>
      </div>
      {note && <p className="text-xs text-muted">{note}</p>}
    </div>
  );
}

/* ---------- the card grid: four across on a desktop, eight per page ---------- */
export function CardGrid({ children }: { children: ReactNode }) {
  return <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">{children}</ul>;
}

export function GestureCard({ media, title, caption, onOpen, testId, actionLabel = "View details" }: {
  media: ReactNode; title: string; caption: string; onOpen: () => void; testId?: string; actionLabel?: string;
}) {
  return (
    <li data-testid={testId}
      className="flex flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-1 transition duration-200 hover:-translate-y-0.5 hover:border-edge hover:shadow-2 motion-reduce:transition-none motion-reduce:hover:translate-y-0">
      <div className="relative aspect-video overflow-hidden bg-sunken">{media}</div>
      <div className="flex flex-1 flex-col gap-1 p-3.5">
        <h3 className="truncate text-md font-semibold" title={title}>{title}</h3>
        <p className="line-clamp-2 min-h-10 text-sm leading-5 text-muted">{caption}</p>
        <button type="button" onClick={onOpen} aria-label={`${actionLabel}: ${title}`}
          className="mt-2 inline-flex h-9 items-center justify-center gap-1 rounded-md border border-line text-sm font-medium transition-colors hover:border-primary hover:text-primary">
          {actionLabel}<ChevronRight className="size-4" aria-hidden />
        </button>
      </div>
    </li>
  );
}

/* ---------- media shown on a card or in the dialog ---------- */
export function EmptyMedia({ icon: Icon = VideoOff, children }: { icon?: typeof VideoOff; children: ReactNode }) {
  return (
    <div className="absolute inset-0 grid place-content-center justify-items-center gap-1.5 px-4 text-center text-xs text-muted" data-testid="media-empty">
      <Icon className="size-6 opacity-70" aria-hidden />
      <span>{children}</span>
    </div>
  );
}

/* A drawn hand shape (there are no photographs of the poses). */
export function HandMedia({ label, title, large }: { label: string; title: string; large?: boolean }) {
  return (
    <div className="absolute inset-0 grid place-items-center bg-gradient-to-br from-tint to-sunken">
      <HandIllustration label={label} title={title} className={large ? "h-[92%] w-auto" : "h-[104%] w-auto -translate-y-1"} />
    </div>
  );
}

export function SignTile({ letter, caption }: { letter: string; caption: string }) {
  return (
    <div className="absolute inset-0 grid place-content-center justify-items-center gap-0.5 bg-gradient-to-br from-tint to-sunken" data-testid="media-empty">
      <span aria-hidden className="text-4xl font-semibold text-primary">{letter}</span>
      <span className="text-xs text-muted">{caption}</span>
    </div>
  );
}

/* A clean still from the middle of the clip. Nothing but this small image loads until the clip is played. */
export function ClipThumb({ number, title }: { number: number; title: string }) {
  return (
    <img src={backend.dynamicPosterUrl(number)} alt={`Still from the demonstration of ${title}`} loading="lazy" decoding="async"
      draggable={false} className="pointer-events-none absolute inset-0 size-full select-none object-cover" />
  );
}

/* ---------- one video at a time ---------- */
const playing = createStore<string | null>(null);
export const usePlaying = (key: string) => useStore(playing, (k) => k === key);

const BAR_BUTTON = "grid h-8 min-w-8 place-items-center rounded-md bg-white/15 px-2 text-xs font-medium text-white transition-colors hover:bg-white/30 aria-pressed:bg-white aria-pressed:text-black";

function ClipPlayer({ number, title, playKey, compact }: { number: number; title: string; playKey: string; compact?: boolean }) {
  const video = useRef<HTMLVideoElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const [rate, setRate] = useState(1);
  const [paused, setPaused] = useState(false);
  const [failed, setFailed] = useState(false);
  useEffect(() => { playing.set(playKey); return () => { if (playing.get() === playKey) playing.set(null); }; }, [playKey]);
  const toggle = () => { const v = video.current; if (!v) return; if (v.paused) void v.play?.(); else v.pause?.(); };
  const replay = () => { const v = video.current; if (!v) return; v.currentTime = 0; void v.play?.(); };
  const speed = (r: number) => { setRate(r); if (video.current) video.current.playbackRate = r; };
  const fullscreen = () => { if (document.fullscreenElement) void document.exitFullscreen(); else void box.current?.requestFullscreen?.(); };
  if (failed) return <EmptyMedia>This demonstration could not be played.</EmptyMedia>;
  return (
    <div ref={box} className="group/clip absolute inset-0 bg-black" data-testid="clip-player">
      <video ref={video} src={backend.dynamicVideoUrl(number)} autoPlay loop muted playsInline preload="auto" aria-label={`Demonstration of ${title}`}
        className="size-full cursor-pointer object-contain" onClick={toggle} onPlay={() => setPaused(false)} onPause={() => setPaused(true)}
        onLoadedMetadata={() => { if (video.current) video.current.playbackRate = rate; }} onError={() => setFailed(true)} />
      <div className={cx("absolute inset-x-0 bottom-0 flex items-center gap-1.5 bg-gradient-to-t from-black/75 to-transparent p-2 pt-6 transition-opacity",
        compact && "opacity-0 focus-within:opacity-100 group-hover/clip:opacity-100 [@media(hover:none)]:opacity-100")}>
        <button type="button" className={BAR_BUTTON} onClick={toggle} aria-label={paused ? "Play" : "Pause"}>
          {paused ? <Play className="size-4" aria-hidden /> : <Pause className="size-4" aria-hidden />}</button>
        <button type="button" className={BAR_BUTTON} onClick={replay} aria-label="Replay"><RotateCcw className="size-4" aria-hidden /></button>
        {compact ? (
          <button type="button" className={BAR_BUTTON} aria-pressed={rate !== 1} onClick={() => speed(rate === 1 ? 0.5 : 1)} aria-label="Slow motion">0.5×</button>
        ) : (
          <span className="flex gap-1" role="group" aria-label="Playback speed">
            {[1, 0.5, 0.25].map((r) => <button key={r} type="button" className={BAR_BUTTON} aria-pressed={rate === r} onClick={() => speed(r)}>{r}×</button>)}
          </span>
        )}
        <button type="button" className={cx(BAR_BUTTON, "ml-auto")} onClick={fullscreen} aria-label="Fullscreen"><Maximize className="size-4" aria-hidden /></button>
      </div>
    </div>
  );
}

/* A clip: a still with a play button until it is pressed, then the video. `ready` says whether the file exists here. */
export function ClipMedia({ number, title, ready, playKey, large }: { number: number; title: string; ready: boolean | null; playKey: string; large?: boolean }) {
  const active = usePlaying(playKey);
  if (ready === false) return <EmptyMedia>No demonstration on this computer</EmptyMedia>;
  if (ready === null) return <EmptyMedia icon={Play}>Demonstration not loaded</EmptyMedia>;
  if (active) return <ClipPlayer number={number} title={title} playKey={playKey} compact={!large} />;
  return (
    <button type="button" aria-label={`Play demonstration of ${title}`} onClick={() => playing.set(playKey)}
      className="group/play absolute inset-0 block size-full overflow-hidden">
      <ClipThumb number={number} title={title} />
      <span className="absolute inset-0 grid place-items-center bg-black/10 transition-colors group-hover/play:bg-black/25">
        <span className={cx("grid place-items-center rounded-full bg-white/90 text-black shadow-2 transition-transform group-hover/play:scale-110 motion-reduce:transition-none", large ? "size-16" : "size-12")}>
          <Play className={cx("translate-x-px fill-current", large ? "size-7" : "size-5")} aria-hidden />
        </span>
      </span>
    </button>
  );
}

/* ---------- the detail dialog ---------- */
export function DetailDialog({ open, onClose, title, subtitle, media, children, actions, more }: {
  open: boolean; onClose: () => void; title: string; subtitle: string; media: ReactNode; children?: ReactNode; actions?: ReactNode; more?: ReactNode;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={(o) => { if (!o) onClose(); }}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-400 bg-black/60 backdrop-blur-[2px]" />
        <Dialog.Content data-testid="gesture-detail" aria-describedby={undefined}
          className="fixed top-1/2 left-1/2 z-400 max-h-[92vh] w-[min(60rem,94vw)] -translate-x-1/2 -translate-y-1/2 overflow-auto rounded-lg border border-edge bg-surface shadow-2">
          <div className="grid gap-5 p-5 md:grid-cols-[1.3fr_1fr]">
            <div className="grid content-start gap-4">
              <div className="relative aspect-video overflow-hidden rounded-md bg-sunken">{media}</div>
              {more && (
                <details className="rounded-md border border-line text-sm">
                  <summary className="cursor-pointer list-none px-3 py-2 font-medium text-muted hover:text-text">More information</summary>
                  <div className="grid gap-2 border-t border-line p-3 text-muted">{more}</div>
                </details>
              )}
            </div>
            <div className="flex flex-col gap-4">
              <header className="pr-8">
                <Dialog.Title className="text-xl font-semibold">{title}</Dialog.Title>
                <p className="mt-1 text-sm text-muted">{subtitle}</p>
              </header>
              <div className="grid gap-3 text-sm">{children}</div>
              {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
            </div>
          </div>
          <Dialog.Close aria-label="Close"
            className="absolute top-3 right-3 grid size-8 place-items-center rounded-full bg-surface/90 text-text shadow-1 transition-colors hover:bg-sunken"><X className="size-4" aria-hidden /></Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function Steps({ items }: { items: readonly string[] }) {
  return <ol className="grid list-decimal gap-1 pl-5">{items.map((s) => <li key={s}>{s}</li>)}</ol>;
}
