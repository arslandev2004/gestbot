import { cx } from "../../lib/format";

export type Variant = "primary" | "secondary" | "quiet" | "danger";

const BASE =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-md border px-4 text-center font-medium " +
  "disabled:cursor-not-allowed disabled:opacity-55 aria-pressed:bg-tint aria-pressed:font-semibold " +
  "[&>svg]:size-5 [&>svg]:shrink-0";
const VARIANTS: Record<Variant, string> = {
  primary: "border-primary bg-primary text-on-primary enabled:hover:bg-primary-hover enabled:active:bg-primary-active",
  secondary: "border-edge bg-surface text-text enabled:hover:bg-sunken enabled:active:bg-tint",
  quiet: "border-transparent text-text enabled:hover:bg-sunken enabled:active:bg-tint",
  danger: "border-danger bg-danger font-semibold text-on-danger enabled:hover:brightness-110",
};

export function buttonClass(variant: Variant = "secondary", className?: string): string {
  return cx(BASE, VARIANTS[variant], className);
}
