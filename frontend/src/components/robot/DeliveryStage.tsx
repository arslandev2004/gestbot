/* A lightweight 2.5D delivery floor in plain SVG: no 3D library, no images. The robot is drawn from the robot
   store (position, heading, state). Its motion is a small requestAnimationFrame loop that writes straight to the
   SVG, runs only while something moves, and does not depend on webcam inference or React renders. */
import { useEffect, useRef, useState } from "react";
import { MOVE_MS, ROTATE_MS } from "../../lib/mock/robotMachine";
import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";
import type { Heading, MissionStatus, RobotState } from "../../types/api";
import { MissionBanner, MissionStrip, MissionSummary } from "./MissionOverlay";
import { ReleaseNotice } from "./StopControls";
import { useRobotPose } from "./useRobotPose";

/* ---- geometry: world units are grid cells; the floor is seen from above and slightly tilted ---- */
const CW = 72, CH = 44, K = CH / CW;           // cell width, cell height on screen, ground squash
const FLOOR_TOP = 100, CX = 350;               // screen position of the floor's top edge and centre line
export const HALF = 3;                         // the floor is 7 x 7 cells; the robot can use the inner 5 x 5
const REACH = 2;
export const toScreen = (x: number, y: number) => ({ sx: CX + x * CW, sy: FLOOR_TOP + (y + HALF + 0.5) * CH });
export const HEADING_DEG: Record<Heading, number> = { right: 0, down: 90, left: 180, up: 270 };
export const PICKUP = { x: -2, y: 2 }, DELIVERY = { x: 2, y: -2 };

/* The nearest equivalent angle, so a turn from "up" (270) to "right" (0) goes 90 degrees, not back 270. */
export function unwrap(current: number, target: number): number {
  return current + (((target - current + 540) % 360) - 180);
}
const ease = (t: number) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

const LAMP: Record<RobotState, string> = {
  idle: "#9aa7a5", active: "#4c8dff", moving: "#4c8dff", rotating: "#4c8dff", happy: "#f5c542", disappointed: "#7c8cff",
  celebrating: "#f5c542", dancing: "#ff7ac6", attention: "#f59e42", greeting: "#f5c542", paused: "#f5a623", stopped: "#ef4444", disconnected: "#ef4444",
};
const BUBBLE: Partial<Record<RobotState, string>> = {
  greeting: "Hello!", happy: "Happy", celebrating: "Celebrate!", dancing: "Dance", disappointed: "Sad", attention: "Yes?",
};

/* ---- the scene ---- */
function Tile({ x, y }: { x: number; y: number }) {
  const { sx, sy } = toScreen(x, y);
  const inner = Math.abs(x) <= REACH && Math.abs(y) <= REACH;
  const alt = (x + y) % 2 === 0;
  return <rect x={sx - CW / 2} y={sy - CH / 2} width={CW} height={CH}
    fill={inner ? (alt ? "#e7e4dc" : "#dedbd2") : (alt ? "#9ba3a0" : "#929a97")} />;
}

function Box({ x, y, w = 50, d = 34, h = 30, top, side, front }: { x: number; y: number; w?: number; d?: number; h?: number; top: string; side: string; front: string }) {
  const { sx, sy } = toScreen(x, y);
  const dy = d * K;
  return (
    <g transform={`translate(${sx} ${sy})`}>
      <ellipse cx="0" cy={dy / 2 + 2} rx={w / 2 + 4} ry={dy / 2 + 3} fill="#000" opacity="0.14" />
      <rect x={-w / 2} y={dy / 2 - h} width={w} height={h} fill={front} />
      <path d={`M${w / 2} ${dy / 2 - h}l8 -${dy * 0.5}v${h}l-8 ${dy * 0.5}z`} fill={side} />
      <path d={`M${-w / 2} ${dy / 2 - h}h${w}l8 -${dy * 0.5}h${-w}z`} fill={top} />
    </g>
  );
}

function Shelf({ x, y }: { x: number; y: number }) {
  const { sx, sy } = toScreen(x, y);
  return (
    <g>
      <Box x={x} y={y} w={54} d={36} h={46} top="#6b7a80" side="#44525a" front="#56666d" />
      {[0, 1, 2].map((i) => <rect key={i} x={sx - 24} y={sy + 6 - 40 + i * 14} width="48" height="3" fill="#2f3b41" />)}
      <rect x={sx - 20} y={sy - 30} width="14" height="10" fill="#d9a441" />
      <rect x={sx + 2} y={sy - 16} width="16" height="10" fill="#c4533f" />
    </g>
  );
}

function Plant({ x, y }: { x: number; y: number }) {
  const { sx, sy } = toScreen(x, y);
  return (
    <g>
      <ellipse cx={sx} cy={sy + 10} rx="16" ry="6" fill="#000" opacity="0.14" />
      <rect x={sx - 9} y={sy - 2} width="18" height="14" rx="3" fill="#b5651d" />
      <circle cx={sx} cy={sy - 10} r="13" fill="#3f9b5a" /><circle cx={sx - 8} cy={sy - 4} r="9" fill="#4fb36b" /><circle cx={sx + 8} cy={sy - 5} r="9" fill="#357f4a" />
    </g>
  );
}

function Cone({ x, y }: { x: number; y: number }) {
  const { sx, sy } = toScreen(x, y);
  return (
    <g>
      <ellipse cx={sx} cy={sy + 12} rx="13" ry="5" fill="#000" opacity="0.14" />
      <path d={`M${sx - 12} ${sy + 12}L${sx - 4} ${sy - 18}h8l8 30z`} fill="#f26b21" /><path d={`M${sx - 8} ${sy - 2}h16l2 8h-20z`} fill="#fff" opacity="0.9" />
      <rect x={sx - 15} y={sy + 10} width="30" height="5" rx="2" fill="#c9511a" />
    </g>
  );
}

/* Pickup zone: every cell within reach of the package (teal). Delivery spot: the one cell that counts (orange).
   The zone of the current objective pulses; a finished delivery turns green. */
function Zones({ mission }: { mission: MissionStatus | null | undefined }) {
  const pickup = mission?.pickup ?? PICKUP, delivery = mission?.delivery ?? DELIVERY;
  const radius = mission?.pickup_radius ?? 1;
  const stage = mission?.package ?? "at_pickup";
  const cells = [];
  for (let dy = -radius; dy <= radius; dy += 1) for (let dx = -radius; dx <= radius; dx += 1) {
    const cx = pickup.x + dx, cy = pickup.y + dy;
    if (Math.abs(cx) > REACH || Math.abs(cy) > REACH) continue;
    const { sx, sy } = toScreen(cx, cy);
    cells.push(<rect key={`${cx},${cy}`} x={sx - CW / 2 + 2} y={sy - CH / 2 + 2} width={CW - 4} height={CH - 4} rx="4" fill="#2fa597" opacity={dx === 0 && dy === 0 ? 0.55 : 0.28} />);
  }
  const p = toScreen(pickup.x, pickup.y), d = toScreen(delivery.x, delivery.y);
  const done = stage === "delivered";
  const pulse = (on: boolean) => (on ? "motion-safe:animate-pulse" : "");
  return (
    <g aria-hidden>
      <g data-testid="pad-pickup" data-active={stage === "at_pickup"} className={pulse(stage === "at_pickup")}>
        {cells}
        <rect x={p.sx - CW / 2 + 2} y={p.sy - CH / 2 + 2} width={CW - 4} height={CH - 4} rx="4" fill="none" stroke="#1f7f74" strokeWidth="3" strokeDasharray="6 4" />
        <text x={p.sx} y={p.sy + CH / 2 - 6} textAnchor="middle" fontSize="11" fontWeight="800" fill="#12433d" letterSpacing="1">PICKUP</text>
      </g>
      <g data-testid="pad-delivery" data-active={stage === "on_robot"} className={pulse(stage === "on_robot")}>
        <rect x={d.sx - CW / 2 + 2} y={d.sy - CH / 2 + 2} width={CW - 4} height={CH - 4} rx="4" fill={done ? "#3fae5f" : "#e8892f"} opacity="0.7" />
        <rect x={d.sx - CW / 2 + 2} y={d.sy - CH / 2 + 2} width={CW - 4} height={CH - 4} rx="4" fill="none" stroke={done ? "#1f7a3a" : "#a95a12"} strokeWidth="3" strokeDasharray="6 4" />
        <text x={d.sx} y={d.sy + CH / 2 - 6} textAnchor="middle" fontSize="11" fontWeight="800" fill="#4a2a07" letterSpacing="1">{done ? "DELIVERED" : "DELIVERY"}</text>
      </g>
    </g>
  );
}

function PackageShape({ delivered }: { delivered: boolean }) {
  return (
    <>
      <ellipse cx="0" cy="7" rx="17" ry="7" fill="#000" opacity="0.2" />
      <rect x="-14" y="-16" width="28" height="20" fill="#c98b3d" />
      <path d="M14 -16l7 -6v20l-7 6z" fill="#a26d27" />
      <path d="M-14 -16h28l7 -6h-28z" fill="#e3a859" />
      <path d="M-2 -16h4v20h-4z" fill="#f4e3b8" /><path d="M-2 -16l7 -6h4l-7 6z" fill="#f4e3b8" />
      {delivered && <g transform="translate(0 -32)"><circle r="9" fill="#2f9e4f" stroke="#fff" strokeWidth="2" /><path d="M-4 0l3 3l5 -6" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></g>}
    </>
  );
}

/* A crate or cart standing in the robot's way. */
function Obstacle({ x, y }: { x: number; y: number }) {
  const { sx, sy } = toScreen(x, y);
  return (
    <g data-testid="obstacle" data-x={x} data-y={y}>
      <Box x={x} y={y} w={46} d={30} h={26} top="#aab4bb" side="#6c7882" front="#8895a0" />
      <path d={`M${sx - 23} ${sy + 15 - 26}h46v6h-46z`} fill="#f2c230" opacity="0.9" />
      <path d={`M${sx - 23} ${sy + 15 - 14}h46v5h-46z`} fill="#f2c230" opacity="0.9" />
    </g>
  );
}

function Scene() {
  const tiles = [];
  for (let y = -HALF; y <= HALF; y += 1) for (let x = -HALF; x <= HALF; x += 1) tiles.push(<Tile key={`${x},${y}`} x={x} y={y} />);
  const left = CX - (HALF + 0.5) * CW, right = CX + (HALF + 0.5) * CW, bottom = FLOOR_TOP + (2 * HALF + 1) * CH;
  const lane = FLOOR_TOP + (HALF + 0.5) * CH;
  return (
    <g aria-hidden>
      <rect x="0" y="0" width="700" height="440" fill="#2b3638" />
      {/* back wall */}
      <rect x={left - 14} y={FLOOR_TOP - 78} width={right - left + 28} height="80" fill="#cfd6d4" />
      <rect x={left - 14} y={FLOOR_TOP - 6} width={right - left + 28} height="8" fill="#8a9794" />
      {[0, 1, 2, 3].map((i) => <rect key={i} x={left + 38 + i * 122} y={FLOOR_TOP - 62} width="70" height="38" rx="3" fill="#a8c7d6" stroke="#8a9794" strokeWidth="3" />)}
      <rect x={CX - 30} y={FLOOR_TOP - 70} width="60" height="68" rx="3" fill="#6c7a80" /><text x={CX} y={FLOOR_TOP - 40} textAnchor="middle" fontSize="9" fontWeight="700" fill="#e9eeed" letterSpacing="1">DOCK</text>
      <rect x={left - 14} y={FLOOR_TOP - 78} width="14" height={bottom - FLOOR_TOP + 80} fill="#bfc8c6" /><rect x={right} y={FLOOR_TOP - 78} width="14" height={bottom - FLOOR_TOP + 80} fill="#bfc8c6" />
      {tiles}
      {/* corridor: edge of the robot's 5 x 5 area, and a centre lane */}
      <rect x={CX - (REACH + 0.5) * CW} y={FLOOR_TOP + (HALF - REACH) * CH} width={(2 * REACH + 1) * CW} height={(2 * REACH + 1) * CH} fill="none" stroke="#f2c230" strokeWidth="3" />
      <line x1={CX - REACH * CW} x2={CX + REACH * CW} y1={lane} y2={lane} stroke="#fff" strokeOpacity="0.7" strokeWidth="2" strokeDasharray="10 8" />
      <line y1={FLOOR_TOP + (HALF - REACH + 0.5) * CH} y2={FLOOR_TOP + (HALF + REACH + 0.5) * CH} x1={CX} x2={CX} stroke="#fff" strokeOpacity="0.7" strokeWidth="2" strokeDasharray="10 8" />
      {/* back row and side columns: behind or beside the robot, never in its way */}
      <Shelf x={-2} y={-3} /><Shelf x={-1} y={-3} /><Shelf x={1} y={-3} /><Plant x={3} y={-3} /><Plant x={-3} y={-3} />
      <Shelf x={-3} y={-1} /><Shelf x={-3} y={0} /><Box x={3} y={-1} top="#d9a441" side="#a67c2c" front="#c4902f" /><Box x={3} y={0} w={46} top="#d9a441" side="#a67c2c" front="#c4902f" h={40} />
      <Cone x={-3} y={2} /><Cone x={3} y={1} />
    </g>
  );
}

/* In front of the robot: drawn after it, so it can overlap it correctly. */
function Foreground() {
  return <g aria-hidden><Box x={-1} y={3} w={46} h={24} top="#d9a441" side="#a67c2c" front="#c4902f" /><Plant x={3} y={3} /><Plant x={-3} y={3} /><Cone x={1} y={3} /></g>;
}

/* ---- the robot: a wheeled delivery robot with a package tray, drawn in layers so it turns in 3D ---- */
const L = 56, W = 40;
function mix(a: number[], b: number[], t: number) { return `rgb(${a.map((v, i) => Math.round(v + ((b[i] ?? v) - v) * t)).join(",")})`; }
const Layer = ({ z, children }: { z: number; children: React.ReactNode }) => <g transform={`translate(0 ${-z})`}><g transform={`scale(1 ${K})`}>{children}</g></g>;

function RobotBody() {
  const body = [];
  for (let i = 0; i < 8; i += 1) {
    body.push(<Layer key={i} z={7 + i * 1.6}><rect x={-L / 2} y={-W / 2} width={L} height={W} rx="9" fill={mix([34, 96, 104], [70, 170, 176], i / 7)} /></Layer>);
  }
  return (
    <>
      <Layer z={0}><rect x={-L / 2 - 4} y={-W / 2 - 3} width={L + 8} height={W + 6} rx="12" fill="#000" opacity="0.2" /></Layer>
      {[0, 2.5].map((z) => (
        <Layer key={z} z={z}>
          {([[-1, -1], [-1, 1], [1, -1], [1, 1]] as const).map(([a, b]) => (
            <rect key={`${a}${b}`} x={a * (L / 2 - 8) - 8} y={b * (W / 2) - 4 + (b > 0 ? 1 : -1)} width="16" height="8" rx="3" fill={z ? "#3a4448" : "#222a2d"} />
          ))}
        </Layer>
      ))}
      {body}
      {/* package tray: raised plate with a lip */}
      <Layer z={21}><rect x={-L / 2 + 7} y={-W / 2 + 4} width={L - 14} height={W - 8} rx="5" fill="#2f3b41" /></Layer>
      <Layer z={23}><rect x={-L / 2 + 9} y={-W / 2 + 6} width={L - 18} height={W - 12} rx="4" fill="#e9eeed" stroke="#9aa7a5" strokeWidth="1.5" /></Layer>
      {/* front lights */}
      <Layer z={13}><circle cx={L / 2 - 1} cy={-W / 4} r="3" fill="#bff7f1" /><circle cx={L / 2 - 1} cy={W / 4} r="3" fill="#bff7f1" /></Layer>
      <Layer z={20}><path d={`M${L / 2 - 10} ${-4}l8 4l-8 4z`} fill="#bff7f1" /></Layer>
    </>
  );
}

export function DeliveryStage({ className }: { className?: string }) {
  const { words } = useRobotPose();
  const state = useStore(robotStore, (r) => r.state);
  const x = useStore(robotStore, (r) => r.position.x);
  const y = useStore(robotStore, (r) => r.position.y);
  const heading = useStore(robotStore, (r) => r.heading);
  const speed = useStore(robotStore, (r) => r.speed);
  const muted = useStore(robotStore, (r) => r.muted);
  const mission = useStore(robotStore, (r) => r.mission ?? null);
  const stage = mission?.package ?? "at_pickup";
  const mover = useRef<SVGGElement>(null);
  const crate = useRef<SVGGElement>(null);
  const turner = useRef<SVGGElement>(null);
  const [initial] = useState(() => ({ ...robotStore.get().position, a: HEADING_DEG[robotStore.get().heading] }));

  useEffect(() => {
    const reduce = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const now = () => performance.now();
    const m = { x: initial.x, y: initial.y, a: initial.a, fx: initial.x, fy: initial.y, fa: initial.a, tx: initial.x, ty: initial.y, ta: initial.a,
      pt0: 0, pdur: 0, at0: 0, adur: 0, frozen: false, frozenAt: 0, raf: 0,
      pkg: robotStore.get().mission?.package ?? "at_pickup", px: 0, py: 0, kx: 0, ky: 0, k0: 0, kdur: 0 };
    /* Where the package should be: on the pad, or on the robot's tray (so it travels with it). */
    const pkgTarget = () => {
      const r = robotStore.get().mission;
      if (m.pkg === "on_robot") { const o = toScreen(m.x, m.y); return { x: o.sx, y: o.sy - 30 }; }
      const o = m.pkg === "delivered" ? toScreen((r?.delivery ?? DELIVERY).x, (r?.delivery ?? DELIVERY).y)
        : toScreen((r?.pickup ?? PICKUP).x, (r?.pickup ?? PICKUP).y);
      return { x: o.sx + (m.pkg === "delivered" ? -16 : 0), y: o.sy + (m.pkg === "delivered" ? -10 : -2) };
    };
    const drawPackage = (t: number) => {
      const target = pkgTarget();
      const p = m.kdur > 0 ? Math.min(1, (t - m.k0) / m.kdur) : 1;
      const e = ease(p);
      m.px = m.kx + (target.x - m.kx) * e;
      m.py = m.ky + (target.y - m.ky) * e - Math.sin(Math.PI * p) * 34 * (m.kdur > 0 ? 1 : 0); // a small arc
      crate.current?.setAttribute("transform", `translate(${m.px.toFixed(1)} ${m.py.toFixed(1)})`);
      if (p >= 1) { m.kx = target.x; m.ky = target.y; m.kdur = 0; }
      return p < 1;
    };
    const draw = () => {
      const { sx, sy } = toScreen(m.x, m.y);
      mover.current?.setAttribute("transform", `translate(${sx.toFixed(1)} ${sy.toFixed(1)})`);
      turner.current?.setAttribute("transform", `rotate(${m.a.toFixed(1)})`);
      if (drawPackage(now())) m.raf = m.raf || requestAnimationFrame(frame);
    };
    const frame = () => {
      m.raf = 0;
      if (m.frozen) return;
      const t = now();
      const p = m.pdur > 0 ? Math.min(1, (t - m.pt0) / m.pdur) : 1;
      const q = m.adur > 0 ? Math.min(1, (t - m.at0) / m.adur) : 1;
      m.x = m.fx + (m.tx - m.fx) * p; m.y = m.fy + (m.ty - m.fy) * p; // linear: held steps join up
      m.a = m.fa + (m.ta - m.fa) * ease(q);
      draw();
      if ((p < 1 || q < 1) && !m.raf) m.raf = requestAnimationFrame(frame);
    };
    const kick = () => { if (!m.raf && !m.frozen) m.raf = requestAnimationFrame(frame); };
    const sync = () => {
      const r = robotStore.get();
      /* A pause freezes the picture. A stop does too when there is no backend mission; with one, the backend has
         cancelled the movement and moved the robot back, so it drives back to where it truly is. */
      const halted = r.state === "paused" || (!r.mission && (r.state === "stopped" || r.state === "disconnected"));
      const settling = !!r.mission && (r.state === "stopped" || r.state === "disconnected");
      if (halted && !m.frozen) { m.frozen = true; m.frozenAt = now(); cancelAnimationFrame(m.raf); m.raf = 0; }
      if (!halted && m.frozen) { const gap = now() - m.frozenAt; m.pt0 += gap; m.at0 += gap; m.frozen = false; }
      const level = Math.max(0, Math.min(2, (r.speed ?? 2) - 1));
      const ta = unwrap(m.ta, HEADING_DEG[r.heading]);
      if (r.position.x !== m.tx || r.position.y !== m.ty) {
        m.fx = m.x; m.fy = m.y; m.tx = r.position.x; m.ty = r.position.y; m.pt0 = now(); m.pdur = reduce ? 0 : settling ? 350 : (MOVE_MS[level] ?? 1600);
      }
      if (Math.round(ta - m.ta) !== 0) {
        m.fa = m.a; m.ta = ta; m.at0 = now(); m.adur = reduce ? 0 : settling ? 350 : (ROTATE_MS[level] ?? 1000) * Math.max(1, Math.round(Math.abs(ta - m.fa) / 90));
      }
      const pkg = r.mission?.package ?? "at_pickup";
      if (pkg !== m.pkg) { m.kx = m.px; m.ky = m.py; m.pkg = pkg; m.k0 = now(); m.kdur = reduce ? 0 : 480; }
      kick();
    };
    { const t0 = pkgTarget(); m.px = m.kx = t0.x; m.py = m.ky = t0.y; }
    draw();
    sync();
    const off = robotStore.subscribe(sync);
    return () => { off(); cancelAnimationFrame(m.raf); };
  }, [initial]);

  const lamp = LAMP[state];
  const bubble = BUBBLE[state];
  return (
    <>
      <div className={`relative ${className ?? ""}`} data-testid="delivery-stage">
        <MissionBanner />
        <MissionSummary />
        <svg viewBox="78 14 544 416" role="img" className="block h-auto w-full"
          aria-label={`Delivery floor. Robot at column ${x}, row ${y}, facing ${heading}. ${words}.`}>
          <Scene />
          <Zones mission={mission} />
          {(mission?.obstacles ?? []).filter((o) => o.y <= y).map((o) => <Obstacle key={`${o.x},${o.y}`} x={o.x} y={o.y} />)}
          <g ref={mover} data-testid="robot-position" data-x={x} data-y={y} data-heading={heading}>
            <g ref={turner}><RobotBody /></g>
            {/* status mast: does not turn with the body */}
            <g transform="translate(0 -38)">
              <rect x="-1.5" y="0" width="3" height="14" fill="#44525a" />
              <circle cx="0" cy="-2" r="6" fill={lamp} stroke="#243030" strokeWidth="1.5" />
              {state === "moving" || state === "rotating" ? <circle cx="0" cy="-2" r="10" fill={lamp} opacity="0.25" /> : null}
            </g>
            {bubble && (
              <g transform="translate(0 -62)"><rect x="-34" y="-14" width="68" height="22" rx="11" fill="#fff" stroke="#243030" strokeWidth="1.5" />
                <text x="0" y="1" textAnchor="middle" fontSize="12" fontWeight="700" fill="#243030">{bubble}</text></g>
            )}
          </g>
          {(mission?.obstacles ?? []).filter((o) => o.y > y).map((o) => <Obstacle key={`${o.x},${o.y}`} x={o.x} y={o.y} />)}
          <g ref={crate} data-testid="package" data-place={stage}><PackageShape delivered={stage === "delivered"} /></g>
          <Foreground />
        </svg>
      </div>
      <MissionStrip />
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
        <p>State: <strong data-testid="robot-state">{words}</strong></p>
        <p className="flex flex-wrap items-center gap-3 text-muted tabular-nums">
          <span>Facing {heading}</span><span>Speed {speed} of 3</span>
          <span data-testid="robot-cell">Cell {x}, {y}</span>
          {muted && <span className="font-semibold text-warning">Muted</span>}
        </p>
      </div>
      <ReleaseNotice />
    </>
  );
}
