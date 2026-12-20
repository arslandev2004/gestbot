/* The neighborhood, built from simple shapes. Positions of pads, houses and obstacles are the backend's cells;
   everything else is scenery outside the area the robot can walk in. */
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { MissionStatus } from "../../../types/api";

export const CELL = 2; // world units per grid cell
export const world = (x: number, y: number, out = new THREE.Vector3()) => out.set(x * CELL, 0, y * CELL);
export const HOUSES = [
  { number: 1, x: -2, y: -2 }, { number: 2, x: 0, y: -2 }, { number: 3, x: 2, y: -2 }, { number: 4, x: 2, y: 2 },
];
const PICKUP_CELL = { x: -2, y: 2 };

const materials = new Map<number, THREE.MeshStandardMaterial>();
function paint(color: number): THREE.MeshStandardMaterial {
  let found = materials.get(color);
  if (!found) materials.set(color, found = new THREE.MeshStandardMaterial({ color, roughness: 0.85 }));
  return found;
}
function add(group: THREE.Object3D, geometry: THREE.BufferGeometry, color: number, x: number, y: number, z: number): THREE.Mesh {
  const mesh = new THREE.Mesh(geometry, paint(color));
  mesh.position.set(x, y, z);
  mesh.castShadow = y > 0.1;
  mesh.receiveShadow = true;
  group.add(mesh);
  return mesh;
}
const box = (group: THREE.Object3D, w: number, h: number, d: number, color: number, x: number, y: number, z: number) =>
  add(group, new THREE.BoxGeometry(w, h, d), color, x, y, z);
const cylinder = (group: THREE.Object3D, top: number, bottom: number, h: number, color: number, x: number, y: number, z: number, sides = 10) =>
  add(group, new THREE.CylinderGeometry(top, bottom, h, sides), color, x, y, z);

/* One mesh per colour: a few dozen draw calls instead of hundreds. */
function merged(source: THREE.Group): THREE.Group {
  source.updateMatrixWorld(true);
  const groups = new Map<string, { material: THREE.Material; cast: boolean; geometries: THREE.BufferGeometry[] }>();
  source.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return;
    const material = object.material as THREE.Material;
    const key = `${material.uuid}-${object.castShadow}`;
    const entry = groups.get(key) ?? { material, cast: object.castShadow, geometries: [] };
    const geometry = object.geometry as THREE.BufferGeometry;
    const copy = geometry.index ? geometry.toNonIndexed() : geometry.clone();
    entry.geometries.push(copy.applyMatrix4(object.matrixWorld));
    geometry.dispose();
    groups.set(key, entry);
  });
  const out = new THREE.Group();
  for (const { material, cast, geometries } of groups.values()) {
    const mesh = new THREE.Mesh(mergeGeometries(geometries), material);
    mesh.castShadow = cast;
    mesh.receiveShadow = true;
    out.add(mesh);
    geometries.forEach((g) => g.dispose());
  }
  return out;
}

/* Text drawn on a canvas: no font files and no images to load. */
function label(text: string, background: string, width = 256, height = 128): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = background;
    ctx.beginPath();
    ctx.roundRect(4, 4, width - 8, height - 8, 28);
    ctx.fill();
    ctx.fillStyle = "#ffffff";
    ctx.font = `800 ${Math.round(height * (text.length > 2 ? 0.42 : 0.68))}px system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, width / 2, height / 2 + 4);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}
function sign(text: string, background: string, w: number, h: number, wide = 256): THREE.Sprite {
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: label(text, background, wide, 128), depthTest: false }));
  sprite.scale.set(w, h, 1);
  sprite.renderOrder = 2;
  return sprite;
}

function house(group: THREE.Group, x: number, z: number, yaw: number, wall: number, roof: number): void {
  const h = new THREE.Group();
  h.position.set(x, 0, z);
  h.rotation.y = yaw; // the door faces +z before turning
  box(h, 1.9, 1.15, 1.4, wall, 0, 0.575, 0);
  const top = add(h, new THREE.ConeGeometry(1.45, 0.75, 4), roof, 0, 1.52, 0);
  top.rotation.y = Math.PI / 4;
  top.scale.z = 0.8;
  box(h, 0.22, 0.45, 0.22, 0x8d5b4c, 0.55, 1.75, -0.2);
  box(h, 0.42, 0.7, 0.06, 0x5b3b2a, 0, 0.35, 0.72);
  cylinder(h, 0.03, 0.03, 0.02, 0xf2c230, 0.12, 0.36, 0.76).rotation.x = Math.PI / 2;
  for (const side of [-0.6, 0.6]) {
    box(h, 0.4, 0.34, 0.05, 0xf4f1ea, side, 0.68, 0.71);
    box(h, 0.32, 0.26, 0.06, 0x7fb8d8, side, 0.68, 0.72);
  }
  box(h, 0.8, 0.06, 0.32, 0xb9b2a4, 0, 0.03, 0.9);
  group.add(h);
}
function tree(group: THREE.Group, x: number, z: number, size = 1): void {
  cylinder(group, 0.09 * size, 0.12 * size, 0.6 * size, 0x7a5133, x, 0.3 * size, z);
  add(group, new THREE.IcosahedronGeometry(0.48 * size, 0), 0x3f9b5a, x, 0.92 * size, z);
  add(group, new THREE.IcosahedronGeometry(0.3 * size, 0), 0x52b56d, x + 0.18 * size, 1.28 * size, z);
}
function fence(group: THREE.Group, x1: number, z1: number, x2: number, z2: number): void {
  const length = Math.hypot(x2 - x1, z2 - z1), posts = Math.max(1, Math.round(length / 0.45));
  for (let i = 0; i <= posts; i += 1) box(group, 0.08, 0.46, 0.08, 0xf4f1ea, x1 + ((x2 - x1) * i) / posts, 0.23, z1 + ((z2 - z1) * i) / posts);
  const rail = box(group, length, 0.06, 0.04, 0xf4f1ea, (x1 + x2) / 2, 0.33, (z1 + z2) / 2);
  rail.rotation.y = -Math.atan2(z2 - z1, x2 - x1);
}

function scenery(): THREE.Group {
  const g = new THREE.Group();
  box(g, 18.4, 0.4, 17.4, 0x86b870, 0.2, -0.22, -0.3); // lawn
  // the walkable square: paved, one slab per cell so that a step is easy to judge
  box(g, 5 * CELL + 0.3, 0.02, 5 * CELL + 0.3, 0xa9a397, 0, -0.012, 0);
  for (let x = -2; x <= 2; x += 1) {
    for (let y = -2; y <= 2; y += 1) box(g, CELL - 0.08, 0.02, CELL - 0.08, (x + y) % 2 ? 0xded8ca : 0xe8e3d6, x * CELL, 0, y * CELL);
  }
  // roads in front and on the left, outside the walkable square
  box(g, 18.4, 0.03, 1.9, 0x555d63, 0.2, -0.005, 7.1);
  box(g, 1.9, 0.031, 17.4, 0x555d63, -7.8, -0.005, -0.3);
  for (let x = -5.6; x <= 8.6; x += 1.4) box(g, 0.6, 0.035, 0.09, 0xf4f1ea, x, 0, 7.1);
  for (let z = -8; z <= 5; z += 1.4) box(g, 0.09, 0.035, 0.6, 0xf4f1ea, -7.8, 0, z);
  for (let i = 0; i < 6; i += 1) box(g, 0.2, 0.036, 1.5, 0xf4f1ea, -0.8 + i * 0.34, 0, 7.1); // crossing
  box(g, 1.2, 0.02, 1.1, 0xb9b2a4, 0, 0, 5.6);

  house(g, -4, -6.5, 0, 0xf1d9b5, 0xb4533c);
  house(g, 0, -6.5, 0, 0xcfe0ea, 0x3d6b8c);
  house(g, 4, -6.5, 0, 0xe9d0dd, 0x7a4d8b);
  house(g, 6.55, 4, -Math.PI / 2, 0xdcebc9, 0x4d7a45);

  // pickup depot: a parcel counter with shelves, left of the pickup cell
  box(g, 0.7, 0.75, 2.1, 0x0f8b84, -5.75, 0.375, 4);
  box(g, 0.85, 0.08, 2.25, 0xf4f1ea, -5.75, 0.79, 4);
  box(g, 1.1, 0.1, 2.4, 0x0a6d68, -5.95, 1.75, 4);
  for (const z of [2.9, 5.1]) box(g, 0.1, 1.75, 0.1, 0x44525a, -6.35, 0.875, z);
  for (const [z, size] of [[3.3, 0.34], [3.9, 0.26], [4.55, 0.4]] as const) box(g, size, size, size, 0xc98b3d, -5.75, 0.83 + size / 2, z);

  fence(g, -5.4, -7.6, -2.6, -7.6);
  fence(g, -1.4, -7.6, 1.4, -7.6);
  fence(g, 2.6, -7.6, 5.4, -7.6);
  fence(g, 7.9, -7.4, 7.9, 2.4);
  for (const [x, z, s] of [[-6.2, -7.3, 1.2], [-2, -6.9, 0.9], [2, -6.9, 1], [6.2, -7, 1.25], [6.5, -4, 1], [6.7, -1.4, 0.85],
    [6.4, 1.2, 1.1], [-6, -3, 0.9], [-6, 0.4, 1.1], [3.2, 6.1, 0.75], [-3.4, 6.1, 0.75]] as const) tree(g, x, z, s);
  for (const [x, z] of [[-5.55, -1.3], [5.6, -2.6]] as const) { // street lamps
    cylinder(g, 0.05, 0.07, 1.9, 0x3a4448, x, 0.95, z);
    add(g, new THREE.SphereGeometry(0.14, 10, 8), 0xffe9a8, x, 1.95, z);
  }
  return g;
}

/* What stands in a blocked cell. The kind is only looks: the backend decides what blocks. */
function obstacle(index: number): THREE.Group {
  const g = new THREE.Group();
  switch (index % 5) {
    case 0: // planter
      box(g, 1.25, 0.45, 1.25, 0x9c6b48, 0, 0.225, 0);
      for (const [x, z] of [[-0.3, -0.25], [0.3, -0.2], [0, 0.3]] as const) add(g, new THREE.IcosahedronGeometry(0.33, 0), 0x3f9b5a, x, 0.68, z);
      break;
    case 1: // bench
      box(g, 1.4, 0.12, 0.5, 0xb07d4f, 0, 0.42, 0);
      box(g, 1.4, 0.45, 0.1, 0xb07d4f, 0, 0.75, -0.24);
      for (const x of [-0.6, 0.6]) box(g, 0.12, 0.42, 0.5, 0x3a4448, x, 0.21, 0);
      break;
    case 2: // wheelie bins
      for (const [x, color] of [[-0.35, 0x2f7d4f], [0.35, 0x35618f]] as const) {
        box(g, 0.55, 0.8, 0.6, color, x, 0.45, 0);
        box(g, 0.62, 0.09, 0.68, 0x263437, x, 0.9, 0);
      }
      break;
    case 3: // hedge
      box(g, 1.45, 0.65, 0.75, 0x2f7d4f, 0, 0.33, 0);
      for (const x of [-0.45, 0.05, 0.5]) add(g, new THREE.IcosahedronGeometry(0.3, 0), 0x3f9b5a, x, 0.7, 0);
      break;
    default: // road barrier
      for (const x of [-0.55, 0.55]) box(g, 0.14, 0.7, 0.4, 0x3a4448, x, 0.35, 0);
      box(g, 1.45, 0.26, 0.1, 0xf26b21, 0, 0.6, 0);
      box(g, 0.4, 0.27, 0.11, 0xf4f1ea, 0, 0.6, 0);
  }
  return g;
}

export interface Neighborhood {
  root: THREE.Group;
  update(mission: MissionStatus | null | undefined): void;
  /* Small movement of the destination marker. */
  animate(seconds: number): void;
}

export function buildNeighborhood(): Neighborhood {
  const root = new THREE.Group();
  root.add(merged(scenery()));

  for (const h of HOUSES) {
    const plate = sign(String(h.number), "#263437", 0.95, 0.95, 128);
    plate.position.set(h.number === 4 ? 6.55 : h.x * CELL, 2.45, h.number === 4 ? 4 : -6.5);
    root.add(plate);
    const decal = new THREE.Mesh(new THREE.PlaneGeometry(0.55, 0.55),
      new THREE.MeshBasicMaterial({ map: label(String(h.number), "#8a8478", 128, 128), transparent: true, opacity: 0.8 }));
    decal.rotation.x = -Math.PI / 2;
    decal.position.set(h.x * CELL, 0.022, h.y * CELL - 0.55);
    root.add(decal);
  }
  const depot = sign("PICKUP", "#0f8b84", 1.6, 0.6, 340);
  depot.position.set(-6.75, 2.45, 4);
  root.add(depot);

  const flat = (color: number, opacity: number, size: number, y: number) => {
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(size, size),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false }));
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.y = y;
    return mesh;
  };
  const zone = new THREE.Group();
  for (let dx = -1; dx <= 1; dx += 1) {
    for (let dy = -1; dy <= 1; dy += 1) {
      const x = PICKUP_CELL.x + dx, y = PICKUP_CELL.y + dy;
      if (Math.abs(x) > 2 || Math.abs(y) > 2) continue;
      const tile = flat(0x17a89a, dx || dy ? 0.2 : 0.45, CELL - 0.14, 0.015);
      world(x, y, tile.position).y = 0.015;
      zone.add(tile);
    }
  }
  root.add(zone);
  const pad = flat(0x35618f, 0.35, 1.4, 0.017); // where the robot starts
  root.add(pad);

  const destination = new THREE.Group();
  const spot = flat(0xf08a24, 0.75, CELL - 0.14, 0.02);
  const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.55, 4), paint(0xf08a24));
  arrow.rotation.x = Math.PI;
  const tag = sign("DELIVER", "#c2630c", 1.5, 0.55, 340);
  tag.position.y = 3.15;
  destination.add(spot, arrow, tag);
  root.add(destination);

  const blocked = new THREE.Group();
  root.add(blocked);
  let drawn = "";

  return {
    root,
    update(mission) {
      const cells = mission?.obstacles ?? [];
      const key = JSON.stringify(cells);
      if (key !== drawn) {
        drawn = key;
        blocked.traverse((o) => { if (o instanceof THREE.Mesh) o.geometry.dispose(); });
        blocked.clear();
        cells.forEach((cell, i) => {
          const item = obstacle(i);
          world(cell.x, cell.y, item.position);
          blocked.add(item);
        });
      }
      const target = mission?.delivery ?? { x: 2, y: -2 };
      world(target.x, target.y, destination.position);
      const done = mission?.package === "delivered";
      (spot.material as THREE.MeshBasicMaterial).color.setHex(done ? 0x2f9e4f : 0xf08a24);
      arrow.visible = tag.visible = !done;
      zone.visible = (mission?.package ?? "at_pickup") === "at_pickup";
    },
    animate(seconds) {
      arrow.position.y = 2.35 + Math.sin(seconds * 3) * 0.14;
      arrow.rotation.y = seconds * 1.2;
    },
  };
}

export function buildParcel(): THREE.Group {
  const g = new THREE.Group();
  box(g, 0.46, 0.32, 0.36, 0xc98b3d, 0, 0, 0);
  box(g, 0.09, 0.325, 0.365, 0xf4e3b8, 0, 0, 0);
  box(g, 0.465, 0.325, 0.05, 0xf4e3b8, 0, 0, 0);
  return g;
}
