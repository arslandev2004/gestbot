import { ChartColumn, FlaskConical, Hand, House, Move, Settings, Video, type LucideIcon } from "lucide-react";
import { Link, useLocation } from "react-router";
import { cx } from "../../lib/format";
import { Tooltip } from "../ui/Tooltip";

export const NAV_ITEMS: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/", label: "Overview", icon: House },
  { to: "/studio", label: "Live Studio", icon: Video },
  { to: "/lab", label: "Testing Lab", icon: FlaskConical },
  { to: "/robot", label: "Robot Controls", icon: Move },
  { to: "/performance", label: "Model Performance", icon: ChartColumn },
  { to: "/guide", label: "Gesture Guide", icon: Hand },
  { to: "/settings", label: "Settings", icon: Settings },
];

/* `rail`: icons only between 1024 and 1279 px, with the name as tooltip. */
export function Navigation({ rail, wide, onNavigate }:
  { rail?: boolean; wide?: boolean; onNavigate?: () => void }) {
  const { pathname } = useLocation();
  /* A plain class string: the tooltip wrapper cannot merge NavLink's class function. */
  const active = (to: string) => to === "/" ? pathname === "/" : pathname === to || pathname.startsWith(`${to}/`);
  return (
    <nav aria-label="Main">
      <ul className="grid gap-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <li key={to}>
            <Tooltip text={label} disabled={!rail || wide}>
              <Link to={to} onClick={onNavigate} aria-current={active(to) ? "page" : undefined}
                className={cx(
                  "flex min-h-11 items-center gap-3 rounded-md px-3 hover:bg-sunken",
                  rail && "justify-center xl:justify-start",
                  active(to) && "bg-tint font-semibold")}>
                <Icon className="size-5 shrink-0" aria-hidden />
                <span className={cx(rail && "sr-only xl:not-sr-only")}>{label}</span>
              </Link>
            </Tooltip>
          </li>
        ))}
      </ul>
    </nav>
  );
}
