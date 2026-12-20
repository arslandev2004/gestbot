import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AslTest } from "../src/features/academy/AslTest";
import { DeliveryGuide } from "../src/features/studio/GestureControl";
import { aslStore, predictionStore } from "../src/lib/stores/stores";

afterEach(() => { vi.unstubAllGlobals(); aslStore.reset(); predictionStore.reset(); });

describe("Gesture assistant", () => {
  it("collapses, remembers it, and highlights the gesture being recognised", () => {
    render(<DeliveryGuide />);
    const header = screen.getByRole("button", { name: /gesture assistant/i });
    expect(header.getAttribute("aria-expanded")).toBe("true");
    act(() => predictionStore.set([{ status: "recognized", label: "like" }] as never));
    expect(screen.getByTestId("guide-forward").dataset.active).toBe("true");
    expect(screen.getByTestId("guide-backward").dataset.active).toBeUndefined();
    fireEvent.click(header);
    expect(header.getAttribute("aria-expanded")).toBe("false");
    expect(localStorage.getItem("gestro.assistant")).toBe("closed");
    expect(screen.getByTestId("guide-suggestion").textContent).toBeTruthy();
  });
});

describe("ASL Recognition", () => {
  const result = (segments: number, id: string, status = "accepted") => ({ active: true, state: "ready", error: null, hand_gestures_paused: true, threshold: 0.5, segments,
    accepted: segments, rejected_low_confidence: 0, rejected_too_short: 0, processing_fps: 9, extract_ms: 88, inference_ms: 30, max_frame_gap_ms: 200,
    last: { status, reason: status === "accepted" ? null : "low_confidence", id, confidence: 0.9, top: [], duration_ms: 1000, frames: 10, inference_ms: 30, latency_ms: 40, threshold: 0.5 } });

  it("keeps the whole ASL page, keeps repeats out of the history, and can copy and clear it", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("no backend"))));
    const write = vi.fn(() => Promise.resolve());
    Object.assign(navigator, { clipboard: { writeText: write } });
    render(<MemoryRouter><AslTest running /></MemoryRouter>);
    expect(screen.getByTestId("asl-state")).toBeTruthy(); // the original sections are all still there
    expect(screen.getByTestId("asl-result")).toBeTruthy();
    expect(screen.getByText("Your check so far")).toBeTruthy();
    act(() => aslStore.set(result(1, "yes") as never));
    act(() => aslStore.set(result(2, "yes") as never)); // the same word again at once: one entry, counted
    act(() => aslStore.set(result(3, "water") as never));
    const history = within(screen.getByTestId("asl-heard"));
    expect(history.getAllByRole("listitem").filter((li) => li.querySelector("time"))).toHaveLength(2);
    expect(history.getByText("×2")).toBeTruthy();
    expect(screen.getByText(/not a translated sentence/i)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Copy recognised words" }));
    expect(write).toHaveBeenCalledWith("Yes, Water");
    fireEvent.click(screen.getByRole("button", { name: /Recently heard/ }));
    expect(screen.queryByText(/not a translated sentence/i)).toBeNull(); // collapsed
    fireEvent.click(screen.getByRole("button", { name: "Clear history" }));
    expect(screen.queryByTestId("asl-heard")).toBeNull();
    expect(screen.getByTestId("asl-result")).toBeTruthy(); // clearing the history does not touch the rest
  });
});
