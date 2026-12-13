import * as RadixTooltip from "@radix-ui/react-tooltip";
import { useState, type ReactElement } from "react";

/* Shown on hover and focus, closed with Escape. Never the only source of information. */
export function Tooltip({ text, children, side = "right", disabled }:
  { text: string; children: ReactElement; side?: "right" | "bottom" | "top"; disabled?: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <RadixTooltip.Root open={open && !disabled} onOpenChange={setOpen}>
      <RadixTooltip.Trigger asChild>{children}</RadixTooltip.Trigger>
      <RadixTooltip.Portal>
        <RadixTooltip.Content side={side} sideOffset={6}
          className="z-300 rounded-sm bg-text px-2 py-1 text-xs text-bg">
          {text}
        </RadixTooltip.Content>
      </RadixTooltip.Portal>
    </RadixTooltip.Root>
  );
}
