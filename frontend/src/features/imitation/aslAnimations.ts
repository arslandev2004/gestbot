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

export const ASL_ENTRIES: readonly Entry[] = [hello, bye, thanks, please, yes, water, wait, happy];
/* Candidates with no animation, and why: written down so the gap is visible, not hidden. */
export const ASL_UNANIMATED: Record<string, string> = {
  no: "Lifeprint's text gives no handshape, so none is invented.",
  food: "Lifeprint's page has no written description of the sign (pictures only).",
  go: "Not part of the requested animation set.",
  sad: "Not part of the requested animation set.",
  sleep: "Not part of the requested animation set.",
  open: "Not part of the requested animation set.",
  close: "Not part of the requested animation set.",
};
