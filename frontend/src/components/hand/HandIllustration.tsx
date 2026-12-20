import { handPoints, type Point } from "./handShape";

/* A solid, skin-coloured hand for guides: the same finger positions as the landmark drawing, drawn as a hand
   instead of a skeleton. A guide, not a photograph: no photographs of the gestures are part of this project. */
const FINGERS: number[][] = [[5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]];
const SKIN = "var(--color-hand-skin, #efc7a6)";
const EDGE = "var(--color-hand-edge, #7a5640)";

const path = (points: Point[]) => points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");

export function HandIllustration({ label, title, className }: { label: string; title: string; className?: string }) {
  const p = handPoints(label);
  const at = (i: number): Point => p[i] ?? [0, 0];
  const palm: Point[] = [0, 1, 5, 9, 13, 17].map(at);
  const digits = [[1, 2, 3, 4], ...FINGERS].map((chain) => chain.map(at));
  return (
    <svg viewBox="0 0 200 230" className={className} data-label={label}
      {...(title ? { role: "img", "aria-label": title } : { "aria-hidden": true })}>
      {/* outline first, then the skin on top, so the shapes read as one hand */}
      <g fill={EDGE} stroke={EDGE} strokeLinejoin="round" strokeLinecap="round">
        <path d={`${path(palm)}Z`} strokeWidth="26" />
        {digits.map((d, i) => <path key={i} d={path(d)} fill="none" strokeWidth="25" />)}
      </g>
      <g fill={SKIN} stroke={SKIN} strokeLinejoin="round" strokeLinecap="round">
        <path d={`${path(palm)}Z`} strokeWidth="22" />
        {digits.map((d, i) => <path key={i} d={path(d)} fill="none" strokeWidth="20" />)}
      </g>
    </svg>
  );
}
