/* The 19 labels of the model, in the model's order. Hand shapes were checked
   against per-class averages of the training features (not against photographs). */

export type Category = "Safety" | "Movement" | "Emotion" | "Function" | "No command";

/* Mirrors configs/gesture_commands.json (a test compares them). "start" and
   "pause" have buttons but no gesture. */
export type RobotCommand =
  | "stop" | "start" | "pause" | "resume_pause" | "forward" | "backward" | "rotate" | "rotate_left" | "faster" | "slower"
  | "happy" | "disappointed" | "celebrate" | "dance" | "confirm" | "attention" | "mute" | "greet" | "home";

export const COMMAND_NAMES: Record<RobotCommand, string> = {
  stop: "Stop", start: "Start", pause: "Pause", resume_pause: "Continue",
  forward: "Go forward", backward: "Go backward", rotate: "Turn right", rotate_left: "Turn left",
  home: "Return to centre", faster: "Speed up", slower: "Slow down", mute: "Mute", greet: "Say hello",
  happy: "Happy", disappointed: "Sad", celebrate: "Celebrate", dance: "Dance", confirm: "Nod yes",
  attention: "Pay attention",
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
  { label: "call", name: "Call", category: "Function", command: "attention", action: "Pay attention", description: "Extend the thumb and little finger; fold the other three.", view: "either", confusedWith: "like" },
  { label: "dislike", name: "Dislike", category: "Emotion", command: "disappointed", action: "Sad", description: "Fold the fingers and point the thumb down.", view: "either" },
  { label: "fist", name: "Fist", category: "Function", command: "pause", action: "Pause", description: "Close all fingers into a fist.", view: "palm" },
  { label: "four", name: "Four", category: "Function", command: "faster", action: "Speed up", description: "Extend four fingers, spread apart, with the thumb folded in.", view: "palm", confusedWith: "three" },
  { label: "like", name: "Like", category: "Emotion", command: "happy", action: "Happy", description: "Fold the fingers and point the thumb up.", view: "either", confusedWith: "call" },
  { label: "mute", name: "Mute", category: "Function", command: "mute", action: "Mute or unmute", description: "Hold the index finger upright in front of your lips.", view: "either" },
  { label: "no_gesture", name: "No gesture", category: "No command", command: null, action: "None", description: "A relaxed hand that is not making a command.", view: "either" },
  { label: "ok", name: "OK", category: "Function", command: "resume_pause", action: "Continue after a pause", description: "Touch the thumb tip to the index tip; extend the other three.", view: "palm" },
  { label: "one", name: "One", category: "Movement", command: "forward", action: "Go forward", description: "Extend the index finger only.", view: "palm" },
  { label: "palm", name: "Palm", category: "Emotion", command: "greet", action: "Say hello and wave", description: "Show an open hand with the fingers spread apart.", view: "palm" },
  { label: "peace", name: "Peace", category: "Emotion", command: "celebrate", action: "Celebrate", description: "Extend the index and middle fingers in a V.", view: "palm", confusedWith: "two_up" },
  { label: "peace_inverted", name: "Peace, inverted", category: "Movement", command: "backward", action: "Go backward", description: "A V with the back of the hand towards the camera.", view: "back", confusedWith: "two_up_inverted" },
  { label: "rock", name: "Rock", category: "Emotion", command: "dance", action: "Dance", description: "Extend the index and little fingers; fold the middle two.", view: "palm" },
  { label: "stop", name: "Stop", category: "Safety", command: "stop", action: "Emergency stop", description: "Show a flat hand with the fingers together.", view: "palm" },
  { label: "stop_inverted", name: "Stop, inverted", category: "Movement", command: "home", action: "Return to the centre", description: "A flat hand, fingers together, with the back of the hand towards the camera.", view: "back" },
  { label: "three", name: "Three", category: "Function", command: "slower", action: "Slow down", description: "Extend the index, middle and ring fingers.", view: "palm", confusedWith: "four" },
  { label: "three2", name: "Three (with thumb)", category: "Function", command: "confirm", action: "Nod yes", description: "Extend the thumb, index and middle fingers.", view: "palm" },
  { label: "two_up", name: "Two up", category: "Movement", command: "rotate", action: "Turn right", description: "Extend the index and middle fingers, held together.", view: "palm", confusedWith: "peace" },
  { label: "two_up_inverted", name: "Two up, inverted", category: "Movement", command: "rotate_left", action: "Turn left", description: "Index and middle together, with the back of the hand towards the camera.", view: "back", confusedWith: "peace_inverted" },
];

export const THRESHOLD = 0.8;

/* One accepted frame of these stops the robot (config: instant_stop). */
export const SAFETY_STOP = new Set(["stop"]);

export function findGesture(label: string | null | undefined): Gesture | undefined {
  return GESTURES.find((gesture) => gesture.label === label);
}

export function gestureName(label: string | null | undefined): string {
  return findGesture(label)?.name ?? "—";
}
