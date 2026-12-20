/* The Gestro humanoid: pearl body panels over graphite joints, a visor face with digital eyes, articulated
   shoulders, elbows, wrists, hips and knees. Original geometry built from lathes, rounded boxes and tapered limbs
   (no model file). It faces +z. The joint hierarchy and limb lengths are what the arm solver and the walking
   animation rely on, so the shapes may change but the pivots must not. */
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { buildHand, type Hand } from "./hand";
import { SHIN, SOLE, THIGH, type Frame } from "./motion";

export const PEARL = 0xf1f3f4, GRAPHITE = 0x2b3036, TEAL = 0x2cc8b8;

/* A tapered limb hanging from y = 0 down to y = -length, rounded at both ends. */
export function limb(rTop: number, rBottom: number, length: number, bulge = 0.0, radial = 28): THREE.LatheGeometry {
  const points: THREE.Vector2[] = [new THREE.Vector2(0, 0)];
  const steps = 14;
  for (let i = 0; i <= steps; i += 1) {
    const t = i / steps;
    const round = i < 3 ? Math.sin(((i + 1) / 4) * Math.PI / 2) : i > steps - 3 ? Math.sin(((steps - i + 1) / 4) * Math.PI / 2) : 1;
    const r = (rTop + (rBottom - rTop) * t + Math.sin(t * Math.PI) * bulge) * Math.max(0.35, round);
    points.push(new THREE.Vector2(r, -t * length));
  }
  points.push(new THREE.Vector2(0, -length));
  return new THREE.LatheGeometry(points, radial);
}

export interface Arm { shoulder: THREE.Group; elbow: THREE.Group; hand: THREE.Group; fingers: Hand | null }

export interface Humanoid {
  root: THREE.Group;
  arms: { left: Arm; right: Arm };
  apply(frame: Frame): void;
  /* Breathing, blinking and a little head movement, added on top of the last `apply`. `look` is where to glance,
     -1..1 on each axis (the pointer), and `seconds` is any steadily increasing clock. */
  idle(seconds: number, look?: { x: number; y: number }): void;
  /* Where a carried box sits, in world coordinates. */
  carryPoint(out: THREE.Vector3): THREE.Vector3;
  lamp(color: number): void;
  dispose(): void;
}

export function buildHumanoid({ articulated = false } = {}): Humanoid {
  const owned: { dispose(): void }[] = [];
  const keep = <T extends { dispose(): void }>(item: T): T => { owned.push(item); return item; };
  const pearl = keep(new THREE.MeshPhysicalMaterial({ color: PEARL, roughness: 0.3, metalness: 0.06, clearcoat: 0.35, clearcoatRoughness: 0.25 }));
  const graphite = keep(new THREE.MeshStandardMaterial({ color: GRAPHITE, roughness: 0.42, metalness: 0.75 }));
  const rubber = keep(new THREE.MeshStandardMaterial({ color: 0x15191d, roughness: 0.85, metalness: 0.05 }));
  const tealPanel = keep(new THREE.MeshStandardMaterial({ color: 0x1f9e92, roughness: 0.4, metalness: 0.3 }));
  const palm = keep(new THREE.MeshStandardMaterial({ color: 0x69737a, roughness: 0.55, metalness: 0.35 }));
  const glass = keep(new THREE.MeshPhysicalMaterial({ color: 0x06090c, roughness: 0.08, metalness: 0.35, clearcoat: 1, clearcoatRoughness: 0.04 }));
  const glow = keep(new THREE.MeshBasicMaterial({ color: 0x74f5e8 }));
  const lampMat = keep(new THREE.MeshStandardMaterial({ color: TEAL, emissive: TEAL, emissiveIntensity: 1.4, roughness: 0.3 }));

  const part = (geometry: THREE.BufferGeometry, material: THREE.Material, x = 0, y = 0, z = 0, shadow = true): THREE.Mesh => {
    const mesh = new THREE.Mesh(keep(geometry), material);
    mesh.position.set(x, y, z);
    mesh.castShadow = shadow;
    return mesh;
  };
  const sphere = (r: number, w = 28, h = 18) => new THREE.SphereGeometry(r, w, h);
  const cylinderX = (r: number, length: number) => { const g = new THREE.CylinderGeometry(r, r, length, 24); g.rotateZ(Math.PI / 2); return g; };
  const rbox = (w: number, h: number, d: number, r: number) => new RoundedBoxGeometry(w, h, d, 3, r);

  const root = new THREE.Group();
  const hips = new THREE.Group();
  root.add(hips);
  hips.add(part(rbox(0.36, 0.12, 0.23, 0.05), pearl));
  hips.add(part(rbox(0.22, 0.06, 0.16, 0.025), graphite, 0, -0.07, 0));

  const torso = new THREE.Group();
  torso.position.y = 0.08;
  hips.add(torso);
  // waist: graphite rings, then the curved pearl chest
  for (const [y, r] of [[0.02, 0.15], [0.065, 0.145]] as const) torso.add(part(new THREE.CylinderGeometry(r, r, 0.03, 28), graphite, 0, y, 0));
  const body = new THREE.Group(); // the part that breathes
  body.position.y = 0.02;
  torso.add(body);
  const profile = [[0, 0], [0.145, 0], [0.15, 0.06], [0.158, 0.14], [0.188, 0.25], [0.232, 0.37], [0.258, 0.46], [0.27, 0.53], [0.266, 0.58], [0.225, 0.63], [0.14, 0.66], [0.07, 0.675], [0, 0.68]]
    .map(([r, y]) => new THREE.Vector2(r, y));
  const chest = part(new THREE.LatheGeometry(profile, 40), pearl, 0, 0.04, 0);
  chest.scale.set(1.16, 1, 0.74);
  body.add(chest);
  body.add(part(rbox(0.23, 0.16, 0.03, 0.014), graphite, 0, 0.42, 0.178)); // chest inlay
  const core = part(new THREE.CircleGeometry(0.026, 28), lampMat, 0, 0.42, 0.1946, false);
  body.add(core);
  for (const side of [-1, 1]) body.add(part(rbox(0.07, 0.008, 0.006, 0.003), lampMat, side * 0.07, 0.42, 0.1946, false));
  body.add(part(rbox(0.2, 0.3, 0.05, 0.03), graphite, 0, 0.4, -0.185)); // back panel
  body.add(part(rbox(0.3, 0.012, 0.012, 0.005), tealPanel, 0, 0.255, 0.168, false)); // lower chest seam

  const neck = new THREE.Group();
  neck.position.y = 0.72;
  torso.add(neck);
  neck.add(part(new THREE.CylinderGeometry(0.05, 0.058, 0.085, 24), graphite, 0, 0.01, 0));
  neck.add(part(new THREE.TorusGeometry(0.052, 0.008, 10, 32).rotateX(Math.PI / 2), tealPanel, 0, 0.05, 0, false));
  const head = new THREE.Group();
  head.position.y = 0.22;
  neck.add(head);
  const skull = part(sphere(1, 48, 32), pearl);
  skull.scale.set(0.178, 0.196, 0.185);
  head.add(skull);
  const visor = part(new THREE.SphereGeometry(1, 40, 24, Math.PI / 2 - 0.95, 1.9, 0.78, 1.18), glass);
  visor.scale.set(0.1815, 0.2, 0.1885);
  visor.position.y = 0.002;
  head.add(visor);
  const eyes = new THREE.Group();
  eyes.position.set(0, 0.018, 0.1805);
  head.add(eyes);
  const eye = (x: number) => {
    const mesh = part(sphere(0.022, 20, 14), glow, x, 0, 0, false);
    mesh.scale.set(1.15, 1.7, 0.28);
    eyes.add(mesh);
    return mesh;
  };
  const eyeL = eye(0.062), eyeR = eye(-0.062);
  const smile = part(new THREE.TorusGeometry(0.028, 0.0035, 8, 28, Math.PI * 0.62).rotateZ(-Math.PI / 2 - Math.PI * 0.31), glow, 0, -0.04, 0.0, false);
  eyes.add(smile);
  for (const side of [-1, 1]) { // ear modules
    head.add(part(cylinderX(0.05, 0.03), graphite, side * 0.182, -0.005, -0.005));
    head.add(part(cylinderX(0.034, 0.034).translate(0, 0, 0), lampMat, side * 0.186, -0.005, -0.005, false));
  }

  const arm = (side: 1 | -1): Arm => {
    const shoulder = new THREE.Group();
    shoulder.position.set(side * 0.34, 0.56, 0);
    torso.add(shoulder);
    shoulder.add(part(sphere(0.066, 24, 16), graphite));
    const cap = part(sphere(0.086, 28, 18), pearl, side * 0.012, 0.004, 0);
    cap.scale.set(1, 0.92, 1);
    shoulder.add(cap);
    shoulder.add(part(limb(0.056, 0.046, 0.3, 0.006), pearl, 0, -0.03, 0));
    shoulder.add(part(new THREE.TorusGeometry(0.052, 0.004, 8, 28).rotateX(Math.PI / 2), tealPanel, 0, -0.1, 0, false));
    const elbow = new THREE.Group();
    elbow.position.y = -0.33;
    shoulder.add(elbow);
    elbow.add(part(cylinderX(0.04, 0.09), graphite));
    elbow.add(part(limb(0.047, 0.034, 0.27, 0.007), pearl, 0, -0.03, 0));
    elbow.add(part(new THREE.TorusGeometry(0.043, 0.004, 8, 28).rotateX(Math.PI / 2), tealPanel, 0, -0.1, 0, false));
    elbow.add(part(new THREE.CylinderGeometry(0.034, 0.034, 0.03, 24), graphite, 0, -0.295, 0)); // wrist ring
    const hand = new THREE.Group();
    hand.position.y = -0.31;
    elbow.add(hand);
    let fingers: Hand | null = null;
    if (articulated) {
      hand.add(part(sphere(0.034, 20, 14), graphite));
      fingers = buildHand(side, pearl, graphite, rubber, palm);
      fingers.root.scale.setScalar(1.42); // large enough to read on a laptop screen
      hand.add(fingers.root);
    } else {
      hand.add(part(rbox(0.085, 0.1, 0.05, 0.02), graphite, 0, -0.04, 0));
    }
    return { shoulder, elbow, hand, fingers };
  };
  const armL = arm(1), armR = arm(-1); // the robot's left is +x when it faces +z

  const leg = (side: 1 | -1) => {
    const hip = new THREE.Group();
    hip.position.set(side * 0.12, -0.02, 0);
    hips.add(hip);
    hip.add(part(sphere(0.07, 22, 14), graphite));
    hip.add(part(limb(0.082, 0.062, THIGH - 0.06, 0.008), pearl, 0, -0.03, 0));
    const knee = new THREE.Group();
    knee.position.y = -THIGH;
    hip.add(knee);
    knee.add(part(cylinderX(0.058, 0.13), graphite));
    knee.add(part(limb(0.06, 0.04, SHIN - 0.06, 0.008), pearl, 0, -0.03, 0));
    knee.add(part(new THREE.TorusGeometry(0.052, 0.004, 8, 28).rotateX(Math.PI / 2), tealPanel, 0, -0.16, 0, false));
    const ankle = new THREE.Group();
    ankle.position.y = -SHIN;
    knee.add(ankle);
    ankle.add(part(sphere(0.045, 18, 12), graphite));
    ankle.add(part(rbox(0.15, SOLE - 0.02, 0.3, 0.03), pearl, 0, -SOLE / 2 + 0.035, 0.05));
    ankle.add(part(rbox(0.16, 0.025, 0.31, 0.012), graphite, 0, -SOLE + 0.04, 0.05));
    return { hip, knee, ankle };
  };
  const legL = leg(1), legR = leg(-1);

  const a = new THREE.Vector3(), b = new THREE.Vector3();
  let nextBlink = 1.8, blinkStart = -1;
  return {
    root,
    arms: { left: armL, right: armR },
    apply(frame) {
      const j = frame.joints;
      hips.position.y = frame.hipY + j.lift;
      hips.rotation.z = j.sway;
      torso.rotation.set(j.bend, 0, 0);
      neck.rotation.set(j.nod, j.turnHead, 0);
      for (const [limbOf, swing, elbow, out, side] of [
        [armL, j.armL, j.elbowL, j.outL, 1], [armR, j.armR, j.elbowR, j.outR, -1]] as const) {
        limbOf.shoulder.rotation.set(-swing, 0, side * out);
        limbOf.elbow.rotation.x = -elbow;
      }
      for (const [limbOf, swing, knee] of [[legL, j.legL, j.kneeL], [legR, j.legR, j.kneeR]] as const) {
        limbOf.hip.rotation.x = -swing;
        limbOf.knee.rotation.x = knee;
        limbOf.ankle.rotation.x = swing - knee; // the sole stays level
      }
    },
    idle(t, look = { x: 0, y: 0 }) {
      const breath = Math.sin(t * 1.7);
      body.scale.set(1 + 0.006 * breath, 1 + 0.011 * breath, 1 + 0.008 * breath);
      neck.rotation.y += look.x * 0.42 + Math.sin(t * 0.5) * 0.03;
      neck.rotation.x += -look.y * 0.2 + Math.sin(t * 0.7 + 1) * 0.014;
      torso.rotation.y += look.x * 0.1;
      eyes.position.x = look.x * 0.01;
      eyes.position.y = 0.018 + look.y * 0.008;
      if (t >= nextBlink) { blinkStart = t; nextBlink = t + 2.6 + Math.random() * 3.4; }
      const k = blinkStart < 0 ? 1 : t - blinkStart;
      const closed = k < 0.18 ? 1 - 0.93 * Math.sin((k / 0.18) * Math.PI) : 1;
      eyeL.scale.y = eyeR.scale.y = 1.7 * closed;
    },
    carryPoint(out) {
      root.updateMatrixWorld(true);
      armL.hand.getWorldPosition(a);
      armR.hand.getWorldPosition(b);
      out.addVectors(a, b).multiplyScalar(0.5);
      out.y += 0.02;
      return out;
    },
    lamp(color) {
      lampMat.color.setHex(color);
      lampMat.emissive.setHex(color);
    },
    dispose() { owned.forEach((item) => item.dispose()); },
  };
}
