import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ControlGuide, actionsIn, dynamicStatus, notYetSupported } from "../src/features/guide/ControlGuide";
import { backend } from "../src/lib/backend/client";
import { registryStore, type GestureRegistry } from "../src/lib/catalogue";
import { linkStore } from "../src/lib/stores/stores";
import { testRequestStore } from "../src/lib/testRequest";
import fixture from "./fixtures_registry.json";

const REGISTRY = fixture as unknown as GestureRegistry; // built by the backend from the real configuration

function Where() { return <p data-testid="where">{useLocation().pathname + useLocation().search}</p>; }
function mount(registry: Promise<GestureRegistry>) {
  vi.spyOn(backend, "gestureRegistry").mockReturnValue(registry);
  vi.spyOn(backend, "dynamicExamples").mockResolvedValue({ available: [], videos: [], source: "" });
  act(() => linkStore.set({ state: "connected", error: null }));
  return render(<MemoryRouter><Routes><Route path="*" element={<><ControlGuide /><Where /></>} /></Routes></MemoryRouter>);
}
beforeEach(() => registryStore.set({ status: "idle", registry: null }));
afterEach(() => { vi.restoreAllMocks(); linkStore.reset(); registryStore.reset(); testRequestStore.set(null); });

describe("robot command guide", () => {
  it("is organised by what the robot does, not by dataset class", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => screen.getByTestId("section-navigation"));
    for (const c of ["navigation", "robot_movement", "social", "system"]) expect(screen.getByTestId(`section-${c}`)).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "Navigation" })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "Social interaction" })).toBeTruthy();
    expect(screen.queryAllByTestId(/^dynamic-guide-/)).toHaveLength(0); // not a wall of dataset cards
    const primary = [...document.querySelectorAll("[data-testid^='dynamic-']")].filter((n) => !n.closest("[data-testid='section-experimental']"));
    expect(primary.length).toBeLessThan(10); // the 27 classes are not all on the main screen: most sit under Experimental
  });

  it("shows static as enabled and dynamic as proposed, never enabled, with recognition indicators", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => screen.getByTestId("action-greet"));
    const greet = within(screen.getByTestId("action-greet"));
    expect(greet.getByText("Static · E8")).toBeTruthy();
    expect(greet.getByText("Dynamic · SVM")).toBeTruthy();
    expect(greet.getByText("Greet (wave)")).toBeTruthy();
    expect(greet.getByText("Proposed, not enabled")).toBeTruthy();
    expect(screen.queryAllByText("Enabled").length).toBeGreaterThan(0); // the static ones
    expect(within(screen.getByTestId("dynamic-12")).queryByText("Enabled")).toBeNull();
    expect(REGISTRY.dynamic.some((d) => dynamicStatus(d).text === "Enabled")).toBe(false);
  });

  it("states what the robot cannot do and keeps experimental gestures apart", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => screen.getByTestId("section-experimental"));
    const missing = notYetSupported(REGISTRY, "robot_movement").map((d) => d.class_id);
    expect(missing).toEqual(expect.arrayContaining([3, 10, 16, 17]));
    expect(screen.getByTestId("unsupported-3").textContent).toContain("The robot has no such action yet");
    expect(screen.getByTestId("section-experimental").textContent).toContain("never control the robot");
    expect(screen.getByTestId("mirror-note").textContent).toContain("mirrored");
  });

  it("the registry reaches each action's own gestures only", () => {
    const social = actionsIn(REGISTRY, "social").find((a) => a.id === "celebrate");
    expect(social?.statics.map((s) => s.label)).toEqual(["peace"]);
    expect(social?.dynamics.map((d) => d.class_id)).toEqual([23]);
    expect(actionsIn(REGISTRY, "system").find((a) => a.id === "stop")?.dynamics).toHaveLength(0); // no dynamic STOP
  });

  it("Try gesture opens the Practice Lab with that gesture chosen", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => screen.getByTestId("dynamic-12"));
    fireEvent.click(within(screen.getByTestId("dynamic-12")).getByRole("button", { name: /Try gesture/ }));
    expect(testRequestStore.get()).toEqual({ model: "dynamic_svm", expected: "class_12" });
    expect(screen.getByTestId("where").textContent).toBe("/practice?section=advanced&mode=model");
  });

  it("shows loading and a retryable error", async () => {
    let fail: (e: Error) => void = () => undefined;
    mount(new Promise<GestureRegistry>((_, reject) => { fail = reject; }));
    expect(screen.getByText(/Loading the gesture guide/)).toBeTruthy();
    await act(async () => { fail(new Error("down")); });
    await waitFor(() => screen.getByRole("alert"));
    vi.spyOn(backend, "gestureRegistry").mockResolvedValue(REGISTRY);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => screen.getByTestId("action-greet"));
  });

  it("without the backend it loads nothing", () => {
    render(<MemoryRouter><ControlGuide /></MemoryRouter>);
    expect(screen.getByText(/Connect to the backend/)).toBeTruthy();
  });
});
