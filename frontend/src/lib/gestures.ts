/* The 19 labels of the model, in the model's order. Hand shapes were checked
   against per-class averages of the training features (not against photographs). */

export type Category = "Safety" | "Movement" | "Emotion" | "Function" | "No command";

/* Mirrors configs/gesture_commands.json (a test compares them). "start" and
   "pause" have buttons but no gesture. */
export type RobotCommand =
  | "stop" | "start" | "pause" | "resume_pause" | "forward" | "backward" | "rotate" | "rotate_left" | "rotate_180" | "faster" | "slower"
  | "happy" | "disappointed" | "celebrate" | "dance" | "confirm" | "attention" | "mute" | "greet" | "home" | "pickup" | "deliver"
  | "return_depot";

export const COMMAND_NAMES: Record<RobotCommand, string> = {
  stop: "Stop", start: "Start", pause: "Pause", resume_pause: "Continue",
  forward: "Go forward", backward: "Go backward", rotate: "Turn right", rotate_left: "Turn left", rotate_180: "Turn around",
  return_depot: "Return to depot", home: "Return to centre", faster: "Speed up", slower: "Slow down", mute: "Mute", greet: "Say hello",
  happy: "Happy", disappointed: "Sad", celebrate: "Celebrate", dance: "Dance", confirm: "Nod yes",
  attention: "Pay attention", pickup: "Pick up", deliver: "Deliver",
};

export interface Gesture {
  label: string;
  name: string;
  category: Category;
  command: RobotCommand | null;
  action: string;
  description: string;
  view: "palm" | "back" | "either";
  note?: string;
  confusedWith?: string;
}

export const GESTURES: readonly Gesture[] = [
  { label: "call", name: "Call", category: "Function", command: null, action: "Not used", description: "Extend the thumb and little finger; fold the other three.", view: "either", confusedWith: "like" },
  { label: "dislike", name: "Dislike", category: "Movement", command: "backward", action: "Go backward", description: "Thumbs down: fold the fingers and point the thumb down. Hold to keep going.", view: "either" },
  { label: "fist", name: "Fist", category: "Function", command: null, action: "Not used", description: "Close all fingers into a fist.", view: "palm" },
  { label: "four", name: "Four", category: "Function", command: null, action: "Not used", description: "Extend four fingers, spread apart, with the thumb folded in.", view: "palm", confusedWith: "three" },
  { label: "like", name: "Like", category: "Movement", command: "forward", action: "Go forward", description: "Thumbs up: fold the fingers and point the thumb up. Hold to keep going.", view: "either" },
  { label: "mute", name: "Mute", category: "Function", command: null, action: "Not used", description: "Hold the index finger upright in front of your lips.", view: "either" },
  { label: "no_gesture", name: "No gesture", category: "No command", command: null, action: "Not used", description: "A relaxed hand that is not making a command.", view: "either" },
  { label: "ok", name: "OK", category: "Function", command: null, action: "Not used", description: "Touch the thumb tip to the index tip; extend the other three.", view: "palm" },
  { label: "one", name: "One", category: "Function", command: null, action: "Not used", description: "Extend the index finger only.", view: "palm" },
  { label: "palm", name: "Palm", category: "Safety", command: "stop", action: "Emergency stop", description: "Show an open hand with the fingers spread apart.", view: "palm" },
  { label: "peace", name: "Peace", category: "Emotion", command: null, action: "Not used", description: "Extend the index and middle fingers in a V.", view: "palm", confusedWith: "two_up" },
  { label: "peace_inverted", name: "Peace, inverted", category: "Function", command: null, action: "Not used", description: "A V with the back of the hand towards the camera.", view: "back", confusedWith: "two_up_inverted" },
  { label: "rock", name: "Rock", category: "Emotion", command: null, action: "Not used", description: "Extend the index and little fingers; fold the middle two.", view: "palm" },
  { label: "stop", name: "Stop", category: "Safety", command: "stop", action: "Emergency stop", description: "Show a flat, open hand.", view: "palm" },
  { label: "stop_inverted", name: "Stop, inverted", category: "Function", command: null, action: "Not used", description: "A flat hand, fingers together, with the back of the hand towards the camera.", view: "back" },
  { label: "three", name: "Three", category: "Function", command: null, action: "Not used", description: "Extend the index, middle and ring fingers.", view: "palm", confusedWith: "four" },
  { label: "three2", name: "Three (with thumb)", category: "Function", command: null, action: "Not used", description: "Extend the thumb, index and middle fingers.", view: "palm" },
  { label: "two_up", name: "Two up", category: "Function", command: null, action: "Not used", description: "Extend the index and middle fingers, held together.", view: "palm", confusedWith: "peace" },
  { label: "two_up_inverted", name: "Two up, inverted", category: "Function", command: null, action: "Not used", description: "Index and middle together, with the back of the hand towards the camera.", view: "back", confusedWith: "peace_inverted" },
];

/* Not model classes: the backend reads the direction from the hand's landmarks. */
export const POINTING: readonly Gesture[] = [
  { label: "point_right", name: "Point right", category: "Movement", command: "rotate", action: "Turn right", description: "Point the index finger sideways to your right; fold the others.", view: "either" },
  { label: "point_left", name: "Point left", category: "Movement", command: "rotate_left", action: "Turn left", description: "Point the index finger sideways to your left; fold the others.", view: "either" },
];
export const ALL_GESTURES: readonly Gesture[] = [...GESTURES, ...POINTING];

export const THRESHOLD = 0.8;

/* One accepted frame of these stops the robot (config: instant_stop). */
export const SAFETY_STOP = new Set(["stop", "palm"]);

export function findGesture(label: string | null | undefined): Gesture | undefined {
  return ALL_GESTURES.find((gesture) => gesture.label === label);
}

export function gestureName(label: string | null | undefined): string {
  return findGesture(label)?.name ?? "—";
}
