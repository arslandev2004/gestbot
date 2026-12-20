/* Live Studio: choose an experience. Static artwork only: no camera, no 3D scene and no inference runs here. */
import { ArrowRight } from "lucide-react";
import { Link } from "react-router";
import { EXPERIENCES, type Experience } from "../../app/navigation";
import deliver from "../../assets/previews/delivery.png";
import signs from "../../assets/previews/asl.svg";
import teaching from "../../assets/previews/teaching.png";

export const PREVIEWS: Record<Experience["id"], { src: string; alt: string; position?: string }> = {
  deliver: { position: "object-bottom", src: deliver, alt: "The humanoid courier carrying a package through a 3D neighbourhood" },
  teaching: { src: teaching, alt: "The humanoid raising a hand in a peace sign" },
  signs: { src: signs, alt: "An illustrated hand making the I love you sign in American Sign Language" },
};

const NOTES: Partial<Record<Experience["id"], string>> = { signs: "Early preview: accuracy is still being measured." };

export function ExperienceCard({ item }: { item: Experience }) {
  const preview = PREVIEWS[item.id];
  const note = NOTES[item.id];
  return (
    <li className="group relative flex flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-sm transition duration-300 hover:-translate-y-1 hover:border-primary hover:shadow-xl focus-within:border-primary motion-reduce:transition-none motion-reduce:hover:translate-y-0">
      <div className="aspect-[5/4] overflow-hidden bg-sunken">
        <img src={preview.src} alt={preview.alt} loading="lazy" decoding="async"
          className={`size-full object-cover ${preview.position ?? "object-center"} transition-transform duration-500 group-hover:scale-105 motion-reduce:transition-none motion-reduce:group-hover:scale-100`} />
      </div>
      <div className="flex flex-1 flex-col gap-2 p-5">
        <h2 className="text-xl font-semibold">{item.title}</h2>
        <p className="text-sm text-muted">{item.text}</p>
        <p className="min-h-4 text-xs text-warning">{note ?? ""}</p>
        <Link to={item.to} aria-label={`Start ${item.title}`}
          className="mt-auto inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-on-primary transition-colors group-hover:brightness-110 after:absolute after:inset-0 after:content-['']">
          {item.action} <ArrowRight className="size-4 transition-transform group-hover:translate-x-1 motion-reduce:transition-none" aria-hidden />
        </Link>
      </div>
    </li>
  );
}

export function Component() {
  return (
    <ul className="grid items-stretch gap-6 lg:grid-cols-3" aria-label="Experiences">
      {EXPERIENCES.map((item) => <ExperienceCard key={item.id} item={item} />)}
    </ul>
  );
}
