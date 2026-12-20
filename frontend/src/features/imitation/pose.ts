/* What a hand can do, and how a timed gesture is played. Pure: no Three.js, no DOM.
   Directions are the PERFORMER's own: x + = their right, y + = up, z + = towards the viewer.
   roll: hand tilts towards the performer's right; pitch: fingers tip towards the viewer (90 = flat);
   turn: 0 = palm to the viewer, 180 = back of the hand. Angles in degrees, positions in robot units. */

export interface HandPose {
  curl: [number, number, number, number]; // index, middle, ring, little: 0 straight, 1 folded
  spread: number; // 0 together, 1 fanned
  thumbOut: number; // 0 alongside the index, 1 at right angles to it
  thumbCurl: number; // 0 straight, 1 folded across the palm
  x: number; y: number; z: number;
  roll: number; pitch: number; turn: number;
  yaw: number; // swings a tipped hand about the vertical, towards the performer's right
}

export interface Key { at: number; pose: HandPose } // at: 0..1 of the duration
export interface Animation { keys: Key[]; ms: number; loop?: boolean }

export type Shape = Pick<HandPose, "curl" | "spread" | "thumbOut" | "thumbCurl">;
export type Place = Partial<Pick<HandPose, "x" | "y" | "z" | "roll" | "pitch" | "turn" | "yaw">>;

const shape = (curl: HandPose["curl"], thumbOut: number, thumbCurl: number, spread = 0.2): Shape =>
  ({ curl, thumbOut, thumbCurl, spread });

/* The reusable hand shapes every gesture is built from. */
export const SHAPES = {
  relaxed: shape([0.25, 0.3, 0.35, 0.4], 0.35, 0.2),
  open: shape([0, 0, 0, 0], 0.8, 0, 1),
  flat: shape([0, 0, 0, 0], 0.15, 0.1, 0),
  fist: shape([1, 1, 1, 1], 0.2, 0.9),
  one: shape([0, 1, 1, 1], 0.2, 0.9),
  two: shape([0, 0, 1, 1], 0.2, 0.9, 0),
  vee: shape([0, 0, 1, 1], 0.2, 0.9, 1),
  three: shape([0, 0, 0, 1], 0.2, 0.9, 0.8),
  threeThumb: shape([0, 0, 1, 1], 0.9, 0, 0.8),
  four: shape([0, 0, 0, 0], 0.1, 1, 1),
  thumb: shape([1, 1, 1, 1], 1, 0),
  call: shape([1, 1, 1, 0], 1, 0, 1),
  rock: shape([0, 1, 1, 0], 0.2, 0.9, 0.6),
  ok: shape([0.55, 0.05, 0.05, 0.05], 0.4, 0.45, 0.8),
} as const;

export const pose = (hand: Shape, place: Place = {}): HandPose =>
  ({ x: 0, y: 0, z: 0, roll: 0, pitch: 0, turn: 0, yaw: 0, ...hand, curl: [...hand.curl], ...place });
export const hold = (p: HandPose): Animation => ({ keys: [{ at: 0, pose: p }], ms: 0 });
export const REST: HandPose = pose(SHAPES.relaxed, { y: -0.3, z: -0.12, pitch: 20 });

export function mix(a: HandPose, b: HandPose, k: number): HandPose {
  const m = (from: number, to: number) => from + (to - from) * k;
  return {
    curl: [m(a.curl[0], b.curl[0]), m(a.curl[1], b.curl[1]), m(a.curl[2], b.curl[2]), m(a.curl[3], b.curl[3])],
    spread: m(a.spread, b.spread), thumbOut: m(a.thumbOut, b.thumbOut), thumbCurl: m(a.thumbCurl, b.thumbCurl),
    x: m(a.x, b.x), y: m(a.y, b.y), z: m(a.z, b.z), roll: m(a.roll, b.roll), pitch: m(a.pitch, b.pitch), turn: m(a.turn, b.turn), yaw: m(a.yaw, b.yaw),
  };
}

const smooth = (u: number) => u * u * (3 - 2 * u);

/* The pose `elapsed` ms into an animation; the last key is held. */
export function sample(animation: Animation, elapsed: number): HandPose {
  const { keys, ms } = animation;
  const first = keys[0] as Key, last = keys[keys.length - 1] as Key;
  if (ms <= 0) return first.pose;
  const u = animation.loop ? (elapsed % ms) / ms : Math.min(1, elapsed / ms);
  const next = keys.findIndex((k) => k.at >= u);
  if (next < 0) return last.pose;
  if (next === 0) return first.pose;
  const from = keys[next - 1] as Key, to = keys[next] as Key;
  return mix(from.pose, to.pose, smooth((u - from.at) / (to.at - from.at || 1)));
}

export const BLEND_MS = 350; // from wherever the hand is to the start of the next gesture
export const PAUSE_MS = 700; // a moving gesture waits at its end, then plays again

export type Phase = "rest" | "blending" | "playing" | "holding" | "frozen";

/* Plays one animation at a time. Every change, including an interruption or a reset, starts from the pose on
   screen, so the hand never jumps. A freeze (STOP) holds that pose until release. */
export class Player {
  current: HandPose = REST;
  phase: Phase = "rest";
  private animation: Animation = hold(REST);
  private from: HandPose = REST;
  private t = 0;
  private frozen = false;
  private once = false;

  /* `once`: a recognised gesture plays one time and keeps its last pose; a preview repeats. */
  play(animation: Animation, once = false): void {
    if (this.frozen) return;
    this.once = once;
    this.from = this.current;
    this.animation = animation;
    this.t = 0;
    this.phase = "blending";
  }

  reset(): void {
    this.play(hold(REST));
  }

  freeze(on: boolean): void {
    if (on === this.frozen) return;
    this.frozen = on;
    if (on) this.phase = "frozen";
    else {
      this.phase = "rest";
      this.reset();
    }
  }

  step(dt: number): HandPose {
    if (this.frozen) return this.current;
    this.t += dt;
    const { animation } = this;
    if (this.t < BLEND_MS) {
      this.current = mix(this.from, sample(animation, 0), smooth(this.t / BLEND_MS));
      this.phase = "blending";
      return this.current;
    }
    let elapsed = this.t - BLEND_MS;
    const moving = animation.ms > 0;
    if (moving && !animation.loop && !this.once) {
      const cycle = animation.ms + PAUSE_MS;
      const u = elapsed % cycle;
      // the last part of the pause eases back to the start, ready to repeat
      const back = u - animation.ms - (PAUSE_MS - BLEND_MS);
      if (elapsed >= cycle - PAUSE_MS && back > 0) {
        this.current = mix(sample(animation, animation.ms), sample(animation, 0), smooth(Math.min(1, back / BLEND_MS)));
        this.phase = "blending";
        return this.current;
      }
      elapsed = u;
    }
    this.current = sample(animation, elapsed);
    this.phase = moving && !(this.once && elapsed >= animation.ms) ? "playing" : this.current === REST ? "rest" : "holding";
    return this.current;
  }
}
