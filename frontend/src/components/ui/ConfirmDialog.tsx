import * as Dialog from "@radix-ui/react-dialog";
import type { ReactNode } from "react";
import { Button } from "./Button";
import { buttonClass } from "./buttonClass";

/* For destructive actions. Focus is trapped and returns to the opening button;
   the safe choice comes first, so it receives focus. */
export function ConfirmDialog({ trigger, title, description, confirmLabel, onConfirm }:
  { trigger: ReactNode; title: string; description: string; confirmLabel: string; onConfirm: () => void }) {
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>{trigger}</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-400 bg-black/50" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-400 w-[min(28rem,92vw)] -translate-x-1/2 -translate-y-1/2 rounded-lg border border-edge bg-surface p-6 shadow-2">
          <Dialog.Title className="text-lg font-semibold">{title}</Dialog.Title>
          <Dialog.Description className="mt-2 text-muted">{description}</Dialog.Description>
          <div className="mt-6 flex flex-wrap justify-end gap-2">
            <Dialog.Close className={buttonClass("secondary")}>Cancel</Dialog.Close>
            <Dialog.Close asChild>
              <Button variant="danger" onClick={onConfirm}>{confirmLabel}</Button>
            </Dialog.Close>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
