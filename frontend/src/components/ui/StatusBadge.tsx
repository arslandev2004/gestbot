import { CircleCheck, CircleMinus, CircleX, FlaskConical, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cx } from "../../lib/format";

export type Tone = "ok" | "warning" | "error" | "off" | "info";

/* A status always has an icon and words; colour is only a third cue. */
const TONES: Record<Tone, { icon: LucideIcon; color: string }> = {
  ok: { icon: CircleCheck, color: "text-success" },
  warning: { icon: TriangleAlert, color: "text-warning" },
  error: { icon: CircleX, color: "text-error" },
  off: { icon: CircleMinus, color: "text-muted" },
  info: { icon: FlaskConical, color: "text-info" },
};

export function StatusBadge({ tone, children, className }:
  { tone: Tone; children: ReactNode; className?: string }) {
  const { icon: Icon, color } = TONES[tone];
  return (
    <span className={cx("inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 text-sm font-medium", color, className)}>
      <Icon className="size-4 shrink-0" aria-hidden />
      {children}
    </span>
  );
}
