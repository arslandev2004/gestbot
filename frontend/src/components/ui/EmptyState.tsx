import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

export function EmptyState({ icon: Icon, title, children, action }:
  { icon: LucideIcon; title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="grid justify-items-start gap-2 rounded-md border border-dashed border-edge p-4">
      <Icon className="size-6 text-muted" aria-hidden />
      <h3>{title}</h3>
      <p className="text-sm text-muted">{children}</p>
      {action}
    </div>
  );
}
