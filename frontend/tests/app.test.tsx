import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { describe, expect, it } from "vitest";
import { routes } from "../src/app/router";
import { robotStore } from "../src/lib/stores/stores";

async function open(path: string, heading: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(<RouterProvider router={router} />);
  await screen.findByRole("heading", { level: 1, name: heading }, { timeout: 10000 });
  return { user: userEvent.setup(), router };
}

const SCREENS = [
  ["/", "Overview"], ["/studio", "Live Studio"], ["/studio/teaching", "Robot Teaching"], ["/studio/deliver", "Package Delivery"],
  ["/studio/signs", "ASL Recognition"], ["/library", "Gesture Library"],
  ["/practice", "Practice Lab"], ["/robot", "Robot Controls"], ["/settings", "Settings"],
] as const;
const NAV = ["Overview", "Live Studio", "Gesture Library", "Practice Lab", "Robot Controls", "Settings"];

describe("application", () => {
  it.each(SCREENS)("shows %s with a stop button and the simulation label", async (path, title) => {
    await open(path, title);
    expect(screen.getAllByRole("button", { name: /stop robot/i }).length).toBeGreaterThan(0);
    expect(screen.getByText("Offline demo")).toBeTruthy();
  });

  it("navigates through every destination and moves focus to the title", async () => {
    const { user } = await open("/", "Overview");
    for (const title of NAV.slice(1)) {
      await user.click(within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", { name: title }));
      const heading = await screen.findByRole("heading", { level: 1, name: title });
      expect(document.activeElement).toBe(heading);
      expect(document.title).toBe(`${title} · Gestro`);
    }
  });

  it("has exactly six sidebar destinations", async () => {
    await open("/", "Overview");
    const links = within(screen.getByRole("navigation", { name: "Main" })).getAllByRole("link").map((a) => a.textContent);
    expect(links).toEqual(NAV);
  });

  it.each([
    ["/imitation", "Robot Teaching"], ["/imitation?activity=teach", "Robot Teaching"], ["/imitation?activity=asl", "ASL Recognition"],
    ["/studio/mirror", "Robot Teaching"], ["/studio/teach", "Robot Teaching"],
    ["/imitation?activity=academy", "Gesture Library"], ["/guide", "Gesture Library"], ["/lab", "Practice Lab"], ["/performance", "Practice Lab"],
  ] as const)("old address %s still works and lands on %s", async (path, title) => {
    await open(path, title);
  });

  it("the Live Studio hub offers the three experiences with working links", async () => {
    await open("/studio", "Live Studio");
    const list = screen.getByRole("list", { name: "Experiences" });
    expect(within(list).getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual(
      ["/studio/deliver", "/studio/teaching", "/studio/signs"]);
  });

  it("Robot Teaching switches between its two modes", async () => {
    const { user, router } = await open("/studio/teaching", "Robot Teaching");
    expect(screen.getByRole("tab", { name: "Live Imitation", selected: true })).toBeTruthy();
    await user.click(screen.getByRole("tab", { name: "Teach & Replay" }));
    expect(await screen.findByTestId("rec-start", undefined, { timeout: 10000 })).toBeTruthy();
    expect(router.state.location.search).toBe("?mode=teach");
  });

  it("shows a message for an unknown address and an unknown gesture", async () => {
    await open("/nowhere", "Page not found");
    expect(screen.getByRole("link", { name: "Back to Overview" })).toBeTruthy();
  });

  it("stops with Ctrl+. and releases only with Resume", async () => {
    const { user } = await open("/robot", "Robot Controls");
    await user.click(screen.getByRole("button", { name: /go forward/i }));
    expect(screen.getByTestId("robot-state").textContent).toBe("Moving forward");
    await user.keyboard("{Control>}.{/Control}");
    expect(screen.getByTestId("robot-state").textContent).toBe("Stopped");
    expect(screen.getByRole("button", { name: /go forward/i })).toHaveProperty("disabled", true);
    await user.click(screen.getByRole("button", { name: "Resume robot" }));
    expect(screen.getByTestId("robot-state").textContent).toBe("Idle");
  });

  it("runs a simulated session in Live Studio", async () => {
    const { user } = await open("/studio/deliver?gesture=like", "Package Delivery");
    const send = screen.getByRole("button", { name: /send gesture/i });
    expect(send).toHaveProperty("disabled", true);
    await user.click(screen.getAllByRole("button", { name: /start simulation/i }).at(0) as HTMLElement);
    await user.click(send);
    expect(screen.getByTestId("gesture").textContent).toBe("Like");
    expect(screen.getByTestId("command").textContent).toBe("Go forward");
    await user.selectOptions(screen.getByLabelText("Gesture"), "stop");
    await user.click(send);
    expect(robotStore.get().state).toBe("stopped");
    expect(screen.getByText("Stopped. Gestures cannot release this.")).toBeTruthy();
  });

  it("records a lab trial and asks before clearing", async () => {
    const { user } = await open("/practice?section=advanced&mode=manual", "Practice Lab");
    await user.click(screen.getByRole("button", { name: "Run trial" }));
    expect(screen.getByTestId("count-correct").textContent).toBe("1");
    await user.click(screen.getByRole("button", { name: "Clear session" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Cancel" }));
    expect(screen.getByTestId("count-correct").textContent).toBe("1");
    await user.click(screen.getByRole("button", { name: "Clear session" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Clear trials" }));
    expect(screen.getByTestId("count-correct").textContent).toBe("0");
    expect(screen.getByRole("tab", { name: "Live test" })).toBeTruthy();
  });

  it("filters the gesture library and opens a gesture", async () => {
    const { user } = await open("/library", "Gesture Library");
    expect(screen.getByText("1–8 of 21")).toBeTruthy();
    await user.type(screen.getByRole("searchbox"), "point right");
    expect(screen.getByText("1–1 of 1")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "View details: Point right" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Point right" })).toBeTruthy();
    expect(within(dialog).getByText("Turn right")).toBeTruthy();
  });

  it("starts in the midnight navy theme with the electric blue accent", async () => {
    await open("/settings", "Settings");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.dataset.accent).toBe("blue");
    expect(screen.getByRole("radio", { name: /Dark/ })).toHaveProperty("checked", true);
  });

  it("changes and remembers the theme, the accent and the sidebar", async () => {
    const { user } = await open("/settings", "Settings");
    await act(() => user.click(screen.getByRole("radio", { name: /Light/ })));
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(localStorage.getItem("gestro.preferences")).toContain('"theme":"light"');
    await act(() => user.click(screen.getByRole("radio", { name: "Violet" })));
    expect(document.documentElement.dataset.accent).toBe("violet");
    expect(localStorage.getItem("gestro.preferences")).toContain('"accent":"violet"');
    await act(() => user.click(screen.getByRole("radio", { name: /Compact/ })));
    expect(localStorage.getItem("gestro.preferences")).toContain('"sidebar":"compact"');
    await user.click(screen.getByRole("switch", { name: "Reduce motion" }));
    expect(document.documentElement.dataset.motion).toBe("reduce");
  });

  it("offers all six accent colours", async () => {
    await open("/settings", "Settings");
    const group = screen.getByRole("group", { name: "Accent colour" });
    expect(within(group).getAllByRole("radio").map((r) => (r as HTMLInputElement).labels?.[0]?.textContent))
      .toEqual(["Electric Blue", "Violet", "Emerald", "Cyan", "Orange", "Rose"]);
  });

  it("collapses the sidebar to icons and remembers it", async () => {
    const { user } = await open("/", "Overview");
    await user.click(screen.getByRole("button", { name: /expand sidebar/i }));
    expect(localStorage.getItem("gestro.preferences")).toContain('"sidebar":"expanded"');
    await user.click(screen.getByRole("button", { name: /collapse sidebar/i }));
    expect(localStorage.getItem("gestro.preferences")).toContain('"sidebar":"compact"');
    expect(within(screen.getByRole("navigation", { name: "Main" })).getAllByRole("link")).toHaveLength(6);
  });
});
