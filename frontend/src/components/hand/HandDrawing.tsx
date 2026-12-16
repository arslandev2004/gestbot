import { handPoints, type Point } from "./handShape";

const BONES: [number, number][] = [
  [0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16], [13, 17], [0, 17], [17, 18], [18, 19], [19, 20],
];

/* Detected points, in image pixels, scaled to fill the same box. */
function fit(points: [number, number][]): Point[] {
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
  const left = Math.min(...xs), top = Math.min(...ys);
  const width = Math.max(...xs) - left, height = Math.max(...ys) - top;
  const scale = Math.min(170 / (width || 1), 200 / (height || 1));
  return points.map(([x, y]) => [100 + (x - left - width / 2) * scale, 115 + (y - top - height / 2) * scale]);
}

/* The thumb is amber, as in the design's skeleton colouring. An empty title
   marks the drawing as decoration. */
export function HandDrawing({ label, title, className, mirrored, detected }:
  { label: string; title: string; className?: string; mirrored?: boolean;
    detected?: [number, number][] }) {
  const points = detected ? fit(detected) : mirrored
    ? handPoints(label).map(([x, y]): Point => [200 - x, y]) : handPoints(label);
  const at = (i: number): Point => points[i] ?? [0, 0];
  return (
    <svg viewBox="0 0 200 230" className={className}
      {...(title ? { role: "img", "aria-label": title } : { "aria-hidden": true })}>
      {BONES.map(([a, b]) => (
        <line key={`${a}-${b}`} x1={at(a)[0]} y1={at(a)[1]} x2={at(b)[0]} y2={at(b)[1]}
          stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
      ))}
      {points.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r="5" stroke="currentColor" strokeWidth="2"
          fill={i >= 1 && i <= 4 ? "var(--color-secondary-fill)" : "var(--color-surface)"} />
      ))}
      {label === "mute" && !detected && <path d="M62 48q14-10 28 0q-14 12-28 0z" fill="none" stroke="currentColor" strokeWidth="2" />}
    </svg>
  );
}
