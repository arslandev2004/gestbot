import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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

  it("shows the word large, keeps repeats out of the history, and can copy and clear it", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("no backend"))));
    const write = vi.fn(() => Promise.resolve());
    Object.assign(navigator, { clipboard: { writeText: write } });
    render(<MemoryRouter><AslTest running /></MemoryRouter>);
    act(() => aslStore.set({ ...result(0, "yes"), last: null } as never));
    await waitFor(() => expect(screen.getByTestId("asl-moment").dataset.moment).toBe("waiting"));
    act(() => aslStore.set(result(1, "yes") as never));
    expect(screen.getByTestId("asl-word").textContent).toBe("Yes");
    expect(screen.getByTestId("asl-moment").dataset.moment).toBe("recognized");
    act(() => aslStore.set(result(2, "yes") as never)); // the same word again at once: one entry, counted
    act(() => aslStore.set(result(3, "water") as never));
    const history = within(screen.getByTestId("asl-heard"));
    expect(history.getAllByRole("listitem")).toHaveLength(2);
    expect(history.getByText("×2")).toBeTruthy();
    expect(screen.getByText(/not a translation/i)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Copy recognised words" }));
    expect(write).toHaveBeenCalledWith("Yes, Water");
    act(() => aslStore.set(result(4, "yes", "rejected") as never));
    expect(screen.getByTestId("asl-moment").dataset.moment).toBe("uncertain");
    expect(within(screen.getByTestId("asl-heard")).getAllByRole("listitem")).toHaveLength(2); // an unsure result is not logged as a word
    fireEvent.click(screen.getByRole("button", { name: "Clear history" }));
    expect(screen.getByText(/appear here/i)).toBeTruthy();
  });
});
