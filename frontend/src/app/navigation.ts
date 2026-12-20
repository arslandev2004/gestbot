/* The one place that defines where things are: sidebar entries, route titles and old-URL redirects. */
import { FlaskConical, Hand, House, Move, Settings, Video, type LucideIcon } from "lucide-react";

export const NAV_ITEMS: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/", label: "Overview", icon: House },
  { to: "/studio", label: "Live Studio", icon: Video },
  { to: "/library", label: "Gesture Library", icon: Hand },
  { to: "/practice", label: "Practice Lab", icon: FlaskConical },
  { to: "/robot", label: "Robot Controls", icon: Move },
  { to: "/settings", label: "Settings", icon: Settings },
];

export interface Experience { id: "deliver" | "teaching" | "signs"; to: string; title: string; text: string; action: string }
export const EXPERIENCES: Experience[] = [
  { id: "deliver", to: "/studio/deliver", title: "Package Delivery", text: "Control the humanoid with hand gestures to complete package delivery missions.", action: "Start" },
  { id: "teaching", to: "/studio/teaching", title: "Robot Teaching", text: "Show hand poses and movements, watch the humanoid imitate them, and record sequences to replay.", action: "Start" },
  { id: "signs", to: "/studio/signs", title: "ASL Recognition", text: "Practise American Sign Language and recognize supported signs.", action: "Start" },
];

/* Old address -> new address. Query strings that carried meaning are mapped by `legacyImitation`. */
export const REDIRECTS: Record<string, string> = {
  "/guide": "/library",
  "/lab": "/practice",
  "/performance": "/practice?section=advanced",
  "/studio/mirror": "/studio/teaching",
  "/studio/teach": "/studio/teaching?mode=teach",
};

export function legacyImitation(search: string): string {
  const activity = new URLSearchParams(search).get("activity");
  return activity === "academy" ? "/library" : activity === "teach" ? "/studio/teaching?mode=teach" : activity === "asl" ? "/studio/signs" : "/studio/teaching";
}
