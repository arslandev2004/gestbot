/* An articulated hand: wrist at the origin, fingers along +y, palm towards +z. side: +1 the robot's left hand,
   -1 its right; the thumb is on that side. Pearl fingers with graphite knuckles and dark fingertip pads. */
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import type { HandPose } from "../../../features/imitation/pose";

const FINGERS = [ // x across the palm, length factor
  { x: 0.036, length: 1 }, { x: 0.012, length: 1.1 }, { x: -0.012, length: 1.02 }, { x: -0.036, length: 0.82 }];
const BONES = [0.044, 0.033, 0.027], FLEX = [1.45, 1.7, 1.25];
const RAD = Math.PI / 180;

export interface Hand {
  root: THREE.Group;
  apply(pose: HandPose): void;
  /* Fingertips and thumb tip, for tests. */
  tips: THREE.Object3D[];
}

export function buildHand(side: 1 | -1, shell: THREE.Material, joint: THREE.Material, pad: THREE.Material, palm: THREE.Material = pad): Hand {
  const root = new THREE.Group();
  const shared = new Map<string, THREE.BufferGeometry>();
  const geometry = (key: string, make: () => THREE.BufferGeometry) => {
    let g = shared.get(key);
    if (!g) { g = make(); shared.set(key, g); }
    return g;
  };
  const add = (parent: THREE.Object3D, g: THREE.BufferGeometry, material: THREE.Material, x = 0, y = 0, z = 0) => {
    const mesh = new THREE.Mesh(g, material);
    mesh.position.set(x, y, z);
    mesh.castShadow = true;
    parent.add(mesh);
    return mesh;
  };
  // palm: a pearl back with a graphite grip pad on the front, and a wrist block
  add(root, geometry("palm", () => new RoundedBoxGeometry(0.1, 0.09, 0.03, 3, 0.012)), shell, 0, 0.05, -0.002);
  add(root, geometry("pad", () => new RoundedBoxGeometry(0.074, 0.062, 0.008, 2, 0.003)), palm, 0, 0.047, 0.016);
  add(root, geometry("wrist", () => new RoundedBoxGeometry(0.07, 0.03, 0.04, 2, 0.012)), joint, 0, 0.004, 0);

  /* A tapered finger bone, rounded at the far end, with a graphite knuckle where it pivots. */
  const bone = (parent: THREE.Object3D, length: number, radius: number, material: THREE.Material, tip: boolean) => {
    const pivot = new THREE.Group();
    parent.add(pivot);
    const key = `bone-${length.toFixed(4)}-${radius.toFixed(4)}`;
    add(pivot, geometry(key, () => {
      const g = new THREE.CapsuleGeometry(radius, Math.max(0.001, length - radius * 1.6), 4, 12);
      g.scale(1, 1, 0.9);
      return g;
    }), material, 0, length / 2 - radius * 0.3, 0);
    add(pivot, geometry(`knuckle-${radius.toFixed(4)}`, () => new THREE.SphereGeometry(radius * 1.04, 12, 8)), joint);
    if (tip) add(pivot, geometry(`tip-${radius.toFixed(4)}`, () => new THREE.SphereGeometry(radius * 0.82, 12, 8)), pad, 0, length - radius * 0.35, radius * 0.25);
    return pivot;
  };
  const tips: THREE.Object3D[] = [];
  const tipOf = (pivot: THREE.Object3D, length: number) => {
    const tip = new THREE.Object3D();
    tip.position.y = length;
    pivot.add(tip);
    tips.push(tip);
  };

  const fingers = FINGERS.map((finger) => {
    let parent: THREE.Object3D = root, last = 0;
    const joints = BONES.map((size, i) => {
      const pivot = bone(parent, size * finger.length, 0.0108 - i * 0.0009, shell, i === 2);
      pivot.position.set(i === 0 ? side * finger.x : 0, i === 0 ? 0.095 : last, 0);
      last = size * finger.length;
      parent = pivot;
      return pivot;
    });
    tipOf(parent, last);
    return joints;
  });
  const thumbBase = bone(root, 0.05, 0.0128, shell, false);
  thumbBase.position.set(side * 0.047, 0.03, 0.006);
  const thumbEnd = bone(thumbBase, 0.042, 0.0114, shell, true);
  thumbEnd.position.y = 0.05;
  tipOf(thumbEnd, 0.042);

  return {
    root,
    tips,
    apply(pose) {
      fingers.forEach((joints, f) => {
        joints.forEach((pivot, i) => { pivot.rotation.x = (pose.curl[f] ?? 0) * (FLEX[i] ?? 1); });
        const fan = (FINGERS[f]?.x ?? 0) / 0.036; // tilt away from the middle of the hand
        const base = joints[0];
        if (base) base.rotation.z = -side * fan * pose.spread * 0.22 * (1 - (pose.curl[f] ?? 0));
      });
      const open = (18 + 72 * pose.thumbOut) * RAD, folded = -55 * RAD, k = pose.thumbCurl;
      thumbBase.rotation.set(0.75 * k, 0, -side * (open + (folded - open) * k));
      thumbEnd.rotation.set(0.35 * k, 0, side * 0.75 * k);
    },
  };
}
