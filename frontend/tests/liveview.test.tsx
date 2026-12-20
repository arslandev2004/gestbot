import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { backend } from "../src/lib/backend/client";
import { catalogueStore, type GestureCatalogue } from "../src/lib/catalogue";
import { liveViewStore } from "../src/lib/liveView";
import { dynamicStore, linkStore, systemStore } from "../src/lib/stores/stores";
import type { DynamicCapture, DynamicRecognition, SystemStatus } from "../src/types/api";
import { Readout } from "../src/features/studio/Readout";
import fixture from "./fixtures_catalogue.json";

const base: DynamicRecognition = {
  shadow: true, command_enabled: false, model: "loaded", route: "none", route_reason: null, movement: "stationary", state: "idle", class_id: null,
  label: null, confidence: null, threshold: 0.647685, age_s: null, would_mask_static: false, segments: 0, accepted: 0,
};
const done = (id: number, more: Partial<DynamicCapture>): DynamicRecognition => ({ ...base, capture: { id, phase: "done", seconds: 2.5, ...more } });

beforeEach(() => {
  vi.useFakeTimers();
  vi.spyOn(backend, "dynamicCatalogue").mockResolvedValue(fixture as unknown as GestureCatalogue);
  act(() => {
    linkStore.set({ state: "connected", error: null });
    systemStore.set({ session: { state: "running", stage: null, error: null, width: 640, height: 480 } } as SystemStatus);
    dynamicStore.set(base);
  });
});
afterEach(() => { vi.restoreAllMocks(); vi.useRealTimers(); liveViewStore.set("both"); catalogueStore.set({ status: "idle", catalogue: null }); });

describe("Live Studio recognition view", () => {
  it("shows both by default and can show static only or dynamic only", () => {
    render(<Readout />);
    expect(screen.getByTestId("static-heading")).toBeTruthy();
    expect(screen.getByTestId("dynamic-record")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Static only" }));
    expect(screen.getByTestId("static-heading")).toBeTruthy();
    expect(screen.queryByTestId("dynamic-record")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Dynamic only" }));
    expect(screen.queryByTestId("static-heading")).toBeNull();
    expect(screen.getByTestId("dynamic-record")).toBeTruthy();
    expect(screen.getByText(/static recognition and Stop keep working/)).toBeTruthy();
  });

  it("records one dynamic gesture after a countdown and shows the named result; an older result is ignored", async () => {
    const request = vi.spyOn(backend, "startDynamicCapture").mockResolvedValue({ id: 5 });
    act(() => dynamicStore.set(done(4, { state: "accepted", label: "class_23", confidence: 0.9 }))); // from an earlier recording
    render(<Readout />);
    fireEvent.click(screen.getByRole("button", { name: /Precise test: record a gesture/ }));
    expect(screen.getByTestId("record-phase").textContent).toContain("Get ready: 3");
    await act(async () => { vi.advanceTimersByTime(3000); });
    expect(request).toHaveBeenCalledWith(2.5);
    expect(screen.queryByTestId("record-result")).toBeNull();
    act(() => dynamicStore.set({ ...base, capture: { id: 5, phase: "recording", seconds: 2.5 } }));
    expect(screen.getByTestId("record-phase").textContent).toContain("Recording");
    act(() => dynamicStore.set(done(5, { state: "accepted", label: "class_12", confidence: 0.81 })));
    expect(screen.getByTestId("record-result").textContent).toContain("Recognised: Greet (wave) at 81%");
  });

  it("explains a rejection and a missing hand, and surfaces a refused request", async () => {
    vi.spyOn(backend, "startDynamicCapture").mockResolvedValueOnce({ id: 1 }).mockRejectedValueOnce(new Error("Start the camera first."));
    render(<Readout />);
    fireEvent.click(screen.getByRole("button", { name: /Precise test: record a gesture/ }));
    await act(async () => { vi.advanceTimersByTime(3000); });
    act(() => dynamicStore.set(done(1, { state: "low_confidence", confidence: 0.4, closest_label: "class_08", closest_confidence: 0.4 })));
    expect(screen.getByTestId("record-result").textContent).toMatch(/Confidence too low.*not accepted/);
    act(() => dynamicStore.set(done(1, { state: "insufficient_data" })));
    expect(screen.getByTestId("record-result").textContent).toContain("No hand detected");
    fireEvent.click(screen.getByRole("button", { name: /Precise test: record a gesture/ }));
    await act(async () => { vi.advanceTimersByTime(3000); });
    expect(screen.getByRole("alert").textContent).toContain("Start the camera first.");
  });

  it("cannot record until the dynamic model is loaded", () => {
    act(() => dynamicStore.set({ ...base, model: "loading" }));
    render(<Readout />);
    expect((screen.getByRole("button", { name: /Precise test: record a gesture/ }) as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("live listening switch", () => {
  it("is on by default, explains itself, and asks the backend to turn off and on", async () => {
    const live = vi.spyOn(backend, "setDynamicLive").mockResolvedValue({ live_listening: false });
    render(<Readout />);
    const button = screen.getByRole("button", { name: /Live listening: on/ });
    expect(screen.getByTestId("live-note").textContent).toContain("Experimental");
    await act(async () => { fireEvent.click(button); });
    expect(live).toHaveBeenCalledWith(false);
    act(() => dynamicStore.set({ ...base, live_listening: false }));
    expect(screen.getByRole("button", { name: /Live listening: off/ })).toBeTruthy();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: /Live listening: off/ })); });
    expect(live).toHaveBeenLastCalledWith(true);
  });
});
