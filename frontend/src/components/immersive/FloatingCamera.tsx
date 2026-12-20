/* The small camera window in immersive mode: drag it anywhere, make it bigger or smaller, or send it to a corner.
   Its place and size are remembered. The buttons do everything the mouse does, so it works from the keyboard too. */
import { CornerDownRight, Minus, Move, Plus } from "lucide-react";
import { useRef, useState, type ReactNode, type RefObject } from "react";
import { cx } from "../../lib/format";

type Corner = "br" | "bl" | "tl" | "tr";
interface Place { corner: Corner; pos: { x: number; y: number } | null; width: number }
const KEY = "gestro.immersive.camera";
const CORNERS: Corner[] = ["br", "bl", "tl", "tr"];
const MIN = 160, STEP = 56, MARGIN = 16;
const DEFAULT: Place = { corner: "br", pos: null, width: 280 };

function load(): Place {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? "null") as Partial<Place> | null;
    if (!v) return DEFAULT;
    return { corner: CORNERS.find((c) => c === v.corner) ?? "br", width: Math.min(640, Math.max(MIN, Number(v.width) || 280)),
      pos: v.pos && Number.isFinite(v.pos.x) && Number.isFinite(v.pos.y) ? { x: v.pos.x, y: v.pos.y } : null };
  } catch { return DEFAULT; }
}

export function FloatingCamera({ children, boundary, awake }: { children: ReactNode; boundary: RefObject<HTMLElement | null>; awake: boolean }) {
  const box = useRef<HTMLDivElement>(null);
  const [place, setPlace] = useState(load);
  const save = (next: Place) => { setPlace(next); try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage can be blocked */ } };
  const limit = () => { const b = boundary.current?.getBoundingClientRect(); return { w: b?.width || window.innerWidth, h: b?.height || window.innerHeight }; };
  const width = Math.min(place.width, limit().w * 0.6);

  /* Drag: the window follows the pointer and stays inside the screen. */
  const drag = (event: React.PointerEvent) => {
    const el = box.current;
    if (!el || (event.target as HTMLElement).closest("button")) return;
    const start = { x: event.clientX, y: event.clientY, left: el.offsetLeft, top: el.offsetTop };
    const { w, h } = limit();
    let latest = place;
    const move = (e: PointerEvent) => {
      const x = Math.min(Math.max(0, start.left + e.clientX - start.x), w - el.offsetWidth);
      const y = Math.min(Math.max(0, start.top + e.clientY - start.y), h - el.offsetHeight);
      latest = { ...place, pos: { x, y } };
      el.style.left = `${x}px`; el.style.top = `${y}px`; el.style.right = "auto"; el.style.bottom = "auto";
    };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); save(latest); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  /* Resize from the inner corner: dragging towards the middle of the screen makes it bigger. */
  const resize = (event: React.PointerEvent) => {
    event.stopPropagation();
    const el = box.current;
    if (!el) return;
    const sign = place.corner === "br" || place.corner === "tr" ? -1 : 1;
    const from = { x: event.clientX, width: el.offsetWidth };
    let next = place.width;
    const move = (e: PointerEvent) => { next = Math.min(Math.min(640, limit().w * 0.6), Math.max(MIN, from.width + sign * (e.clientX - from.x))); el.style.width = `${next}px`; };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); save({ ...place, width: next }); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  const anchored = place.pos === null;
  const style: React.CSSProperties = anchored
    ? { width, [place.corner.includes("b") ? "bottom" : "top"]: MARGIN, [place.corner.includes("r") ? "right" : "left"]: MARGIN }
    : { width, left: Math.min(place.pos?.x ?? 0, Math.max(0, limit().w - width)), top: place.pos?.y ?? 0 };
  const chrome = cx("transition-opacity duration-300", !awake && "opacity-0 focus-within:opacity-100");
  const btn = "grid size-7 place-items-center rounded bg-black/55 text-white hover:bg-black/80";
  return (
    <div ref={box} style={style} data-testid="floating-camera" role="group" aria-label="Camera preview"
      className="pointer-events-auto absolute overflow-hidden rounded-lg border border-white/25 bg-well shadow-2">
      <div className="relative cursor-grab touch-none active:cursor-grabbing" onPointerDown={drag}>
        {children}
        <div className={cx("absolute inset-x-0 top-0 flex items-center justify-between gap-1 bg-gradient-to-b from-black/60 to-transparent p-1.5", chrome)}>
          <span className="inline-flex items-center gap-1 text-xs text-white/90"><Move className="size-3.5" aria-hidden /> Camera</span>
          <span className="flex gap-1">
            <button type="button" className={btn} aria-label="Smaller camera" onClick={() => save({ ...place, width: Math.max(MIN, place.width - STEP) })}><Minus className="size-4" aria-hidden /></button>
            <button type="button" className={btn} aria-label="Larger camera" onClick={() => save({ ...place, width: Math.min(640, place.width + STEP) })}><Plus className="size-4" aria-hidden /></button>
            <button type="button" className={btn} aria-label="Move camera to the next corner"
              onClick={() => save({ ...place, pos: null, corner: CORNERS[(CORNERS.indexOf(place.corner) + 1) % CORNERS.length] ?? "br" })}><CornerDownRight className="size-4" aria-hidden /></button>
          </span>
        </div>
        <span aria-hidden onPointerDown={resize}
          className={cx("absolute size-5 cursor-nwse-resize rounded-sm border-white/80", chrome,
            place.corner === "br" ? "top-0 left-0 border-t-2 border-l-2" : place.corner === "bl" ? "top-0 right-0 border-t-2 border-r-2"
              : place.corner === "tr" ? "bottom-0 left-0 border-b-2 border-l-2" : "right-0 bottom-0 border-r-2 border-b-2")} />
      </div>
    </div>
  );
}
