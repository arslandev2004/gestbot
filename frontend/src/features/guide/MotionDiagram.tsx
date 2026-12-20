/* A small schematic of a movement: a start dot and an arrow showing the path. It is NOT a picture of a hand. */
const ARROW = "M0 0 L-5 -3 L-5 3 Z";

type Draw = { path: string; end: [number, number]; angle: number } | null;
const PATHS: Record<string, Draw> = {
  sweep_right: { path: "M12 32 L78 32", end: [78, 32], angle: 0 },
  sweep_left: { path: "M88 32 L22 32", end: [22, 32], angle: 180 },
  up: { path: "M50 56 L50 10", end: [50, 10], angle: -90 },
  down: { path: "M50 8 L50 54", end: [50, 54], angle: 90 },
  fold_down: { path: "M32 10 Q70 12 66 52", end: [66, 52], angle: 95 },
  rotate_right: { path: "M26 46 A26 26 0 0 1 74 28", end: [74, 28], angle: 40 },
  rotate_left: { path: "M74 46 A26 26 0 0 0 26 28", end: [26, 28], angle: 140 },
  flip: { path: "M30 52 Q24 20 62 14", end: [62, 14], angle: 10 },
  beckon: { path: "M30 54 Q28 20 56 16 Q74 16 70 34", end: [70, 34], angle: 90 },
  push: { path: "M50 52 L50 30", end: [50, 30], angle: -90 },
  tap: { path: "M50 10 L50 40", end: [50, 40], angle: 90 },
  wave: { path: "M16 34 Q30 14 44 34 T72 34 T88 34", end: [88, 34], angle: 0 },
  wiggle: { path: "M16 34 Q30 14 44 34 T72 34 T88 34", end: [88, 34], angle: 0 },
  pulse: { path: "M30 32 L42 32 M58 32 L70 32", end: [70, 32], angle: 0 },
  finger_open: { path: "M34 32 L70 32", end: [70, 32], angle: 0 },
  finger_close: { path: "M70 32 L34 32", end: [34, 32], angle: 180 },
  hold: null,
};
const START: Record<string, [number, number]> = {
  sweep_right: [12, 32], sweep_left: [88, 32], up: [50, 56], down: [50, 8], fold_down: [32, 10], rotate_right: [26, 46],
  rotate_left: [74, 46], flip: [30, 52], beckon: [30, 54], push: [50, 52], tap: [50, 10], wave: [16, 34], wiggle: [16, 34],
  pulse: [30, 32], finger_open: [34, 32], finger_close: [70, 32],
};

export function MotionDiagram({ motion, name, size = "md" }: { motion: string; name: string; size?: "sm" | "md" }) {
  const draw = PATHS[motion] ?? null, start = START[motion];
  return (
    <svg viewBox="0 0 100 64" role="img" aria-label={`Movement diagram for ${name}: ${draw ? "the dot is the start, the arrow is the direction" : "hold still"}`}
      className={size === "sm" ? "h-16 w-full" : "h-32 w-full"} data-testid="motion-diagram" data-motion={motion}>
      <rect x="1" y="1" width="98" height="62" rx="6" className="fill-well stroke-line" strokeWidth="1" />
      {draw ? (
        <>
          <path d={draw.path} fill="none" className="stroke-info" strokeWidth="2.5" strokeLinecap="round" strokeDasharray={motion === "pulse" ? "0" : undefined} />
          {motion === "pulse" && <><circle cx="30" cy="32" r="7" className="fill-none stroke-info" strokeWidth="2.5" /><circle cx="70" cy="32" r="12" className="fill-none stroke-info" strokeWidth="2.5" /></>}
          <g transform={`translate(${draw.end[0]} ${draw.end[1]}) rotate(${draw.angle})`}><path d={ARROW} className="fill-info" /></g>
          {start && <circle cx={start[0]} cy={start[1]} r="3.5" className="fill-text" />}
        </>
      ) : (
        <><circle cx="50" cy="32" r="12" className="fill-none stroke-info" strokeWidth="2.5" /><circle cx="50" cy="32" r="3.5" className="fill-text" /></>
      )}
    </svg>
  );
}
