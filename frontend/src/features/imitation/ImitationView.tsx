/* The large 3D humanoid. It only plays what it is given: no recognition and no rules here. */
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { poseArm, sideFor } from "../../components/robot/three/armPose";
import { applyEnvironment } from "../../components/robot/three/environment";
import { buildHumanoid } from "../../components/robot/three/humanoid";
import { immersiveStore } from "../../components/immersive/store";
import { useStore } from "../../lib/stores/createStore";
import { preferenceStore } from "../../lib/stores/ui";
import { Player, REST, type Animation } from "./pose";

export interface Request { id: string; animation: Animation | null; nonce: number; once: boolean } // null: back to rest

const IDLE_MS = 200; // breathing and blinking: five redraws a second is enough, and the camera pipeline needs the processor

/* The camera pipeline and this view share one laptop. The humanoid is therefore drawn only when something changed
   (a movement playing, a new pose, a resize) and a little less often while a movement is being captured. */
export default function ImitationView({ request, mirror, frozen, calm = false, ambient = true, tall = false, onFailure }:
  { request: Request; mirror: boolean; frozen: boolean; calm?: boolean; ambient?: boolean; tall?: boolean; onFailure: () => void }) {
  const immersive = useStore(immersiveStore);
  const ambientRef = useRef(ambient); // breathing and blinking, off while the camera needs the processor
  useEffect(() => { ambientRef.current = ambient; }, [ambient]);
  const dirty = useRef(true);
  const quiet = useRef(calm);
  useEffect(() => { quiet.current = calm; }, [calm]);
  const holder = useRef<HTMLDivElement>(null);
  const player = useRef(new Player());
  const mirrored = useRef(mirror);
  useEffect(() => { mirrored.current = mirror; dirty.current = true; }, [mirror]);
  useEffect(() => { player.current.freeze(frozen); dirty.current = true; }, [frozen]);
  useEffect(() => {
    if (request.animation) player.current.play(request.animation, request.once);
    else player.current.reset();
    dirty.current = true;
  }, [request]);

  useEffect(() => {
    const host = holder.current;
    if (!host) return undefined;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      onFailure();
      return undefined;
    }
    renderer.setPixelRatio(1); // a larger ratio only costs the GPU time the camera pipeline needs
    renderer.shadowMap.enabled = true;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.domElement.className = "block size-full";
    host.appendChild(renderer.domElement);
    const lost = (event: Event) => { event.preventDefault(); onFailure(); };
    renderer.domElement.addEventListener("webglcontextlost", lost);

    const scene = new THREE.Scene();
    const releaseEnvironment = applyEnvironment(renderer, scene, 0.7);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x4d5d63, 0.55));
    const sun = new THREE.DirectionalLight(0xfff4e6, 2.2);
    sun.position.set(2.2, 4, 4.5);
    sun.castShadow = true;
    sun.shadow.mapSize.set(512, 512);
    Object.assign(sun.shadow.camera, { left: -1.5, right: 1.5, top: 2.6, bottom: -0.5, near: 1, far: 12 });
    scene.add(sun);
    const rim = new THREE.DirectionalLight(0x9cc4ff, 1.1); // a cool blue edge light from behind
    rim.position.set(-3, 2.5, -3);
    scene.add(rim);
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(6, 6), new THREE.ShadowMaterial({ opacity: 0.28 }));
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = 0.0;
    floor.receiveShadow = true;
    scene.add(floor);
    const robot = buildHumanoid({ articulated: true });
    scene.add(robot.root);
    const still = { bend: 0, nod: 0, turnHead: 0, sway: 0, lift: 0, legL: 0, legR: 0, kneeL: 0, kneeR: 0,
      armL: 0, armR: 0, elbowL: 0.15, elbowR: 0.15, outL: 0.12, outR: 0.12 };

    const view = new THREE.PerspectiveCamera(30, 1, 0.1, 30);
    const resize = () => {
      const width = host.clientWidth || 640, height = host.clientHeight || 480;
      renderer.setSize(width, height, false);
      view.aspect = width / height;
      view.updateProjectionMatrix();
      const half = Math.tan((view.fov * Math.PI) / 360);
      const distance = Math.max(0.72 / half, 0.68 / (half * view.aspect)); // head to hips, both arms
      view.position.set(0, 1.73, distance);
      view.lookAt(0, 1.6, 0);
    };
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(resize);
    observer?.observe(host);
    resize();

    const reduced = () => preferenceStore.get().reducedMotion || (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false);
    let raf = 0, last: number | null = null, windowStart = performance.now(), frames = 0, spent = 0;
    const off = new URLSearchParams(window.location.search).get("render") === "off"; // diagnostic: never draw
    let lastDraw = 0, wasMoving = true, draws = 0;
    let phase = player.current.phase;
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      if (document.hidden || off) { last = null; return; }
      const dt = last === null ? 0 : Math.min(100, now - last);
      last = now;
      const hand = player.current.step(dt); // time always advances; drawing is the expensive part
      const moving = player.current.phase === "blending" || player.current.phase === "playing";
      const changed = player.current.phase !== phase;
      phase = player.current.phase;
      const idling = ambientRef.current && !quiet.current && !reduced() && now - lastDraw >= IDLE_MS;
      if (!dirty.current && !moving && !wasMoving && !changed && !idling) return;
      if (now - lastDraw < (quiet.current ? 66 : 33) && !(idling && !dirty.current && !moving)) return;
      wasMoving = moving;
      dirty.current = false;
      lastDraw = now;
      const side = sideFor(mirrored.current);
      robot.apply({ x: 0, y: 0, yaw: 0, hipY: 0.98, joints: still, anim: "idle", grip: 0, rest: "pad" });
      const [active, idle] = side === 1 ? [robot.arms.left, robot.arms.right] : [robot.arms.right, robot.arms.left];
      poseArm(active, side, hand);
      idle.hand.quaternion.identity();
      idle.elbow.rotation.set(-0.15, 0, 0);
      idle.shoulder.rotation.set(0, 0, -side * 0.12);
      idle.fingers?.apply(REST);
      active.fingers?.apply(hand);
      if (ambientRef.current && !reduced()) robot.idle(now / 1000);
      host.dataset.phase = player.current.phase;

      const before = performance.now();
      renderer.render(scene, view);
      spent += performance.now() - before;
      frames += 1;
      draws += 1;
      host.dataset.draws = String(draws);
      if (now - windowStart >= 1000) {
        host.dataset.fps = String(Math.round((frames * 1000) / (now - windowStart)));
        host.dataset.renderMs = (spent / frames).toFixed(1);
        host.dataset.calls = String(renderer.info.render.calls);
        windowStart = now;
        frames = 0;
        spent = 0;
      }
    };
    raf = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(raf);
      observer?.disconnect();
      renderer.domElement.removeEventListener("webglcontextlost", lost);
      robot.dispose();
      releaseEnvironment();
      scene.traverse((o) => { if (o instanceof THREE.Mesh) o.geometry.dispose(); });
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [onFailure]);

  return (
    <div ref={holder} role="img" aria-label={`3D humanoid showing ${request.animation ? request.id : "the rest pose"}`}
      data-testid="imitation-view" data-gesture={request.animation ? request.id : "rest"}
      className={immersive ? "size-full" : (tall ? "h-[clamp(22rem,calc(100vh-13rem),50rem)] w-full max-sm:h-96" : "h-[clamp(18rem,calc(100vh-24rem),42rem)] w-full max-sm:h-80")}
      style={{ background: "radial-gradient(ellipse at 50% 30%, color-mix(in srgb, var(--color-stage) 55%, white), var(--color-stage) 75%)" }} />
  );
}
