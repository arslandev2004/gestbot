import { createStore } from "../../lib/stores/createStore";

/* True while a scene is immersive: the page's own camera panel stands down so only one preview decodes frames. */
export const immersiveStore = createStore(false);
