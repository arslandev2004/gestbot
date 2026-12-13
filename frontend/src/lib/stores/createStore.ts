import { useSyncExternalStore } from "react";

/* A tiny external store. A component re-renders only when the value it selects
   changes, so frequent predictions never re-render a whole page. */
export interface Store<State> {
  get(): State;
  set(next: State | ((current: State) => State)): void;
  subscribe(listener: () => void): () => void;
  reset(): void;
}

export function createStore<State>(initial: State): Store<State> {
  let state = initial;
  const listeners = new Set<() => void>();
  const set: Store<State>["set"] = (next) => {
    const value = typeof next === "function" ? (next as (current: State) => State)(state) : next;
    if (Object.is(value, state)) return;
    state = value;
    listeners.forEach((listener) => listener());
  };
  return {
    get: () => state,
    set,
    subscribe(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    reset: () => set(initial),
  };
}

/* The selector must return a stored value or a primitive, never a new object. */
export function useStore<State, Selected = State>(
  store: Store<State>,
  selector: (state: State) => Selected = (state) => state as unknown as Selected,
): Selected {
  return useSyncExternalStore(store.subscribe, () => selector(store.get()));
}
