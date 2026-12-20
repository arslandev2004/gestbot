/* One table from the models' own identifiers to animations. Static poses follow the drawings checked against
   training-feature averages. Dynamic ones are keyframed by hand and were compared by eye with recordings of five
   TRAINING participants per class (scripts/catalogue_contact_sheets.py); timing starts from the training medians.
   No class name or meaning is verified, and no person has confirmed an animation as accurate.
   The catalogue's "image right" is the performer's LEFT (unmirrored camera). */
import { ASL_ENTRIES } from "./aslAnimations";
import { hold, pose, SHAPES as S, type Animation, type HandPose, type Key } from "./pose";

export type Source = "static" | "pointing" | "dynamic" | "asl";
/* modelled: from clear evidence. approximate: ambiguous or simplified. missing: no animation yet. */
export type Fidelity = "modelled" | "approximate" | "missing";

export interface Entry {
  id: string; // the model's label: never renamed
  source: Source;
  name: string;
  fidelity: Fidelity;
  note?: string;
  animation: Animation | null;
}

const still = (id: string, name: string, p: HandPose, fidelity: Fidelity = "modelled", note?: string, source: Source = "static"): Entry =>
  ({ id, source, name, fidelity, note, animation: hold(p) });
const keys = (...list: [number, HandPose][]): Key[] => list.map(([at, p]) => ({ at, pose: p }));
const moving = (n: number, name: string, ms: number, list: Key[], fidelity: Fidelity = "modelled", note?: string): Entry =>
  ({ id: `class_${String(n).padStart(2, "0")}`, source: "dynamic", name, fidelity, note, animation: { keys: list, ms } });
const missing = (n: number, name: string, note: string): Entry =>
  ({ id: `class_${String(n).padStart(2, "0")}`, source: "dynamic", name, fidelity: "missing", note, animation: null });
/* A shape formed from a fist and then held, as the "hold" classes were recorded. */
const formed = (p: HandPose) => keys([0, pose(S.fist)], [0.2, p], [1, p]);

const STATIC: Entry[] = [
  still("call", "Call", pose(S.call)),
  still("dislike", "Dislike", pose(S.thumb, { roll: 90 })),
  still("fist", "Fist", pose(S.fist)),
  still("four", "Four", pose(S.four)),
  still("like", "Like", pose(S.thumb, { roll: -90 })),
  still("mute", "Mute", pose(S.one, { x: -0.32, y: 0.06, z: -0.04 }), "approximate", "The finger is raised near the face; lip contact is not solved."),
  still("no_gesture", "No gesture", pose(S.relaxed, { y: -0.1 })),
  still("ok", "OK", pose(S.ok)),
  still("one", "One", pose(S.one)),
  still("palm", "Palm", pose(S.open)),
  still("peace", "Peace", pose(S.vee)),
  still("peace_inverted", "Peace, inverted", pose(S.vee, { turn: 180 })),
  still("rock", "Rock", pose(S.rock)),
  still("stop", "Stop", pose(S.flat)),
  still("stop_inverted", "Stop, inverted", pose(S.flat, { turn: 180 })),
  still("three", "Three", pose(S.three)),
  still("three2", "Three (with thumb)", pose(S.threeThumb)),
  still("two_up", "Two up", pose(S.two)),
  still("two_up_inverted", "Two up, inverted", pose(S.two, { turn: 180 })),
];

const POINTING: Entry[] = ([["point_up", "Point up", 0], ["point_right", "Point right", 90],
  ["point_down", "Point down", 180], ["point_left", "Point left", -90]] as const)
  .map(([id, name, roll]) => still(id, name, pose(S.one, { roll }), "modelled", "A geometric rule, not a model class.", "pointing"));

const up = pose(S.open), fist = pose(S.fist), two = pose(S.two), one = pose(S.one);
/* palm up, tipped towards the viewer and swung to the performer's right, as in the recordings */
const palmUp = { pitch: 90, turn: 180, yaw: 55 };
const thumbLeft = (x: number) => pose(S.thumb, { turn: 180, x });
const thumbRight = (x: number) => pose(S.thumb, { x });
const wave = (turn: number, roll: number) => pose(S.open, { turn, roll });
const bunch = pose({ curl: [0.7, 0.7, 0.75, 0.75], spread: 0, thumbOut: 0.2, thumbCurl: 0.6 });
const hooked = pose({ ...S.two, curl: [0.55, 0.55, 1, 1] });
const bent = pose({ ...S.one, curl: [0.7, 1, 1, 1] }, { pitch: 35, y: -0.04 });
const beckonLow = pose(S.flat, { ...palmUp, y: -0.18 });
const beckonHigh = pose({ ...S.flat, curl: [0.2, 0.25, 0.3, 0.35] }, { turn: 180, y: 0.08 });

const DYNAMIC: Entry[] = [
  moving(1, "Open-palm swipe (image right)", 733, keys([0, pose(S.open, { x: 0.12, roll: 5 })], [1, pose(S.open, { x: -0.16, roll: -30, turn: 35 })])),
  moving(2, "Open-palm swipe (image left)", 633, keys([0, pose(S.open, { x: -0.12 })], [1, pose(S.open, { x: 0.18, roll: 50 })])),
  moving(3, "Palm lift", 900, keys([0, pose(S.open, { y: -0.16 })], [1, pose(S.open, { y: 0.14 })])),
  moving(4, "Palm fold down", 800, keys([0, pose(S.open, { y: 0.06 })], [0.35, pose(S.open, { y: 0.05 })], [1, pose(S.flat, { pitch: 90, yaw: 30, y: -0.14 })])),
  moving(5, "Two-finger point right", 700, keys([0, pose(S.two, { x: 0.06, roll: 30 })], [0.45, pose(S.two, { x: 0.08, roll: 45 })],
    [1, pose(S.two, { x: -0.1, roll: -85, turn: 45 })]), "approximate", "The end hand shape varies between participants."),
  moving(6, "Two-finger point left", 566, keys([0, hooked], [0.4, pose(hooked, { x: 0.02 })], [1, pose(S.two, { x: 0.16, roll: 80 })]),
    "approximate", "The starting hand shape varies between participants."),
  moving(7, "Fist to two fingers", 500, keys([0, pose(S.fist, { pitch: 30, y: -0.05 })], [1, pose(S.two, { y: 0.03 })])),
  moving(8, "Two fingers to fist", 533, keys([0, two], [0.4, two], [1, pose(S.fist, { pitch: 35, y: -0.05 })])),
  moving(9, "Index tap", 900, keys([0, one], [0.45, bent], [0.55, bent], [1, one])),
  moving(10, "Palm beckon", 1700, keys([0, beckonLow], [0.3, beckonHigh], [0.55, beckonLow], [0.85, beckonHigh], [1, beckonHigh])),
  moving(11, "Fist opens wide", 533, keys([0, fist], [1, up])),
  moving(12, "Hand wave", 2900, keys([0, wave(0, 0)], [0.14, wave(55, 15)], [0.32, wave(-20, -15)], [0.5, wave(55, 15)],
    [0.68, wave(-20, -15)], [0.86, wave(55, 15)], [1, wave(0, 0)])),
  moving(13, "Index up hold", 3200, formed(one)),
  moving(14, "V-sign hold", 3200, formed(pose(S.vee))),
  moving(15, "Three-finger hold", 3100, formed(pose(S.three))),
  moving(16, "Palm-up rise", 866, keys([0, pose(S.flat, { ...palmUp, y: -0.22 })], [0.25, pose(S.flat, { ...palmUp, y: -0.2 })],
    [1, pose(S.open, { ...palmUp, pitch: 60, y: 0.16 })])),
  moving(17, "Palm lower", 1000, keys([0, pose(S.open, { y: 0.18 })], [0.55, pose(S.open, { pitch: 70, yaw: 20, y: -0.06 })],
    [1, pose(S.flat, { pitch: 90, yaw: 45, y: -0.24 })])),
  moving(18, "Palm push", 1066, keys([0, pose(S.open, { z: -0.12, y: -0.02 })], [0.25, pose(S.open, { z: -0.1 })], [1, pose(S.open, { z: 0.24, y: -0.02 })]),
    "approximate", "Movement towards the camera is hard to see from the front."),
  moving(19, "Palm flip upright", 733, keys([0, beckonLow], [0.2, beckonLow], [1, pose(S.open, { turn: 180, y: 0.06 })])),
  missing(20, "Two-finger oscillation A", "Repeated two-finger bobbing that the recordings do not clearly separate from class 21."),
  missing(21, "Two-finger oscillation B", "Repeated two-finger bobbing that the recordings do not clearly separate from class 20."),
  moving(22, "Two-finger fold", 933, keys([0, two], [0.3, two], [1, pose(S.two, { pitch: 78, z: 0.14, y: -0.05 })]),
    "approximate", "Points towards the camera; some participants start from a fist."),
  moving(23, "Open-close pulse", 1066, keys([0, up], [0.25, bunch], [0.5, up], [0.75, bunch], [1, up])),
  moving(24, "Thumbs-up hold", 3233, formed(pose(S.thumb, { roll: -90 }))),
  moving(25, "OK-sign hold", 3300, formed(pose(S.ok, { turn: -30 }))),
  moving(26, "Thumb-out swipe (image right)", 1100, keys([0, pose(S.open, { x: 0.14 })], [0.25, thumbLeft(0.12)], [0.5, thumbLeft(0.11)], [1, thumbLeft(-0.2)])),
  moving(27, "Thumb-out swipe (image left)", 1066, keys([0, pose(S.open, { x: -0.14, turn: 180 })], [0.25, thumbRight(-0.12)], [0.5, thumbRight(-0.11)], [1, thumbRight(0.2)])),
];

export const REGISTRY: readonly Entry[] = [...STATIC, ...POINTING, ...DYNAMIC];
export const findEntry = (id: string | null | undefined): Entry | undefined => REGISTRY.find((e) => e.id === id);
/* ASL words live apart from REGISTRY: they are not models' static/dynamic classes, and an id such as "no" must never
   be mistaken for one. */
export const findAsl = (id: string | null | undefined): Entry | undefined => ASL_ENTRIES.find((e) => e.id === id);
export const findAny = (id: string | null | undefined): Entry | undefined => findEntry(id) ?? findAsl(id);
