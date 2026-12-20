/* Humanoid animations for ASL words. The rig has ONE articulated hand and arm, no second hand, no face, no mouth and
   no posture, so every entry here is at best a partial picture of the sign, and is labelled that way.
   What each one is based on is ONLY the written description on its Lifeprint page (read 2026-12-19); where that page
   gives no text (Food) or no handshape (No), no animation is made. Hello and Bye are shown as a wave because the
   page text only says "wave... side to side" / "bending of the large knuckles or at the wrist".
   Positions are relative to the raised-hand neutral: the face is about y +0.26, z -0.14, x -0.30; the chest y -0.14. */
import { pose, SHAPES as S, type HandPose, type Key } from "./pose";
import type { Entry } from "./registry";

const keys = (...list: [number, HandPose][]): Key[] => list.map(([at, p]) => ({ at, pose: p }));
const sign = (id: string, name: string, ms: number, list: Key[], note: string): Entry =>
  ({ id, source: "asl", name, fidelity: "approximate", note, animation: { keys: list, ms } });

const FACE = { x: -0.28, y: 0.26, z: -0.14 };
const CHEST = { x: -0.26, y: -0.14, z: -0.12 };

/* Thank you: flat hand, fingertips near the lips, moved forward and a little down. One hand. */
const thanks = sign("thankyou", "Thank you", 1000,
  keys([0, pose(S.flat, { ...FACE, pitch: 40 })], [0.25, pose(S.flat, { ...FACE, pitch: 40 })],
    [1, pose(S.flat, { x: -0.16, y: 0.1, z: 0.2, pitch: 20 })]),
  "Lifeprint: flat hand from the lips, forward and a bit down. Palm direction is not stated; the smile is not shown.");

/* Please: flat hand over the centre of the chest, circling (observer sees left, down, right, up), a few times. */
const around = (k: number): HandPose => {
  const a = k * Math.PI * 2;
  return pose(S.flat, { x: CHEST.x + Math.sin(a) * 0.07, y: CHEST.y + Math.cos(a) * 0.07, z: CHEST.z, turn: 180 });
};
const circle = (n: number): Key[] => Array.from({ length: n * 4 + 1 }, (_, i) => ({ at: i / (n * 4), pose: around((i % 4) / 4) }));
const please = sign("please", "Please", 2400, circle(3),
  "Lifeprint: flat hand circling on the chest, a few times. The direction of the circle follows the page text.");

/* Yes: an S hand (fist) bending at the wrist like a head nodding. */
const yes = sign("yes", "Yes", 1100,
  keys([0, pose(S.fist, { x: -0.05, y: 0.02, z: 0 })], [0.25, pose(S.fist, { x: -0.05, y: 0.02, pitch: 35 })],
    [0.5, pose(S.fist, { x: -0.05, y: 0.02 })], [0.75, pose(S.fist, { x: -0.05, y: 0.02, pitch: 35 })], [1, pose(S.fist, { x: -0.05, y: 0.02 })]),
  "Lifeprint: S hand raised and lowered at the wrist. Palm direction and repeat count are not stated.");

/* Water: a W hand (three fingers up, thumb over the little finger) taps the mouth twice. */
const water = sign("water", "Water", 1100,
  keys([0, pose(S.three, { ...FACE, y: 0.2, z: -0.1 })], [0.25, pose(S.three, FACE)], [0.5, pose(S.three, { ...FACE, y: 0.2, z: -0.1 })],
    [0.75, pose(S.three, FACE)], [1, pose(S.three, { ...FACE, y: 0.2, z: -0.1 })]),
  "Lifeprint: W hand touching the mouth twice. The rig has no mouth, so the contact point is approximate.");

/* Wait: hands held up and to the side, fingers wiggling. The rig has one hand: the page says "hands". */
const wiggle = (c: number) => pose({ ...S.open, curl: [c, c * 0.8, c, c * 0.8] }, { x: 0.08, y: 0.18, z: 0.02 });
const wait = sign("wait", "Wait", 1500,
  keys([0, wiggle(0)], [0.17, wiggle(0.5)], [0.33, wiggle(0)], [0.5, wiggle(0.5)], [0.67, wiggle(0)], [0.83, wiggle(0.5)], [1, wiggle(0)]),
  "Lifeprint: hands held up off to the side, fingers wiggling. Only ONE of the two hands is shown.");

/* Happy: flat hand(s), palms back towards the chest, circling forward, down, back, up, twice. One hand is allowed in casual use. */
const loopAt = (z: number, y: number): HandPose => pose(S.flat, { x: CHEST.x, y, z, turn: 180 });
const happy = sign("happy", "Happy", 1800,
  keys([0, loopAt(0.1, -0.06)], [0.125, loopAt(0.14, -0.14)], [0.25, loopAt(-0.1, -0.16)], [0.375, loopAt(-0.1, -0.04)], [0.5, loopAt(0.1, -0.06)],
    [0.625, loopAt(0.14, -0.14)], [0.75, loopAt(-0.1, -0.16)], [0.875, loopAt(-0.1, -0.04)], [1, loopAt(0.1, -0.06)]),
  "Lifeprint: flat hands circling forward, down, back, up and touching or nearly touching the chest. One hand shown; face not shown.");

/* Hello and Bye: the page text only describes a wave. They are the same movement here; the recogniser tells them apart, the rig does not. */
const wave = (turn: number, roll: number, curl = 0) =>
  pose({ ...S.open, curl: [curl, curl, curl, curl] }, { turn, roll, y: 0.12 });
const hello = sign("hello", "Hello", 1800,
  keys([0, wave(0, 0)], [0.2, wave(0, 18)], [0.4, wave(0, -18)], [0.6, wave(0, 18)], [0.8, wave(0, -18)], [1, wave(0, 0)]),
  "Lifeprint only says to wave side to side. The salute-like form of the sign is not shown.");
const bye = sign("bye", "Bye", 1600,
  keys([0, wave(0, 0)], [0.2, wave(0, 0, 0.55)], [0.4, wave(0, 0, 0)], [0.6, wave(0, 0, 0.55)], [0.8, wave(0, 0, 0)], [1, wave(0, 0)]),
  "Lifeprint: wave by bending the large knuckles or at the wrist. Shown as a knuckle wave.");

/* The seven remaining test words. Lifeprint's written page gives no usable description for No and Food, so these seven
   follow the standard dictionary form of each sign instead, are labelled that way, and are approximate like the rest:
   one hand, no face, no second hand. They exist so the humanoid performs every word the person can test. */
const NOTE = "Standard dictionary form of the sign, not checked against Lifeprint text. One hand, no face: approximate.";
const bunched = { curl: [0.65, 0.65, 0.7, 0.7] as [number, number, number, number], spread: 0, thumbOut: 0.25, thumbCurl: 0.55 };

/* No: index and middle finger close against the thumb, like a beak, twice. */
const beakOpen = pose(S.two, { x: -0.1, y: 0.04, z: 0.04 });
const beakShut = pose({ ...S.two, curl: [0.55, 0.55, 1, 1], thumbOut: 0.4, thumbCurl: 0.35 }, { x: -0.1, y: 0.04, z: 0.04 });
const no = sign("no", "No", 1000, keys([0, beakOpen], [0.25, beakShut], [0.5, beakOpen], [0.75, beakShut], [1, beakShut]), NOTE);

/* Food: the fingertips gathered to the thumb, tapped to the mouth twice. */
const food = sign("food", "Food", 1200,
  keys([0, pose(bunched, { ...FACE, y: 0.18, z: -0.08 })], [0.25, pose(bunched, FACE)], [0.5, pose(bunched, { ...FACE, y: 0.18, z: -0.08 })],
    [0.75, pose(bunched, FACE)], [1, pose(bunched, FACE)]), NOTE);

/* Go: the index finger points in, then sweeps forward and away from the body. */
const go = sign("go", "Go", 1000,
  keys([0, pose(S.one, { x: -0.12, y: 0.02, z: -0.04, roll: 45 })], [1, pose(S.one, { x: 0.12, y: 0.06, z: 0.24, pitch: 60, roll: -25 })]), NOTE);

/* Sad: open hand in front of the face, palm in, drawn slowly down with the fingers softening. */
const sad = sign("sad", "Sad", 1500,
  keys([0, pose({ ...S.open, curl: [0.1, 0.1, 0.1, 0.1] }, { ...FACE, y: 0.3, turn: 180 })],
    [1, pose({ ...S.open, curl: [0.35, 0.35, 0.4, 0.4] }, { x: -0.26, y: -0.08, z: -0.1, turn: 180 })]), NOTE);

/* Sleep: open hand at the face, drawn down while the fingers close together. */
const sleep = sign("sleep", "Sleep", 1400,
  keys([0, pose(S.open, { ...FACE, y: 0.3, turn: 180 })], [1, pose(bunched, { x: -0.26, y: 0.1, z: -0.1, turn: 180 })]), NOTE);

/* Open: flat hands touching, palm out, swing apart like doors. One hand shown. */
const open = sign("open", "Open", 1000,
  keys([0, pose(S.flat, { x: -0.02, y: 0.05, z: 0.05 })], [1, pose(S.flat, { x: 0.2, y: 0.05, z: 0.05, yaw: 65 })]), NOTE);

/* Close: the reverse of Open: from apart to together. */
const close = sign("close", "Close", 1000,
  keys([0, pose(S.flat, { x: 0.2, y: 0.05, z: 0.05, yaw: 65 })], [1, pose(S.flat, { x: -0.02, y: 0.05, z: 0.05 })]), NOTE);

export const ASL_ENTRIES: readonly Entry[] = [hello, bye, thanks, please, yes, no, wait, go, water, food, happy, sad, sleep, open, close];
/* Words the person can test that still have no animation: none. (Kept so a gap is written down, not hidden.) */
export const ASL_UNANIMATED: Record<string, string> = {};
