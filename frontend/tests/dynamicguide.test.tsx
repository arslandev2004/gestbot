import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DynamicGuide } from "../src/features/guide/DynamicGuide";
import { backend } from "../src/lib/backend/client";
import { catalogueStore, filterGestures, gestureName, type GestureCatalogue } from "../src/lib/catalogue";
import { DYNAMIC_CLASSES } from "../src/lib/dynamicClasses";
import { linkStore } from "../src/lib/stores/stores";
import { testRequestStore } from "../src/lib/testRequest";
import fixture from "./fixtures_catalogue.json";

const CATALOGUE = fixture as unknown as GestureCatalogue; // a copy of configs/dynamic_gesture_catalogue.json

function Where() { return <p data-testid="where">{useLocation().pathname + useLocation().search}</p>; }
function mount(ui: ReactNode) { return render(<MemoryRouter><Routes><Route path="*" element={<>{ui}<Where /></>} /></Routes></MemoryRouter>); }

function connect(catalogue: Promise<GestureCatalogue>, videos: number[] = []) {
  vi.spyOn(backend, "dynamicCatalogue").mockReturnValue(catalogue);
  vi.spyOn(backend, "dynamicExamples").mockResolvedValue({ available: videos, videos, source: "" });
  act(() => linkStore.set({ state: "connected", error: null }));
}

beforeEach(() => catalogueStore.set({ status: "idle", catalogue: null }));
afterEach(() => { vi.restoreAllMocks(); linkStore.reset(); catalogueStore.reset(); testRequestStore.set(null); });

const cards = () => document.querySelectorAll("[data-testid^='dynamic-guide-']");
const search = () => screen.getByRole("searchbox");

describe("hand movements library", () => {
  it("without the backend it loads nothing and claims nothing", () => {
    mount(<DynamicGuide />);
    expect(DYNAMIC_CLASSES).toHaveLength(27);
    expect(screen.getByText(/Connect to the backend/)).toBeTruthy();
    expect(document.querySelectorAll("img, video")).toHaveLength(0);
  });

  it("shows eight cards a page in a four-column grid, and pages through all 27", async () => {
    connect(Promise.resolve(CATALOGUE));
    mount(<DynamicGuide />);
    await waitFor(() => expect(cards()).toHaveLength(8));
    expect(screen.getByTestId("gesture-count").textContent).toBe("1–8 of 27");
    expect(cards()[0]?.parentElement?.className).toContain("xl:grid-cols-4");
    expect(screen.getByRole("button", { name: "Page 4" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Page 2" }));
    expect(screen.getByTestId("gesture-count").textContent).toBe("9–16 of 27");
    expect(screen.getByRole("button", { name: "Page 2" }).getAttribute("aria-current")).toBe("page");
    fireEvent.click(screen.getByRole("button", { name: "Page 4" }));
    expect(cards()).toHaveLength(3);
    expect((screen.getByRole("button", { name: "Next page" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Previous page" }));
    expect(screen.getByTestId("gesture-count").textContent).toBe("17–24 of 27");
  });

  it("a card holds only a picture, a name, one short line and one action: no badges, class numbers or model names", async () => {
    connect(Promise.resolve(CATALOGUE), Array.from({ length: 27 }, (_, i) => i + 1));
    mount(<DynamicGuide />);
    await waitFor(() => expect(cards()).toHaveLength(8));
    for (const card of cards()) {
      expect(card.textContent).not.toMatch(/class|provisional|needs review|svm|verified|recognised|proposed|shadow/i);
      expect(card.querySelectorAll("h3")).toHaveLength(1);
      expect(card.querySelectorAll("button")).toHaveLength(2); // play the demonstration, view details
    }
    expect(screen.queryByText(/provisional project label/i)).toBeNull(); // no long introduction either
  });

  it("search and category filters narrow the list, and the page returns to 1 when they change", async () => {
    connect(Promise.resolve(CATALOGUE));
    mount(<DynamicGuide />);
    await waitFor(() => expect(cards()).toHaveLength(8));
    fireEvent.click(screen.getByRole("button", { name: "Page 3" }));
    expect(screen.getByTestId("gesture-count").textContent).toBe("17–24 of 27");
    fireEvent.change(search(), { target: { value: "wave" } });
    expect(screen.getByTestId("gesture-count").textContent).toBe("1–1 of 1");
    fireEvent.change(search(), { target: { value: "" } });
    expect(screen.getByTestId("gesture-count").textContent).toBe("1–8 of 27"); // back on page 1, not page 3
    fireEvent.click(screen.getByRole("button", { name: "Page 2" }));
    fireEvent.click(screen.getByRole("button", { name: "Navigation" }));
    const nav = CATALOGUE.gestures.filter((g) => g.category === "navigation").length;
    expect(screen.getByTestId("gesture-count").textContent).toBe(`1–${Math.min(nav, 8)} of ${nav}`);
    expect(screen.getByRole("button", { name: "Navigation" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.change(search(), { target: { value: "zzzz" } });
    expect(screen.getByText("No gesture matches")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(screen.getByTestId("gesture-count").textContent).toBe("1–8 of 27");
  });

  it("loads no video until asked, then plays one video at a time", async () => {
    connect(Promise.resolve(CATALOGUE), Array.from({ length: 27 }, (_, i) => i + 1));
    mount(<DynamicGuide />);
    await waitFor(() => expect(screen.getAllByRole("button", { name: /Play demonstration/ }).length).toBe(8));
    expect(document.querySelectorAll("video")).toHaveLength(0);
    const images = [...document.querySelectorAll("img")];
    expect(images).toHaveLength(8);
    expect(images.every((i) => i.getAttribute("loading") === "lazy" && i.src.includes("/dynamic/posters/"))).toBe(true);
    fireEvent.click(screen.getAllByRole("button", { name: /Play demonstration/ })[0] as HTMLElement);
    expect(document.querySelectorAll("video")).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Replay" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Slow motion" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Fullscreen" })).toBeTruthy();
    fireEvent.click(screen.getAllByRole("button", { name: /Play demonstration/ })[0] as HTMLElement); // a different card
    expect(document.querySelectorAll("video")).toHaveLength(1);
    expect(screen.getAllByRole("button", { name: /Play demonstration/ })).toHaveLength(8 - 1);
  });

  it("says plainly when a demonstration is not on this computer", async () => {
    connect(Promise.resolve(CATALOGUE), []);
    mount(<DynamicGuide />);
    await waitFor(() => expect(screen.getAllByText("No demonstration on this computer")).toHaveLength(8));
    expect(screen.queryAllByRole("button", { name: /Play demonstration/ })).toHaveLength(0);
  });

  it("opens a dialog with larger playback, steps and practice; research details are tucked away", async () => {
    connect(Promise.resolve(CATALOGUE), Array.from({ length: 27 }, (_, i) => i + 1));
    mount(<DynamicGuide />);
    await waitFor(() => expect(cards()).toHaveLength(8));
    fireEvent.change(search(), { target: { value: "greet" } });
    fireEvent.click(screen.getByRole("button", { name: /View details: Greet \(wave\)/ }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Greet (wave)" })).toBeTruthy();
    expect(dialog.querySelectorAll("ol li").length).toBeGreaterThan(1);
    expect(within(dialog).getByRole("button", { name: /Practise/ })).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: /Play demonstration/ }));
    expect(within(dialog).getByRole("group", { name: "Playback speed" })).toBeTruthy(); // 1×, 0.5×, 0.25×
    const more = dialog.querySelector("details") as HTMLDetailsElement;
    expect(more.open).toBe(false);
    expect(more.textContent).toContain("not an official dataset name");
    expect(screen.getByTestId("reliability-text").textContent).toContain("not live accuracy");
    expect(screen.getByTestId("robot-state").textContent).toContain("Proposed (not enabled): greet");
    fireEvent.click(within(dialog).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("Practise opens the Practice Lab with that gesture chosen", async () => {
    connect(Promise.resolve(CATALOGUE));
    mount(<DynamicGuide />);
    await waitFor(() => expect(cards()).toHaveLength(8));
    fireEvent.change(search(), { target: { value: "greet" } });
    fireEvent.click(screen.getByRole("button", { name: /View details: Greet/ }));
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: /Practise/ }));
    expect(testRequestStore.get()).toEqual({ model: "dynamic_svm", expected: "class_12" });
    expect(screen.getByTestId("where").textContent).toBe("/practice?section=advanced&mode=model");
  });

  it("shows a loading state and a retryable error state", async () => {
    let fail: (e: Error) => void = () => undefined;
    connect(new Promise<GestureCatalogue>((_, reject) => { fail = reject; }));
    mount(<DynamicGuide />);
    expect(screen.getByText(/Loading the gesture catalogue/)).toBeTruthy();
    await act(async () => { fail(new Error("down")); });
    await waitFor(() => screen.getByRole("alert"));
    vi.spyOn(backend, "dynamicCatalogue").mockResolvedValue(CATALOGUE);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(cards()).toHaveLength(8));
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
});
