/* Plain-language instructions for performing each gesture. They describe what to do, not what the class "means":
   the dynamic names are provisional and only the recordings define them. */
import type { Entry } from "./registry";

const STATIC: Record<string, string> = {
  call: "Thumb and little finger out, other fingers curled, like a phone.",
  dislike: "Fist with the thumb pointing down.",
  fist: "Close all fingers into a fist.",
  four: "Four fingers up, thumb folded across the palm.",
  like: "Fist with the thumb pointing up.",
  mute: "Index finger up in front of your lips.",
  no_gesture: "Relax your hand: this is the neutral pose, not a command.",
  ok: "Touch thumb and index fingertips to make a circle, other fingers up.",
  one: "Index finger up, other fingers closed.",
  palm: "Open hand, fingers together, palm facing the camera.",
  peace: "Index and middle fingers up in a V, palm facing the camera.",
  peace_inverted: "The V sign with the hand turned upside down.",
  rock: "Index finger and little finger up, thumb out.",
  stop: "Open hand, fingers spread, palm facing the camera.",
  stop_inverted: "The stop hand turned upside down.",
  three: "Index, middle and ring fingers up.",
  three2: "Thumb, index and middle fingers up.",
  two_up: "Index and middle fingers up, together.",
  two_up_inverted: "Two fingers together, hand turned upside down.",
  point_up: "Point with your index finger straight up.",
  point_down: "Point with your index finger straight down.",
  point_left: "Point with your index finger to the left.",
  point_right: "Point with your index finger to the right.",
};

export function howTo(entry: Entry): string {
  if (entry.source === "dynamic") {
    return entry.animation ? `${entry.name}. Start with your hand in view, make the movement once at a steady pace, then hold still for a second.`
      : "No animation yet: the recordings do not show this movement clearly enough.";
  }
  return STATIC[entry.id] ?? "Show the gesture to the camera and hold it still.";
}

export const DIRECTION_NOTE = "Directions follow the camera as the dataset recorded it, unmirrored: \u201cimage right\u201d is your left hand side.";
