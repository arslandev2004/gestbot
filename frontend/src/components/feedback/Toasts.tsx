import { CircleCheck, CircleX, X } from "lucide-react";
import { useStore } from "../../lib/stores/createStore";
import { dismissToast, toastStore } from "../../lib/stores/ui";
import { Button } from "../ui/Button";

export function Toasts() {
  const toasts = useStore(toastStore);
  return (
    <div role="status" className="pointer-events-none fixed right-3 bottom-24 z-500 grid gap-2 md:bottom-3">
      {toasts.map((toast) => (
        <div key={toast.id} className="pointer-events-auto flex max-w-[min(22rem,90vw)] items-center gap-3 rounded-md border border-edge bg-surface py-1 pr-1 pl-3 shadow-2">
          {toast.kind === "error"
            ? <CircleX className="size-5 shrink-0 text-error" aria-hidden />
            : <CircleCheck className="size-5 shrink-0 text-success" aria-hidden />}
          <span>{toast.message}</span>
          <Button variant="quiet" className="min-w-11 px-0" aria-label="Dismiss notification" onClick={() => dismissToast(toast.id)}>
            <X aria-hidden />
          </Button>
        </div>
      ))}
    </div>
  );
}
