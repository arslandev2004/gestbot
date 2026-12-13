import { ButtonLink } from "../ui/Button";

export function RouteError() {
  return (
    <div role="alert" className="grid justify-items-start gap-3">
      <h2>This screen could not be shown</h2>
      <p className="text-muted">Reload the page. If it keeps happening, check the browser console.</p>
      <ButtonLink to="/" reloadDocument>Back to Overview</ButtonLink>
    </div>
  );
}

export function NotFound() {
  return (
    <div className="grid justify-items-start gap-3">
      <p className="text-muted">There is no screen at this address.</p>
      <ButtonLink to="/">Back to Overview</ButtonLink>
    </div>
  );
}
