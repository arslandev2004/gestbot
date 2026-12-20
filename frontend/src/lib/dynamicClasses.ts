/* The 27 dynamic classes of the DHG dataset (Fronteddu, Porcu, Floris, Atzori; University of
   Cagliari; CC BY 4.0). The dataset publishes class NUMBERS only. No verified name or
   description of any class was available, so none is given here, and no class is linked
   to a robot command. */
export interface DynamicClass {
  number: number;
  label: string; // class_01 ... class_27, as the backend reports it
  title: string;
}

export const DYNAMIC_CLASSES: readonly DynamicClass[] = Array.from({ length: 27 }, (_, i) => {
  const number = i + 1;
  const padded = String(number).padStart(2, "0");
  return { number, label: `class_${padded}`, title: `Class ${padded}` };
});

export const DYNAMIC_SOURCE = "DHG dataset: Fronteddu, Porcu, Floris, Atzori, University of Cagliari (CC BY 4.0). "
  + "Demonstrations are frames from training or validation recordings, never the sealed test.";

export const classTitle = (label: string | null | undefined) =>
  DYNAMIC_CLASSES.find((c) => c.label === label)?.title ?? "—";
