/* The Robot Controls stage: the same 3D humanoid used everywhere else, standing on a five-by-five floor. It draws
   from the robot's reported status (the backend's, or the simulator's), so it can never disagree with the controls. */
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { MOVE_MS, ROTATE_MS } from "../../../lib/mock/robotMachine";
import { robotStore } from "../../../lib/stores/stores";
import { preferenceStore } from "../../../lib/stores/ui";
import { applyEnvironment } from "./environment";
import { buildHumanoid } from "./humanoid";
import { RobotMotion } from "./motion";
import { renderStats } from "./renderStats";

const CELL = 1.38; // world units per grid cell: one walk cycle covers one cell
const REACH = 2; // the robot walks cells -2..2 in both directions
const FRAME_MS = 33; // half rate whenever nothing is moving (kind to integrated graphics)
const LAMP: Record<string, number> = { stopped: 0xef4444, disconnected: 0xef4444, paused: 0xf5a623, idle: 0x9aa7a5 };

const token = (host: HTMLElement, name: string, fallback: string) => getComputedStyle(host).getPropertyValue(name).trim() || fallback;

export default function HumanoidStage({ onFailure }: { onFailure: () => void }) {
  const holder = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const host = holder.current;
    if (!host) return undefined;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    } catch {
      onFailure();
      return undefined;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.25));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.setClearColor(0x000000, 0);
    renderer.domElement.className = "block size-full";
    host.appendChild(renderer.domElement);
    const lost = (event: Event) => { event.preventDefault(); onFailure(); };
    renderer.domElement.addEventListener("webglcontextlost", lost);

    const scene = new THREE.Scene();
    const releaseEnvironment = applyEnvironment(renderer, scene, 0.7);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x445459, 0.55));
    const key = new THREE.DirectionalLight(0xfff3e4, 2.2);
    key.position.set(3, 6, 5);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    const span = REACH * CELL + 3;
    Object.assign(key.shadow.camera, { left: -span, right: span, top: span, bottom: -span, near: 1, far: 22 });
    key.shadow.bias = -0.002;
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x9cc4ff, 1.2);
    rim.position.set(-3, 3, -4);
    scene.add(rim);

    /* The floor: a soft tile and a faint line at every cell edge. Colours come from the theme and follow it. */
    const size = (REACH * 2 + 1) * CELL;
    const tile = new THREE.Mesh(new THREE.PlaneGeometry(size, size), new THREE.MeshStandardMaterial({ roughness: 0.9, transparent: true, opacity: 0.72 }));
    tile.rotation.x = -Math.PI / 2;
    tile.receiveShadow = true;
    const lines = new THREE.GridHelper(size, REACH * 2 + 1, 0xffffff, 0xffffff);
    lines.position.y = 0.004;
    const lineMaterial = lines.material as THREE.LineBasicMaterial;
    lineMaterial.transparent = true;
    lineMaterial.opacity = 0.55;
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(size * 2.4, size * 2.4), new THREE.ShadowMaterial({ opacity: 0.18 }));
    halo.rotation.x = -Math.PI / 2;
    halo.position.y = -0.002;
    halo.receiveShadow = true;
    scene.add(halo, tile, lines);

    const robot = buildHumanoid();
    scene.add(robot.root);
    const accent = new THREE.Color();
    const paint = () => {
      (tile.material as THREE.MeshStandardMaterial).color.set(token(host, "--color-surface", "#ffffff"));
      lineMaterial.color.set(token(host, "--color-border-strong", "#6c7a96"));
      accent.set(token(host, "--color-primary", "#4c8dff"));
      sync();
    };

    const view = new THREE.PerspectiveCamera(30, 16 / 10, 0.5, 60);
    let distance = 9;
    const resize = () => {
      const width = host.clientWidth || 640, height = host.clientHeight || 400;
      renderer.setSize(width, height, false);
      view.aspect = width / height;
      view.updateProjectionMatrix();
      const half = Math.tan((view.fov * Math.PI) / 360);
      distance = Math.max(3.6 / (half * view.aspect), 2.4 / half); // the robot and a few cells around it, on any shape of stage
    };
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(resize);
    observer?.observe(host);
    resize();

    const motion = new RobotMotion(robotStore.get());
    const reduced = () => preferenceStore.get().reducedMotion || (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false);
    function sync() {
      const r = robotStore.get();
      const level = Math.max(0, Math.min(2, (r.speed ?? 2) - 1));
      motion.set(r, { moveMs: MOVE_MS[level] ?? 750, rotateMs: ROTATE_MS[level] ?? 650, reduce: reduced() });
      robot.lamp(LAMP[r.state] ?? accent.getHex());
    }
    const off = robotStore.subscribe(sync);
    paint();
    const theme = new MutationObserver(paint);
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "data-accent"] });

    let visible = true;
    const watcher = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver(([e]) => { visible = !!e?.isIntersecting; });
    watcher?.observe(host);

    const aim = new THREE.Vector3();
    const where = new THREE.Vector3();
    let raf = 0, drawnAt = 0, windowStart = performance.now(), frames = 0, spent = 0;
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      if (document.hidden || !visible) return;
      const reduce = reduced();
      const state = robotStore.get().state;
      const quiet = state === "idle" || state === "stopped" || state === "paused" || state === "disconnected";
      if (quiet && now - drawnAt < FRAME_MS) return;
      drawnAt = now;

      const frame = motion.frame(now, reduce);
      where.set(frame.x * CELL, 0, frame.y * CELL);
      robot.root.position.copy(where);
      robot.root.rotation.y = frame.yaw;
      robot.apply(frame);
      if (!reduce && frame.anim === "idle") robot.idle(now / 1000);
      host.dataset.anim = frame.anim;
      host.dataset.at = `${frame.x.toFixed(2)},${frame.y.toFixed(2)}`;

      /* The camera drifts a third of the way towards the robot, so the floor stays in view and the walk reads clearly. */
      aim.lerp(where.multiplyScalar(0.35).setY(0.7), reduce ? 1 : 0.1);
      view.position.set(aim.x, aim.y + distance * 0.5, aim.z + distance * 0.87);
      view.lookAt(aim);

      const before = performance.now();
      renderer.render(scene, view);
      spent += performance.now() - before;
      frames += 1;
      if (now - windowStart >= 1000) {
        renderStats.set({ fps: Math.round((frames * 1000) / (now - windowStart)), renderMs: Math.round((spent / frames) * 10) / 10,
          calls: renderer.info.render.calls });
        windowStart = now;
        frames = 0;
        spent = 0;
      }
    };
    raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      off();
      theme.disconnect();
      observer?.disconnect();
      watcher?.disconnect();
      renderer.domElement.removeEventListener("webglcontextlost", lost);
      robot.dispose();
      releaseEnvironment();
      scene.traverse((o) => {
        if (o instanceof THREE.Mesh || o instanceof THREE.LineSegments) {
          o.geometry.dispose();
          for (const material of Array.isArray(o.material) ? o.material : [o.material]) (material as THREE.Material).dispose();
        }
      });
      renderer.dispose();
      renderer.domElement.remove();
      renderStats.set(null);
    };
  }, [onFailure]);

  return <div ref={holder} role="img" aria-label="3D view of the Gestro humanoid" data-testid="humanoid-stage" className="size-full" />;
}
