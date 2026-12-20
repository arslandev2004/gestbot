/* The Overview's humanoid: drawn straight onto the page (transparent canvas, no picture behind it). It greets the
   visitor, glances at the pointer and plays gesture previews on request. No camera and no recognition are involved. */
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { poseArm, sideFor } from "../../components/robot/three/armPose";
import { applyEnvironment } from "../../components/robot/three/environment";
import { buildHumanoid } from "../../components/robot/three/humanoid";
import { preferenceStore } from "../../lib/stores/ui";
import { findEntry } from "../imitation/registry";
import { Player, REST } from "../imitation/pose";

export interface HeroPreview { id: string; label: string }
export const HERO_PREVIEWS: HeroPreview[] = [
  { id: "class_12", label: "Wave" }, { id: "peace", label: "Peace" }, { id: "like", label: "Thumbs up" },
  { id: "ok", label: "OK" }, { id: "palm", label: "Open palm" },
];

export interface HeroRequest { id: string | null; nonce: number }
const FRAME_MS = 45; // thirty frames a second is plenty for a greeting, and kind to an integrated GPU
const STILL = { bend: 0, nod: 0, turnHead: 0, sway: 0, lift: 0, legL: 0, legR: 0, kneeL: 0, kneeR: 0,
  armL: 0, armR: 0, elbowL: 0.12, elbowR: 0.12, outL: 0.1, outR: 0.1 };

export default function HeroRobot({ request, onFailure }: { request: HeroRequest; onFailure: () => void }) {
  const holder = useRef<HTMLDivElement>(null);
  const player = useRef(new Player());
  const want = useRef(request);
  useEffect(() => { want.current = request; }, [request]);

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
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.shadowMap.enabled = true;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.setClearColor(0x000000, 0);
    renderer.domElement.className = "block size-full";
    host.appendChild(renderer.domElement);
    const lost = (event: Event) => { event.preventDefault(); onFailure(); };
    renderer.domElement.addEventListener("webglcontextlost", lost);

    const scene = new THREE.Scene();
    const releaseEnvironment = applyEnvironment(renderer, scene, 0.8);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x445459, 0.5));
    const key = new THREE.DirectionalLight(0xfff3e4, 2.3);
    key.position.set(2.4, 4.2, 4.6);
    key.castShadow = true;
    key.shadow.mapSize.set(512, 512);
    Object.assign(key.shadow.camera, { left: -1.5, right: 1.5, top: 2.6, bottom: -0.5, near: 1, far: 12 });
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x9cc4ff, 1.4);
    rim.position.set(-3, 2.6, -3);
    scene.add(rim);
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(8, 8), new THREE.ShadowMaterial({ opacity: 0.22 }));
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);

    const robot = buildHumanoid({ articulated: true });
    scene.add(robot.root);
    const view = new THREE.PerspectiveCamera(26, 1, 0.1, 30);
    const resize = () => {
      const width = host.clientWidth || 600, height = host.clientHeight || 600;
      renderer.setSize(width, height, false);
      view.aspect = width / height;
      view.updateProjectionMatrix();
      const half = Math.tan((view.fov * Math.PI) / 360);
      const distance = Math.max(0.78 / half, 0.78 / (half * view.aspect)); // head to hips, both arms
      view.position.set(0, 1.62, distance);
      view.lookAt(0, 1.52, 0);
    };
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(resize);
    observer?.observe(host);
    resize();

    const reduced = () => preferenceStore.get().reducedMotion || (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false);
    const look = { x: 0, y: 0 }, aim = { x: 0, y: 0 };
    const onPointer = (event: PointerEvent) => {
      const box = host.getBoundingClientRect();
      aim.x = Math.max(-1, Math.min(1, (event.clientX - (box.left + box.width / 2)) / Math.max(320, window.innerWidth / 2)));
      aim.y = Math.max(-1, Math.min(1, (event.clientY - (box.top + box.height * 0.3)) / Math.max(240, window.innerHeight / 2)));
    };
    window.addEventListener("pointermove", onPointer, { passive: true });

    let visible = true;
    const watcher = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver(([e]) => { visible = !!e?.isIntersecting; });
    watcher?.observe(host);

    const side = sideFor(false); // the arm on the visitor's left, towards the text
    const greeting = findEntry("class_12")?.animation;
    let served = -1, greeted = false, greetedAt = 0;
    let raf = 0, last: number | null = null, lastDraw = 0;
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      if (document.hidden || !visible) { last = null; return; }
      const calm = reduced();
      const dt = last === null ? 0 : Math.min(100, now - last);
      last = now;
      if (!greeted && greeting && !calm && now > 900) { // say hello once, shortly after the page appears
        greeted = true;
        greetedAt = now;
        player.current.play(greeting, true);
      }
      if (greeted && greetedAt && now - greetedAt > 3800 && want.current.nonce === 0) { greetedAt = 0; player.current.reset(); }
      if (want.current.nonce !== served) {
        served = want.current.nonce;
        const entry = findEntry(want.current.id);
        if (entry?.animation) { greeted = true; greetedAt = 0; player.current.play(entry.animation, false); } else player.current.reset();
      }
      const hand = player.current.step(dt);
      const idling = !calm;
      const animating = player.current.phase === "blending" || player.current.phase === "playing";
      if (!idling && !animating && !(player.current.phase !== "rest") && lastDraw !== 0) return;
      if (now - lastDraw < FRAME_MS) return;
      lastDraw = now;
      look.x += (aim.x - look.x) * 0.08;
      look.y += (aim.y - look.y) * 0.08;
      robot.apply({ x: 0, y: 0, yaw: 0, hipY: 0.98, joints: STILL, anim: "idle", grip: 0, rest: "pad" });
      robot.root.rotation.y = calm ? 0 : look.x * 0.18;
      const [active, other] = side === 1 ? [robot.arms.left, robot.arms.right] : [robot.arms.right, robot.arms.left];
      poseArm(active, side, hand);
      other.hand.quaternion.identity();
      other.elbow.rotation.set(-0.15, 0, 0);
      other.shoulder.rotation.set(0, 0, -side * 0.12);
      other.fingers?.apply(REST);
      active.fingers?.apply(hand);
      if (!calm) robot.idle(now / 1000, look);
      renderer.render(scene, view);
    };
    raf = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(raf);
      observer?.disconnect();
      watcher?.disconnect();
      window.removeEventListener("pointermove", onPointer);
      renderer.domElement.removeEventListener("webglcontextlost", lost);
      robot.dispose();
      releaseEnvironment();
      scene.traverse((o) => { if (o instanceof THREE.Mesh) o.geometry.dispose(); });
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [onFailure]);

  return <div ref={holder} role="img" aria-label="The Gestro humanoid" data-testid="hero-robot" className="size-full" />;
}
