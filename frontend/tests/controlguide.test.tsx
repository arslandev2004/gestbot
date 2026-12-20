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

const cards = () => document.querySelectorAll("ul > li[data-testid^='action-'], ul > li[data-testid^='unsupported-']");
const search = () => screen.getByRole("searchbox");

describe("robot command guide", () => {
  it("is organised by what the robot does, in pages of eight cards, not by dataset class", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => expect(cards()).toHaveLength(8));
    expect(screen.queryAllByTestId(/^dynamic-guide-/)).toHaveLength(0); // not a wall of dataset cards
    for (const name of ["Navigation", "Robot movement", "Social interaction", "System control"]) expect(screen.getByRole("button", { name })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Experimental" })).toBeNull(); // the experimental classes live under Hand movements
    expect(screen.getByRole("button", { name: "Page 2" })).toBeTruthy();
    expect(cards()[0]?.parentElement?.className).toContain("xl:grid-cols-4");
  });

  it("actions that have a gesture come first, each with a drawn hand or a clip", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => expect(cards()).toHaveLength(8));
    for (const card of cards()) expect(card.querySelector("svg[data-label], img, [data-testid=media-empty]")).toBeTruthy();
    expect(screen.getByTestId("action-forward").querySelector("svg[data-label='one']")).toBeTruthy();
  });

  it("opens an action with its hand pose and movement, each with Practise, and never shows a dynamic gesture as enabled", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => expect(cards()).toHaveLength(8));
    fireEvent.change(search(), { target: { value: "hello" } });
    fireEvent.click(screen.getByRole("button", { name: /View details: Say hello/ }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Greet (wave)")).toBeTruthy();
    expect(dialog.querySelectorAll("[data-testid^='static-']").length).toBeGreaterThan(0);
    expect(within(dialog).getAllByRole("button", { name: /Practise/ }).length).toBeGreaterThan(1);
    expect(dialog.textContent).toContain("Proposed, not enabled");
    expect(dialog.textContent).not.toMatch(/\bEnabled\b/);
    expect(REGISTRY.dynamic.some((d) => dynamicStatus(d).text === "Enabled")).toBe(false);
  });

  it("states what the robot cannot do instead of faking it", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => expect(cards()).toHaveLength(8));
    const missing = notYetSupported(REGISTRY, "robot_movement");
    expect(missing.map((d) => d.class_id)).toEqual(expect.arrayContaining([3, 10, 16, 17]));
    fireEvent.change(search(), { target: { value: missing.find((d) => d.class_id === 3)?.functional_intent ?? "" } });
    expect(screen.getByTestId("unsupported-3").textContent).toContain("The robot has no such action yet");
  });

  it("the registry reaches each action's own gestures only", () => {
    const social = actionsIn(REGISTRY, "social").find((a) => a.id === "celebrate");
    expect(social?.statics.map((s) => s.label)).toEqual(["peace"]);
    expect(social?.dynamics.map((d) => d.class_id)).toEqual([23]);
    expect(actionsIn(REGISTRY, "system").find((a) => a.id === "stop")?.dynamics).toHaveLength(0); // no dynamic STOP
  });

  it("filters by category, and the page returns to 1 when the filter changes", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => expect(cards()).toHaveLength(8));
    fireEvent.click(screen.getByRole("button", { name: "Page 2" }));
    expect(screen.getByTestId("gesture-count").textContent).toMatch(/^9–/);
    fireEvent.click(screen.getByRole("button", { name: "Social interaction" }));
    expect(screen.getByTestId("gesture-count").textContent).toMatch(/^1–/);
    fireEvent.change(search(), { target: { value: "zzzz" } });
    expect(screen.getByText("No command matches")).toBeTruthy();
  });

  it("Practise opens the Practice Lab with that gesture chosen", async () => {
    mount(Promise.resolve(REGISTRY));
    await waitFor(() => expect(cards()).toHaveLength(8));
    fireEvent.change(search(), { target: { value: "hello" } });
    fireEvent.click(screen.getByRole("button", { name: /View details: Say hello/ }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(within(dialog).getByTestId("dynamic-12")).getByRole("button", { name: /Practise/ }));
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
    await waitFor(() => expect(cards()).toHaveLength(8));
  });

  it("without the backend it loads nothing", () => {
    render(<MemoryRouter><ControlGuide /></MemoryRouter>);
    expect(screen.getByText(/Connect to the backend to load/)).toBeTruthy();
  });
});
