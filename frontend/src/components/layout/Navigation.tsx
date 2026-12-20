import { Link, useLocation } from "react-router";
import { NAV_ITEMS } from "../../app/navigation";
import { cx } from "../../lib/format";
import { Tooltip } from "../ui/Tooltip";

export { NAV_ITEMS };

/* `compact`: icons only, with the name as a tooltip. The names fade out instead of jumping, and stay readable by screen readers. */
export function Navigation({ compact, onNavigate }: { compact?: boolean; onNavigate?: () => void }) {
  const { pathname } = useLocation();
  /* A plain class string: the tooltip wrapper cannot merge NavLink's class function. */
  const active = (to: string) => to === "/" ? pathname === "/" : pathname === to || pathname.startsWith(`${to}/`);
  return (
    <nav aria-label="Main">
      <ul className="grid gap-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <li key={to}>
            <Tooltip text={label} disabled={!compact}>
              <Link to={to} onClick={onNavigate} aria-current={active(to) ? "page" : undefined}
                className={cx(
                  "flex min-h-11 items-center gap-3 rounded-md px-3 transition-colors hover:bg-sunken",
                  active(to) && "bg-tint font-semibold text-primary")}>
                <Icon className="size-5 shrink-0" aria-hidden />
                <span className={cx("overflow-hidden whitespace-nowrap transition-[max-width,opacity] duration-200",
                  compact ? "max-w-0 opacity-0" : "max-w-44 opacity-100")}>{label}</span>
              </Link>
            </Tooltip>
          </li>
        ))}
      </ul>
    </nav>
  );
}
