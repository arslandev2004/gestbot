/* The studio page reading the same stores the live events fill. The 3D view is not drawn here (no WebGL). */
import { act, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Component as ImitationPage } from "../src/features/imitation/ImitationPage";
import { RecognizeSigns } from "../src/features/imitation/Workspaces";
import { aslStore, linkStore, predictionStore, systemStore } from "../src/lib/stores/stores";
import type { Prediction, SystemStatus } from "../src/types/api";

afterEach(() => { vi.unstubAllGlobals(); linkStore.reset(); systemStore.reset(); predictionStore.reset(); aslStore.reset(); });

describe("imitation page", () => {
  it("shows a recognised pose once the camera is running, and only asks to observe", async () => {
    const fetched = vi.fn<(url: string) => Promise<never>>(() => Promise.reject(new Error("no backend")));
    vi.stubGlobal("fetch", fetched);
    linkStore.set({ ...linkStore.get(), state: "connected" });
    systemStore.set({ session: { state: "running" } } as SystemStatus);
    render(<MemoryRouter><ImitationPage /></MemoryRouter>);
    act(() => predictionStore.set([{ status: "recognized", label: "like", score: 0.93 } as Prediction]));
    await waitFor(() => expect(screen.getByTestId("fact-gesture").textContent).toContain("(like)"));
    expect(screen.getByTestId("fact-recognition").textContent).toContain("Copying your pose");
    expect(screen.getByTestId("fact-model").textContent).toContain("Random Forest");
    expect(screen.getByTestId("fact-confidence").textContent).toContain("0.93");
    const urls = fetched.mock.calls.map(([url]) => String(url));
    expect(urls.filter((url) => url.includes("/robot/") || url.includes("/commands"))).toEqual([]);
  });

  it("switches between the three activities and keeps the camera alert visible", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("no backend"))));
    linkStore.set({ ...linkStore.get(), state: "connected" });
    systemStore.set({ session: { state: "running" } } as SystemStatus);
    render(<MemoryRouter><ImitationPage /></MemoryRouter>);
    const tabs = screen.getAllByRole("tab").map((t) => t.textContent);
    expect(tabs).toEqual(expect.arrayContaining(["Live Imitation", "Gesture Academy", "Teach & Replay", "ASL Test"]));
    act(() => screen.getByRole("tab", { name: "Gesture Academy" }).click());
    await waitFor(() => expect(screen.getByRole("tab", { name: "ASL signs" })).toBeTruthy());
    act(() => screen.getByRole("tab", { name: "ASL signs" }).click());
    await waitFor(() => expect(screen.getByRole("link", { name: /Open ASL Test/i })).toBeTruthy());
  });

  it("ASL Test switches ASL on with the camera, and counts results against the picked word", async () => {
    const fetched = vi.fn<(url: string, init?: RequestInit) => Promise<never>>(() => Promise.reject(new Error("no backend")));
    vi.stubGlobal("fetch", fetched);
    linkStore.set({ ...linkStore.get(), state: "connected" });
    systemStore.set({ session: { state: "running" } } as SystemStatus);
    render(<MemoryRouter initialEntries={["/?activity=asl"]}><ImitationPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId("asl-test")).toBeTruthy());
    await waitFor(() => expect(fetched.mock.calls.some(([url]) => String(url).endsWith("/asl/activate"))).toBe(true));
    act(() => screen.getByRole("radio", { name: "Yes" }).click()); // optional check
    const result = (segments: number, id: string) => ({ active: true, state: "ready", error: null, hand_gestures_paused: true, threshold: 0.5, segments,
      accepted: segments, rejected_low_confidence: 0, rejected_too_short: 0, processing_fps: 9, extract_ms: 88, inference_ms: 30, max_frame_gap_ms: 200,
      last: { status: "accepted", reason: null, id, confidence: 0.9, top: [], duration_ms: 1000, frames: 10, inference_ms: 30, latency_ms: 40, threshold: 0.5 } });
    act(() => aslStore.set(result(1, "yes") as never));
    act(() => aslStore.set(result(2, "water") as never));
    await waitFor(() => expect(screen.getByTestId("asl-tally").textContent).toMatch(/Yes\s*1\s*1\s*0/));
  });
  it("the ASL Recognition page shows the humanoid and the side camera together with the ASL Test", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("no backend"))));
    linkStore.set({ ...linkStore.get(), state: "connected" });
    systemStore.set({ session: { state: "running" } } as SystemStatus);
    render(<MemoryRouter><RecognizeSigns /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId("asl-test")).toBeTruthy());
    expect(screen.getByTestId("imitation-status")).toBeTruthy(); // the humanoid and its facts
    expect(screen.getByTestId("camera-fps")).toBeTruthy(); // the camera panel beside it
    expect(screen.getByRole("heading", { name: "Humanoid" })).toBeTruthy();
  });
});
