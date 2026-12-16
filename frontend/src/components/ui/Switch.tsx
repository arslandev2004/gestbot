import * as RadixSwitch from "@radix-ui/react-switch";
import { useId } from "react";

export function Switch({ label, hint, checked, onChange }:
  { label: string; hint?: string; checked: boolean; onChange: (checked: boolean) => void }) {
  const id = useId();
  return (
    <div className="flex items-center justify-between gap-4 border-b border-line py-2">
      <div className="min-w-0">
        <label htmlFor={id} className="font-medium">{label}</label>
        {hint && <p id={`${id}-hint`} className="text-sm text-muted">{hint}</p>}
      </div>
      <RadixSwitch.Root id={id} checked={checked} onCheckedChange={onChange}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className="relative h-7 w-12 shrink-0 rounded-full border border-edge bg-sunken data-[state=checked]:bg-primary">
        <RadixSwitch.Thumb className="block size-5 translate-x-1 rounded-full bg-edge transition-transform data-[state=checked]:translate-x-6 data-[state=checked]:bg-on-primary" />
      </RadixSwitch.Root>
    </div>
  );
}
