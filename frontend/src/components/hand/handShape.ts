/* Builds a simple 21-point hand from which fingers are extended. These are
   hand-made placeholder drawings, not data and not derived from any photograph. */
export type Point = [number, number];
type Finger = "up" | "down";
type Thumb = "out" | "in" | "up" | "pinch" | "rest";

interface Shape {
  fingers: [Finger, Finger, Finger, Finger]; // index to little
  thumb: Thumb;
  spread?: [number, number, number, number]; // degrees from vertical
  back?: boolean;
  flip?: boolean; // pointing down
  turn?: 1 | -1; // lying on its side: 1 points right, -1 left
}

const TOGETHER: [number, number, number, number] = [-2, 0, 2, 4];
const APART: [number, number, number, number] = [-16, -5, 7, 20];
const V: [number, number, number, number] = [-15, 10, 2, 4];

export const SHAPES: Record<string, Shape> = {
  call: { fingers: ["down", "down", "down", "up"], thumb: "out", spread: [0, 0, 0, 38] },
  dislike: { fingers: ["down", "down", "down", "down"], thumb: "up", flip: true },
  fist: { fingers: ["down", "down", "down", "down"], thumb: "in" },
  four: { fingers: ["up", "up", "up", "up"], thumb: "in", spread: APART },
  like: { fingers: ["down", "down", "down", "down"], thumb: "up" },
  mute: { fingers: ["up", "down", "down", "down"], thumb: "in" },
  no_gesture: { fingers: ["up", "up", "up", "up"], thumb: "rest", flip: true },
  ok: { fingers: ["up", "up", "up", "up"], thumb: "pinch", spread: APART },
  one: { fingers: ["up", "down", "down", "down"], thumb: "in" },
  palm: { fingers: ["up", "up", "up", "up"], thumb: "out", spread: APART },
  peace: { fingers: ["up", "up", "down", "down"], thumb: "in", spread: V },
  peace_inverted: { fingers: ["up", "up", "down", "down"], thumb: "in", spread: V, back: true },
  point_left: { fingers: ["up", "down", "down", "down"], thumb: "in", turn: -1 },
  point_right: { fingers: ["up", "down", "down", "down"], thumb: "in", turn: 1 },
  rock: { fingers: ["up", "down", "down", "up"], thumb: "in", spread: [-12, 0, 0, 16] },
  stop: { fingers: ["up", "up", "up", "up"], thumb: "rest", spread: TOGETHER },
  stop_inverted: { fingers: ["up", "up", "up", "up"], thumb: "rest", spread: TOGETHER, back: true },
  three: { fingers: ["up", "up", "up", "down"], thumb: "in", spread: APART },
  three2: { fingers: ["up", "up", "down", "down"], thumb: "out", spread: V },
  two_up: { fingers: ["up", "up", "down", "down"], thumb: "in", spread: TOGETHER },
  two_up_inverted: { fingers: ["up", "up", "down", "down"], thumb: "in", spread: TOGETHER, back: true },
};

const WRIST: Point = [100, 188];
const KNUCKLES: Point[] = [[74, 116], [93, 108], [112, 111], [130, 121]];
const THUMBS: Record<Thumb, Point[]> = {
  out: [[78, 170], [58, 152], [44, 134], [32, 118]],
  in: [[78, 166], [68, 142], [82, 130], [98, 128]],
  rest: [[78, 168], [62, 146], [54, 122], [52, 102]],
  up: [[74, 160], [58, 126], [52, 88], [48, 50]],
  pinch: [[76, 168], [58, 148], [50, 126], [52, 104]],
};

/* 21 points: wrist, 4 thumb, then 4 for each of the other fingers. */
export function handPoints(label: string): Point[] {
  const shape = SHAPES[label] ?? SHAPES.no_gesture;
  if (!shape) return [];
  const fingers = shape.fingers.map((finger, i): Point[] => {
    const [x, y] = KNUCKLES[i] ?? WRIST;
    const angle = ((shape.spread?.[i] ?? 0) * Math.PI) / 180;
    const along = (length: number): Point => [x + Math.sin(angle) * length, y - Math.cos(angle) * length];
    return finger === "up"
      ? [[x, y], along(30), along(52), along(70)]
      : [[x, y], [x - 1, y - 18], [x + 2, y - 4], [x + 3, y + 10]];
  });
  if (shape.thumb === "pinch") fingers[0]?.splice(1, 3, [58, 90], [48, 94], [52, 104]);
  const points: Point[] = [WRIST, ...THUMBS[shape.thumb], ...fingers.flat()];
  const turn = shape.turn;
  if (turn) return points.map(([x, y]) => [100 - turn * (y - 115), 115 + turn * (x - 100)]);
  return points.map(([x, y]) => [shape.back ? 200 - x : x, shape.flip ? 230 - y : y]);
}
