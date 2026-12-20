/* The one place that tells the person what is happening and what to do next in the ASL context.
   Steps: Get ready, Sign, Wait, Result. After a result there is a short rest before the next sign. */
import { Button } from "../../components/ui/Button";
import { REST_MS, STEPS, type Guidance, type Tone } from "./aslGuidance";

const TONE: Record<Tone, string> = {
  info: "border-line bg-sunken",
  ok: "border-success bg-success/10",
  warning: "border-warning bg-warning/10",
  error: "border-error bg-error/10",
};

export function AslGuidanceCard({ guidance: g, onRetry }: { guidance: Guidance; onRetry: () => void }) {
  return (
    <section aria-label="What to do now" data-testid="asl-guidance" data-stage={g.stage} data-tone={g.tone}
      className={`grid gap-3 rounded-lg border-2 p-4 transition-colors duration-200 ${TONE[g.tone]}`}>
      <ol aria-label="Steps" className="flex flex-wrap gap-1.5 text-xs font-semibold">
        {STEPS.map((label, index) => (
          <li key={label} aria-current={g.step === index ? "step" : undefined} data-testid={`asl-step-${index}`}
            className={`rounded-full border px-3 py-1 transition-colors ${g.step === index ? "border-primary bg-primary text-on-primary" : "border-line text-muted"}`}>
            {index + 1}. {label}
          </li>
        ))}
      </ol>

      <div role="status" aria-live="polite" aria-atomic="true" className="grid gap-1">
        <p className="flex items-center gap-2 text-lg font-semibold" data-testid="asl-guidance-title">
          {g.busy && <span aria-hidden className="inline-block size-2.5 rounded-full bg-current motion-safe:animate-pulse" />}
          {g.title}
          {g.chip && <span className="rounded border border-current px-2 text-xs font-medium" data-testid="asl-guidance-chip">{g.chip}</span>}
        </p>
        {g.detail && <p className="text-2xl font-bold" data-testid="asl-guidance-detail">{g.detail}</p>}
        <p className="text-base" data-testid="asl-guidance-instruction">{g.instruction}</p>
        {g.help && <p className="text-sm text-muted">{g.help}</p>}
      </div>

      {g.restLeftMs > 0 && (
        <div role="progressbar" aria-label="Rest before the next sign" aria-valuemin={0} aria-valuemax={REST_MS} aria-valuenow={Math.round(g.restLeftMs)}
          className="h-1.5 overflow-hidden rounded-full bg-line">
          <div className="h-full bg-current transition-[width] duration-300 ease-linear" style={{ width: `${Math.round((g.restLeftMs / REST_MS) * 100)}%` }} />
        </div>
      )}
      {g.hint && <p role="note" className="text-sm text-warning" data-testid="asl-guidance-hint">{g.hint}</p>}
      {g.canRetry && <Button variant="primary" className="justify-self-start" onClick={onRetry}>Try again</Button>}
      {g.technical && (
        <details className="text-xs text-muted"><summary className="cursor-pointer">Technical details</summary>
          <code className="mt-1 block whitespace-pre-wrap break-words">{g.technical}</code></details>
      )}
    </section>
  );
}
