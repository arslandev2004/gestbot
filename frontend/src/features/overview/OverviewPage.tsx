/* Overview: what Gestro is and where to start. No technical readouts: those live in Practice Lab > Advanced. */
import { BookOpen, Clock } from "lucide-react";
import { lazy, Suspense, useCallback, useState } from "react";
import { Link } from "react-router";
import { EXPERIENCES } from "../../app/navigation";
import hero from "../../assets/previews/hero.png";
import { ButtonLink } from "../../components/ui/Button";
import { load as loadBook, totals } from "../academy/attempts";
import { ExperienceCard } from "../hub/StudioHub";
import { listSaved } from "../imitation/sequence";
import { HERO_PREVIEWS, type HeroRequest } from "./HeroRobot";

const HeroRobot = lazy(() => import("./HeroRobot"));

function Continue() {
  const book = totals(loadBook());
  const sequences = listSaved();
  if (book.attempts === 0 && sequences.length === 0) return null;
  return (
    <section aria-labelledby="continue" className="grid gap-3">
      <h2 id="continue" className="text-lg font-semibold">Continue where you left off</h2>
      <ul className="grid gap-3 sm:grid-cols-2">
        <li className="flex items-center gap-3 rounded-xl border border-line bg-surface p-4">
          <BookOpen className="size-6 text-primary" aria-hidden />
          <div className="flex-1"><p className="font-semibold">{book.completed} gestures completed</p>
            <p className="text-sm text-muted">{book.recognised} of {book.attempts} practice attempts recognised</p></div>
          <Link className="text-sm font-semibold text-primary underline" to="/practice">Practise</Link>
        </li>
        <li className="flex items-center gap-3 rounded-xl border border-line bg-surface p-4">
          <Clock className="size-6 text-primary" aria-hidden />
          <div className="flex-1"><p className="font-semibold">{sequences.length} saved {sequences.length === 1 ? "sequence" : "sequences"}</p>
            <p className="text-sm text-muted">{sequences[0] ? `Latest: ${sequences[0].name}` : "Record one in Robot Teaching"}</p></div>
          <Link className="text-sm font-semibold text-primary underline" to="/studio/teaching?mode=teach">Open</Link>
        </li>
      </ul>
    </section>
  );
}

export function Component() {
  const [request, setRequest] = useState<HeroRequest>({ id: null, nonce: 0 });
  const [failed, setFailed] = useState(false);
  const onFailure = useCallback(() => setFailed(true), []);
  const playing = request.id;
  return (
    <div className="grid gap-10">
      <section aria-label="Welcome" className="relative grid items-center gap-2 lg:min-h-[28rem] lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
        <div className="relative z-10 grid gap-5 py-2 lg:py-8">
          <p className="text-sm font-semibold uppercase tracking-[0.18em] text-primary">Gesture-controlled robotics</p>
          <h2 className="text-4xl font-semibold leading-[1.08] tracking-tight md:text-5xl">Show a gesture.<br />Watch the humanoid answer.</h2>
          <p className="max-w-md text-lg text-muted">Hand poses, hand movements and sign language, mirrored by a 3D humanoid. Everything runs on this computer.</p>
          <div className="flex flex-wrap gap-3">
            <ButtonLink to="/studio" variant="primary">Open Live Studio</ButtonLink>
            <ButtonLink to="/library">Explore Gestures</ButtonLink>
          </div>
          <div className="grid gap-2" role="group" aria-label="Gesture previews">
            <p className="text-sm font-semibold">Try a gesture <span className="font-normal text-muted">(no camera needed)</span></p>
            <div className="flex flex-wrap gap-2">
              {HERO_PREVIEWS.map((g) => (
                <button key={g.id} type="button" data-testid={`hero-${g.id}`} aria-pressed={playing === g.id}
                  onClick={() => setRequest((r) => (r.id === g.id ? { id: null, nonce: r.nonce + 1 } : { id: g.id, nonce: r.nonce + 1 }))}
                  className={`min-h-10 rounded-full border px-4 text-sm font-semibold transition-colors ${playing === g.id ? "border-primary bg-primary text-on-primary" : "border-line bg-surface hover:border-primary"}`}>
                  {g.label}</button>
              ))}
            </div>
          </div>
        </div>
        <div className="relative h-[22rem] sm:h-[28rem] lg:h-[32rem]">
          <div aria-hidden className="absolute inset-0 -z-0"
            style={{ background: "radial-gradient(closest-side at 50% 46%, color-mix(in srgb, var(--color-primary) 24%, transparent), transparent 78%)" }} />
          <div className="absolute inset-0" style={{ maskImage: "linear-gradient(to bottom, #000 78%, transparent)", WebkitMaskImage: "linear-gradient(to bottom, #000 78%, transparent)" }}>
            {failed ? <img src={hero} alt="The Gestro humanoid" className="size-full object-contain" />
              : <Suspense fallback={null}><HeroRobot request={request} onFailure={onFailure} /></Suspense>}
          </div>
        </div>
      </section>

      <section aria-labelledby="experiences" className="grid gap-4">
        <h2 id="experiences" className="text-lg font-semibold">Experiences</h2>
        <ul className="grid items-stretch gap-6 lg:grid-cols-3">
          {EXPERIENCES.map((item) => <ExperienceCard key={item.id} item={item} />)}
        </ul>
      </section>
      <Continue />
    </div>
  );
}
