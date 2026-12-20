/* The 3D view. It draws what the robot store says (backend or simulator) with its own animation loop, so it does
   not depend on camera inference or React renders. It holds no rules. */
import { useEffect, useRef, useState } from "react";
import { immersiveStore } from "../../immersive/store";
import { cx } from "../../../lib/format";
import * as THREE from "three";
import { MOVE_MS, ROTATE_MS } from "../../../lib/mock/robotMachine";
import { useStore } from "../../../lib/stores/createStore";
import { robotStore } from "../../../lib/stores/stores";
import { preferenceStore } from "../../../lib/stores/ui";
import { Button } from "../../ui/Button";
import { MissionBanner, MissionSummary } from "../MissionOverlay";
import { StopButton } from "../StopControls";
import { useRobotPose } from "../useRobotPose";
import { applyEnvironment } from "./environment";
import { buildHumanoid } from "./humanoid";
import { RobotMotion } from "./motion";
import { renderStats } from "./renderStats";
import { buildNeighborhood, buildParcel, CELL, world } from "./neighborhood";

const LAMP: Record<string, number> = { stopped: 0xef4444, disconnected: 0xef4444, paused: 0xf5a623, idle: 0x9aa7a5 };
const ELEVATION = (50 * Math.PI) / 180; // fixed: "up" on the map is always away from the viewer
const PICKUP_SPOT = { x: -2, y: 2 };

export default function Neighborhood3D({ onFailure }: { onFailure: () => void }) {
  const holder = useRef<HTMLDivElement>(null);
  const [follow, setFollow] = useState(false);
  const [zoom, setZoom] = useState(1);
  const camera = useRef({ follow, zoom });
  useEffect(() => { camera.current = { follow, zoom }; }, [follow, zoom]);
  const { words } = useRobotPose();
  const position = useStore(robotStore, (r) => r.position);
  const heading = useStore(robotStore, (r) => r.heading);
  const immersive = useStore(immersiveStore);

  useEffect(() => {
    const host = holder.current;
    if (!host) return undefined;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true });
    } catch {
      onFailure();
      return undefined;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.domElement.className = "block size-full";
    host.appendChild(renderer.domElement);
    const lost = (event: Event) => { event.preventDefault(); onFailure(); };
    renderer.domElement.addEventListener("webglcontextlost", lost);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xbfe0ee);
    const releaseEnvironment = applyEnvironment(renderer, scene, 0.15);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x6f8f62, 1.7));
    const sun = new THREE.DirectionalLight(0xfff2dd, 1.8);
    sun.position.set(7, 14, 8);
    sun.castShadow = true;
    sun.shadow.mapSize.set(1024, 1024);
    Object.assign(sun.shadow.camera, { left: -11, right: 11, top: 11, bottom: -11, near: 1, far: 40 });
    sun.shadow.bias = -0.002;
    scene.add(sun);

    const town = buildNeighborhood();
    const robot = buildHumanoid();
    robot.root.scale.setScalar(1.45);
    const parcel = buildParcel();
    parcel.scale.setScalar(1.25);
    scene.add(town.root, robot.root, parcel);

    const view = new THREE.PerspectiveCamera(30, 16 / 10, 0.5, 90);
    const aim = new THREE.Vector3(0.1, 0, -0.2), want = new THREE.Vector3();
    let distance = 30, wantDistance = 30, aspect = 16 / 10;
    const resize = () => {
      const width = host.clientWidth || 640, height = host.clientHeight || 400;
      aspect = width / height;
      renderer.setSize(width, height, false);
      view.aspect = aspect;
      view.updateProjectionMatrix();
    };
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(resize);
    observer?.observe(host);
    resize();

    const motion = new RobotMotion(robotStore.get());
    const reduced = () => preferenceStore.get().reducedMotion
      || (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false);
    const sync = () => {
      const r = robotStore.get();
      const level = Math.max(0, Math.min(2, (r.speed ?? 2) - 1));
      motion.set(r, { moveMs: MOVE_MS[level] ?? 750, rotateMs: ROTATE_MS[level] ?? 650, reduce: reduced() });
      robot.lamp(LAMP[r.state] ?? 0x4c8dff);
      town.update(r.mission);
    };
    sync();
    const off = robotStore.subscribe(sync);

    const hands = new THREE.Vector3(), rest = new THREE.Vector3();
    let raf = 0, drawnAt = 0, windowStart = performance.now(), frames = 0, spent = 0;
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      const reduce = reduced();
      const state = robotStore.get().state;
      const quiet = state === "idle" || state === "stopped" || state === "paused";
      if (quiet && now - drawnAt < 30) return; // half rate while nothing happens
      drawnAt = now;

      const frame = motion.frame(now, reduce);
      world(frame.x, frame.y, robot.root.position);
      robot.root.rotation.y = frame.yaw;
      robot.apply(frame);
      host.dataset.anim = frame.anim;
      host.dataset.at = `${frame.x.toFixed(2)},${frame.y.toFixed(2)}`;
      host.dataset.grip = frame.grip.toFixed(2);

      const mission = robotStore.get().mission;
      if (frame.rest === "house") {
        const to = mission?.delivery ?? { x: 2, y: -2 };
        world(to.x, to.y, rest);
        rest.z -= 0.6; // by the door
        if (mission?.destination === 4) rest.set(to.x * CELL + 0.6, 0, to.y * CELL);
      } else {
        const from = mission?.pickup ?? PICKUP_SPOT;
        world(from.x, from.y, rest);
      }
      rest.y = 0.18;
      if (frame.grip > 0) parcel.position.lerpVectors(rest, robot.carryPoint(hands), frame.grip);
      else parcel.position.copy(rest);
      parcel.rotation.y = frame.grip > 0.5 ? frame.yaw : 0;

      town.animate(reduce ? 0 : now / 1000);
      /* Fit the whole map for any shape of viewport, or stay close to the robot. */
      const half = Math.tan((view.fov * Math.PI) / 360);
      const whole = Math.max(8.9 / (half * aspect), 6.9 / half);
      const { follow: close, zoom: factor } = camera.current;
      if (close) want.set(robot.root.position.x, 0.6, robot.root.position.z);
      else want.set(0.1, 0, -0.2);
      wantDistance = (close ? whole * 0.45 : whole) / factor;
      const k = reduce ? 1 : 0.12;
      aim.lerp(want, k);
      distance += (wantDistance - distance) * k;
      view.position.set(aim.x, aim.y + Math.sin(ELEVATION) * distance, aim.z + Math.cos(ELEVATION) * distance);
      view.lookAt(aim);

      const before = performance.now();
      renderer.render(scene, view);
      spent += performance.now() - before;
      frames += 1;
      if (now - windowStart >= 1000) {
        const stats = { fps: Math.round((frames * 1000) / (now - windowStart)), renderMs: Math.round((spent / frames) * 10) / 10,
          calls: renderer.info.render.calls };
        renderStats.set(stats);
        host.dataset.fps = String(stats.fps);
        host.dataset.renderMs = String(stats.renderMs);
        host.dataset.calls = String(stats.calls);
        windowStart = now;
        frames = 0;
        spent = 0;
      }
    };
    raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      off();
      observer?.disconnect();
      renderer.domElement.removeEventListener("webglcontextlost", lost);
      robot.dispose();
      releaseEnvironment();
      scene.traverse((o) => { if (o instanceof THREE.Mesh) o.geometry.dispose(); });
      renderer.dispose();
      renderer.domElement.remove();
      renderStats.set(null);
    };
  }, [onFailure]);

  return (
    <div className={cx("relative", immersive && "h-full")} data-testid="delivery-stage">
      <div className={immersive ? "pointer-events-none relative z-10 mx-auto max-w-2xl px-3 pt-16 [&>*]:pointer-events-auto" : undefined}>
        <MissionBanner />
        <MissionSummary />
      </div>
      <div ref={holder} role="img" data-testid="viewport-3d"
        aria-label={`3D neighborhood. Robot at column ${position.x}, row ${position.y}, facing ${heading}. ${words}.`}
        className={immersive ? "absolute inset-0 size-full" : "h-[min(68vh,40rem)] min-h-64 w-full max-sm:h-72"} />
      <div className={cx("absolute left-3 flex gap-1.5 whitespace-nowrap text-sm max-sm:left-1", immersive ? "top-16 max-sm:top-14" : "bottom-3 max-sm:bottom-1")} role="group" aria-label="Camera view">
        <Button aria-pressed={!follow} onClick={() => setFollow(false)}>Map</Button>
        <Button aria-pressed={follow} onClick={() => setFollow(true)}>Follow</Button>
        <Button className="min-w-11 px-0" aria-label="Zoom out" onClick={() => setZoom((z) => Math.max(0.7, z / 1.2))}>−</Button>
        <Button className="min-w-11 px-0" aria-label="Zoom in" onClick={() => setZoom((z) => Math.min(1.8, z * 1.2))}>+</Button>
      </div>
      {!immersive && <div className="absolute bottom-3 right-3 max-md:hidden"><StopButton /></div>}{/* phones have it in the bottom bar; immersive mode has its own */}
    </div>
  );
}
