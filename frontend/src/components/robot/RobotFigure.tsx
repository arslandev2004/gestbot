/* "Joint": original artwork. One face and body on every screen; the pose
   changes the eyes, mouth and arms, and CSS adds movement. */
export type Pose =
  | "idle" | "forward" | "rotate" | "paused" | "stopped" | "happy"
  | "disappointed" | "celebrate" | "dance" | "attention" | "confirm" | "greet";

const OPEN = "M78 76v10M122 76v10";
const ARCHES = "M70 84l9-12 9 12M112 84l9-12 9 12";
const STARS = "M79 72v16M71 80h16M73 74l12 12M85 74L73 86M121 72v16M113 80h16M115 74l12 12M127 74l-12 12";
const EYES: Record<Pose, string> = {
  idle: OPEN, forward: OPEN, rotate: "M86 76v10M130 76v10", confirm: "M72 80q7 7 14 0M114 80q7 7 14 0",
  paused: "M72 82h14M114 82h14", stopped: "M70 81h20M110 81h20",
  happy: ARCHES, dance: ARCHES, greet: ARCHES, celebrate: STARS,
  disappointed: "M70 76l18 7M130 76l-18 7", attention: "M79 72v16M121 72v16",
};
const SMILE = "M86 92q14 13 28 0";
const MOUTHS: Partial<Record<Pose, string>> = {
  happy: SMILE, greet: SMILE, celebrate: SMILE, dance: SMILE, confirm: SMILE, disappointed: "M88 101q12-11 24 0",
};

const DOWN = { left: "M64 140l-26 14-4 24", right: "M136 140l26 14 4 24", elbow: 154 };
const UP = { left: "M64 140L34 112 30 84", right: "M136 140l30-28 4-28", elbow: 112 };

export function RobotFigure({ pose, label, muted }: { pose: Pose; label: string; muted?: boolean }) {
  const left = pose === "celebrate" ? UP : DOWN;
  const right = ["celebrate", "attention", "greet"].includes(pose) ? UP : DOWN; // these wave
  const antenna = pose === "attention" ? 8 : 18;
  return (
    <svg className="robot h-full w-full" data-pose={pose} viewBox="0 0 200 220" role="img"
      aria-label={`Virtual robot: ${label}`}>
      <g className="figure">
        <g className="head">
          <path className="limb" d={`M100 48V${antenna + 6}`} />
          <circle className="joint" cx="100" cy={antenna} r="8" />
          <rect className="shell" x="46" y="46" width="108" height="76" rx="30" />
          <rect className="visor" x="58" y="62" width="84" height="44" rx="20" />
          <path className="eye" d={EYES[pose]} />
          {MOUTHS[pose] && <path className="eye mouth" d={MOUTHS[pose]} />}
        </g>
        <path className="limb" d={left.left} />
        <circle className="joint" cx={left === UP ? 34 : 38} cy={left.elbow} r="6" />
        <g className="arm-right">
          <path className="limb" d={right.right} />
          <circle className="joint" cx={right === UP ? 166 : 162} cy={right.elbow} r="6" />
        </g>
        <path className="shell" d="M66 128h68l-10 46H76z" />
        <circle className="joint status" cx="100" cy="148" r="8" />
        {pose === "stopped" && <rect className="visor" x="96" y="144" width="8" height="8" />}
      </g>
      <rect className="shell" x="52" y="180" width="96" height="30" rx="15" />
      {[70, 130].map((x) => (
        <g key={x} className="wheel">
          <circle className="joint" cx={x} cy="195" r="9" />
          <path className="spoke" d={`M${x} 188v14`} />
        </g>
      ))}
      {muted && <path className="limb" d="M168 40h8l10-10v34l-10-10h-8zM164 66l30-40" />}
    </svg>
  );
}
