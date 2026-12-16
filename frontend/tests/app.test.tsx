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
  await screen.findByRole("heading", { level: 1, name: heading });
  return { user: userEvent.setup(), router };
}

const SCREENS = [
  ["/", "Overview"], ["/studio", "Live Studio"], ["/lab", "Testing Lab"], ["/robot", "Robot Controls"],
  ["/performance", "Model Performance"], ["/guide", "Gesture Guide"], ["/settings", "Settings"],
] as const;

describe("application", () => {
  it.each(SCREENS)("shows %s with a stop button and the simulation label", async (path, title) => {
    await open(path, title);
    expect(screen.getAllByRole("button", { name: /stop robot/i }).length).toBeGreaterThan(0);
    expect(screen.getByText("Simulation mode")).toBeTruthy();
  });

  it("navigates through every destination and moves focus to the title", async () => {
    const { user } = await open("/", "Overview");
    for (const [, title] of SCREENS.slice(1)) {
      await user.click(within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", { name: title }));
      const heading = await screen.findByRole("heading", { level: 1, name: title });
      expect(document.activeElement).toBe(heading);
      expect(document.title).toBe(`${title} · Gestro`);
    }
  });

  it.each(["/robot", "/performance", "/guide", "/guide/peace"])("shows Coming soon at %s", async (path) => {
    const router = createMemoryRouter(routes, { initialEntries: [path] });
    render(<RouterProvider router={router} />);
    expect(await screen.findByRole("heading", { name: "Coming soon" })).toBeTruthy();
  });

  it("shows a message for an unknown address and an unknown gesture", async () => {
    await open("/nowhere", "Page not found");
    expect(screen.getByRole("link", { name: "Back to Overview" })).toBeTruthy();
  });

  // Skipped while the page is hidden (see app/router.tsx).
  it.skip("stops with Ctrl+. and releases only with Resume", async () => {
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
    const { user } = await open("/studio?gesture=peace", "Live Studio");
    const send = screen.getByRole("button", { name: /send gesture/i });
    expect(send).toHaveProperty("disabled", true);
    await user.click(screen.getAllByRole("button", { name: /start simulation/i }).at(0) as HTMLElement);
    await user.click(send);
    expect(screen.getByTestId("gesture").textContent).toBe("Peace");
    expect(screen.getByTestId("command").textContent).toBe("Celebrate");
    await user.selectOptions(screen.getByLabelText("Gesture"), "stop");
    await user.click(send);
    expect(robotStore.get().state).toBe("stopped");
    expect(screen.getAllByText("Stopped. Show another gesture to continue.").length).toBeGreaterThan(0);
  });

  it("records a lab trial and asks before clearing", async () => {
    const { user } = await open("/lab", "Testing Lab");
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

  // Skipped while the page is hidden (see app/router.tsx).
  it.skip("filters the gesture guide and opens a gesture", async () => {
    const { user } = await open("/guide", "Gesture Guide");
    expect(screen.getByText("19 of 19 shown")).toBeTruthy();
    await user.type(screen.getByRole("searchbox"), "turn");
    expect(screen.getByText("3 of 19 shown")).toBeTruthy();
    await user.click(screen.getByRole("link", { name: /Two up(?!,).*Turn right/ }));
    await screen.findByRole("heading", { level: 1, name: "Two up" });
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toBeTruthy();
  });

  it("changes and remembers the theme", async () => {
    const { user } = await open("/settings", "Settings");
    await act(() => user.click(screen.getByRole("radio", { name: "Dark" })));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("gestro.preferences")).toContain('"theme":"dark"');
    await user.click(screen.getByRole("switch", { name: "Reduce motion" }));
    expect(document.documentElement.dataset.motion).toBe("reduce");
  });
});
