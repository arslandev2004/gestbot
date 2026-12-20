/* Leaving Teach with a recording or an unsaved sequence must ask first; Stay keeps the work. */
import { act, render, screen, waitFor } from "@testing-library/react";
import { createMemoryRouter, Link, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { Teach } from "../src/features/imitation/Teach";
import type { LiveImitation } from "../src/features/imitation/live";

const controller = { subscribe: vi.fn(() => () => {}) } as unknown as LiveImitation;

function setup() {
  const router = createMemoryRouter([
    { path: "/", element: <><Teach controller={controller} running latched={false} onCue={() => {}} /><Link to="/other">Away</Link></> },
    { path: "/other", element: <p>Other page</p> },
  ]);
  render(<RouterProvider router={router} />);
  return router;
}

describe("Teach unsaved guard", () => {
  it("asks before leaving mid-recording, and Stay keeps the recording", async () => {
    setup();
    act(() => screen.getByTestId("rec-start").click());
    act(() => screen.getByText("Away").click());
    await waitFor(() => expect(screen.getByTestId("leave-guard")).toBeTruthy());
    act(() => screen.getByTestId("leave-stay").click());
    await waitFor(() => expect(screen.queryByTestId("leave-guard")).toBeNull());
    expect(screen.getByTestId("rec-stop")).toBeTruthy();
  });

  it("leaves without a prompt when nothing is being recorded", async () => {
    setup();
    act(() => screen.getByText("Away").click());
    await waitFor(() => expect(screen.getByText("Other page")).toBeTruthy());
  });

  it("Leave and discard proceeds", async () => {
    setup();
    act(() => screen.getByTestId("rec-start").click());
    act(() => screen.getByText("Away").click());
    await waitFor(() => expect(screen.getByTestId("leave-go")).toBeTruthy());
    act(() => screen.getByTestId("leave-go").click());
    await waitFor(() => expect(screen.getByText("Other page")).toBeTruthy());
  });
});
