import { useId, type SelectHTMLAttributes } from "react";

export function Select({ label, children, ...rest }:
  SelectHTMLAttributes<HTMLSelectElement> & { label: string }) {
  const id = useId();
  return (
    <div className="grid min-w-0 gap-1">
      <label htmlFor={id} className="text-sm font-medium">{label}</label>
      <select id={id} className="min-h-11 w-full max-w-full rounded-sm border border-edge bg-surface px-3 text-text" {...rest}>
        {children}
      </select>
    </div>
  );
}
