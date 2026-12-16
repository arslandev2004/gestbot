import { useId, type ReactNode } from "react";
import { cx } from "../../lib/format";

interface Props {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
  /* Content that touches the panel edges (camera well, robot stage). */
  flush?: boolean;
}

export function Panel({ title, aside, children, className, flush }: Props) {
  const id = useId();
  return (
    <section aria-labelledby={id}
      className={cx("flex min-w-0 flex-col overflow-hidden rounded-lg border border-line bg-surface", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
        <h2 id={id}>{title}</h2>
        {aside}
      </div>
      <div className={flush ? "flex flex-1 flex-col" : "min-w-0 flex-1 px-4 pb-4"}>{children}</div>
    </section>
  );
}
