import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DynamicGuide } from "../src/features/guide/DynamicGuide";
import { backend } from "../src/lib/backend/client";
import { catalogueStore, filterGestures, gestureName, type GestureCatalogue } from "../src/lib/catalogue";
import { DYNAMIC_CLASSES } from "../src/lib/dynamicClasses";
import { linkStore } from "../src/lib/stores/stores";
import fixture from "./fixtures_catalogue.json";

const CATALOGUE = fixture as unknown as GestureCatalogue; // a copy of configs/dynamic_gesture_catalogue.json

function connect(catalogue: Promise<GestureCatalogue>) {
  vi.spyOn(backend, "dynamicCatalogue").mockReturnValue(catalogue);
  vi.spyOn(backend, "dynamicExamples").mockResolvedValue({ available: [], videos: [], source: "" });
  act(() => linkStore.set({ state: "connected", error: null }));
}

beforeEach(() => catalogueStore.set({ status: "idle", catalogue: null }));
afterEach(() => { vi.restoreAllMocks(); linkStore.reset(); catalogueStore.reset(); });

describe("dynamic gesture guide", () => {
  it("without the backend it loads nothing and claims nothing", () => {
    render(<DynamicGuide />);
    expect(DYNAMIC_CLASSES).toHaveLength(27);
    expect(screen.getByText(/Connect to the backend/)).toBeTruthy();
    expect(screen.getByText(/CC BY 4.0/)).toBeTruthy();
    expect(document.querySelectorAll("img")).toHaveLength(0);
  });

  it("renders all 27 cards with provisional names and honest statuses", async () => {
    connect(Promise.resolve(CATALOGUE));
    render(<DynamicGuide />);
    await waitFor(() => expect(screen.getByTestId("dynamic-guide-27")).toBeTruthy());
    for (let n = 1; n <= 27; n += 1) expect(screen.getByTestId(`dynamic-guide-${n}`)).toBeTruthy();
    expect(screen.getByTestId("gesture-count").textContent).toContain("27 of 27");
    expect(screen.queryAllByText("Verified")).toHaveLength(0); // nothing is verified yet
    expect(screen.getAllByText("Provisional name").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Needs review").length).toBeGreaterThan(0);
    expect(screen.getByTestId("dynamic-guide-12").textContent).toContain("greet (proposed, not enabled)");
    expect(screen.getByTestId("dynamic-guide-3").textContent).toContain("no action");
  });

  it("search by name and number, and category filter, narrow the list; empty state shows", async () => {
    connect(Promise.resolve(CATALOGUE));
    render(<DynamicGuide />);
    await waitFor(() => screen.getByTestId("dynamic-guide-1"));
    const search = screen.getByRole("searchbox");
    fireEvent.change(search, { target: { value: "wave" } });
    expect(screen.getByTestId("gesture-count").textContent).toContain("1 of 27");
    fireEvent.change(search, { target: { value: "23" } });
    expect(screen.getByTestId("dynamic-guide-23")).toBeTruthy();
    expect(screen.getByTestId("gesture-count").textContent).toContain("1 of 27");
    fireEvent.change(search, { target: { value: "" } });
    fireEvent.change(screen.getByLabelText("Category"), { target: { value: "navigation" } });
    const nav = CATALOGUE.gestures.filter((g) => g.category === "navigation").length;
    expect(screen.getByTestId("gesture-count").textContent).toContain(`${nav} of 27`);
    fireEvent.change(search, { target: { value: "zzzz" } });
    expect(screen.getByText("No gesture matches")).toBeTruthy();
  });

  it("reliability filter works", async () => {
    connect(Promise.resolve(CATALOGUE));
    render(<DynamicGuide />);
    await waitFor(() => screen.getByTestId("dynamic-guide-1"));
    fireEvent.change(screen.getByLabelText("Recognition"), { target: { value: "low" } });
    const low = CATALOGUE.gestures.filter((g) => g.reliability.level === "low").length;
    expect(low).toBeGreaterThan(0);
    expect(screen.getByTestId("gesture-count").textContent).toContain(`${low} of 27`);
  });

  it("opens a detail view with steps, limits, robot state and the not-accuracy wording; back returns", async () => {
    connect(Promise.resolve(CATALOGUE));
    render(<DynamicGuide />);
    await waitFor(() => screen.getByTestId("dynamic-guide-12"));
    fireEvent.click(screen.getByRole("button", { name: /Greet \(wave\), class 12/ }));
    const detail = screen.getByTestId("gesture-detail");
    expect(detail.textContent).toContain("Greet (wave)");
    expect(detail.textContent).toContain("Physical gesture: Hand Wave");
    expect(detail.textContent).toContain("not an official dataset name");
    expect(screen.getByTestId("robot-state").textContent).toContain("Proposed (not enabled): greet");
    expect(screen.getByTestId("reliability-text").textContent).toContain("not live accuracy");
    expect(screen.getByTestId("motion-diagram").getAttribute("data-motion")).toBe("wave");
    expect(detail.querySelectorAll("ol li").length).toBeGreaterThan(1);
    fireEvent.click(screen.getByRole("button", { name: /All gestures/ }));
    expect(screen.getByTestId("dynamic-guide-1")).toBeTruthy();
  });

  it("shows a loading state and a retryable error state", async () => {
    let fail: (e: Error) => void = () => undefined;
    connect(new Promise<GestureCatalogue>((_, reject) => { fail = reject; }));
    render(<DynamicGuide />);
    expect(screen.getByText(/Loading the gesture catalogue/)).toBeTruthy();
    await act(async () => { fail(new Error("down")); });
    await waitFor(() => screen.getByRole("alert"));
    vi.spyOn(backend, "dynamicCatalogue").mockResolvedValue(CATALOGUE);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => screen.getByTestId("dynamic-guide-5"));
  });
});

describe("catalogue helpers", () => {
  it("names are unique, unknown classes fall back safely", () => {
    expect(new Set(CATALOGUE.gestures.map((g) => g.name)).size).toBe(27);
    expect(new Set(CATALOGUE.gestures.map((g) => g.functional_name)).size).toBe(27);
    expect(gestureName(CATALOGUE, "class_12")).toBe("Greet (wave)");
    expect(gestureName(CATALOGUE, "class_99")).toBe("Class 99");
    expect(gestureName(null, "class_05")).toBe("Class 05");
    expect(gestureName(CATALOGUE, null)).toBe("—");
  });
  it("no mapping is approved and none is STOP", () => {
    expect(CATALOGUE.gestures.filter((g) => g.robot.state === "approved")).toHaveLength(0);
    expect(CATALOGUE.gestures.every((g) => g.robot.action !== "stop")).toBe(true);
    expect(filterGestures(CATALOGUE.gestures, "class 12", "all", "all")).toHaveLength(1);
  });
  it("is responsive: cards use an auto-fill grid", async () => {
    connect(Promise.resolve(CATALOGUE));
    render(<DynamicGuide />);
    await waitFor(() => screen.getByTestId("dynamic-guide-1"));
    expect(screen.getByTestId("dynamic-guide-1").parentElement?.className).toContain("auto-fill");
  });
});
