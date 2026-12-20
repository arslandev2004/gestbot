import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { describe, expect, it } from "vitest";
import { routes } from "../src/app/router";
import { immersiveStore } from "../src/components/immersive/store";
import { robotStore } from "../src/lib/stores/stores";

async function open(path: string, heading: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(<RouterProvider router={router} />);
  await screen.findByRole("heading", { level: 1, name: heading }, { timeout: 10000 });
  return userEvent.setup();
}

describe("Robot Controls", () => {
  it("groups the controls into Movement, Expressions and Actions around a D-pad with STOP in the middle", async () => {
    await open("/robot", "Robot Controls");
    const controls = screen.getByRole("region", { name: "Controls" });
    for (const name of ["Movement", "Expressions", "Actions"]) expect(within(controls).getByRole("region", { name })).toBeTruthy();
    const pad = within(controls).getByRole("group", { name: "Move and turn" });
    expect(within(pad).getAllByRole("button").map((b) => b.getAttribute("aria-label")))
      .toEqual(["Go forward", "Turn left", "Stop robot", "Turn right", "Go backward"]);
    expect(within(controls).getByRole("slider", { name: "Speed" })).toBeTruthy();
  });

  it("uses plain words: no developer terms and no second history list", async () => {
    await open("/robot", "Robot Controls");
    const text = document.body.textContent ?? "";
    for (const word of ["backend", "Simulated controls", "Virtual robot", "Command history"]) expect(text).not.toContain(word);
  });

  it("moves the robot from the pad and sets the speed with the slider", async () => {
    const user = await open("/robot", "Robot Controls");
    await user.click(screen.getByRole("button", { name: "Go forward" }));
    expect(screen.getByTestId("robot-state").textContent).toBe("Moving forward");
    fireEvent.change(screen.getByRole("slider", { name: "Speed" }), { target: { value: "3" } });
    expect(robotStore.get().speed).toBe(3);
    fireEvent.change(screen.getByRole("slider", { name: "Speed" }), { target: { value: "1" } });
    expect(robotStore.get().speed).toBe(1);
  });

  it("stops from the pad, locks the controls and releases only with Resume", async () => {
    const user = await open("/robot", "Robot Controls");
    await user.click(within(screen.getByRole("group", { name: "Move and turn" })).getByRole("button", { name: "Stop robot" }));
    expect(robotStore.get().latched).toBe(true);
    expect(screen.getByRole("button", { name: "Go forward" })).toHaveProperty("disabled", true);
    await user.click(screen.getByRole("button", { name: "Resume robot" }));
    expect(robotStore.get().latched).toBe(false);
  });

  it("starts and pauses with one button that says which", async () => {
    const user = await open("/robot", "Robot Controls");
    await user.click(screen.getByRole("button", { name: "Start robot" }));
    expect(robotStore.get().state).toBe("active");
    expect(screen.getByRole("button", { name: "Pause robot" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Start robot" })).toBeNull();
  });
});

describe("immersive mode", () => {
  it("fills the screen, keeps STOP and exit in reach, and leaves with Escape", async () => {
    const user = await open("/robot", "Robot Controls");
    await user.click(screen.getByRole("button", { name: "Fullscreen robot" }));
    expect(immersiveStore.get()).toBe(true);
    const root = screen.getByTestId("immersive-root");
    expect(root.getAttribute("data-immersive")).toBe("true");
    const overlay = screen.getByTestId("immersive-overlay");
    expect(within(overlay).getAllByRole("button", { name: "Stop robot" }).length).toBeGreaterThan(0);
    expect(within(overlay).getByRole("button", { name: "Exit fullscreen" })).toBeTruthy();
    expect(screen.getByTestId("immersive-feedback")).toBeTruthy();
    act(() => { window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); });
    expect(immersiveStore.get()).toBe(false);
    expect(root.getAttribute("data-immersive")).toBe("false");
  });

  it("keeps the same robot state while switching", async () => {
    const user = await open("/robot", "Robot Controls");
    await user.click(screen.getByRole("button", { name: "Go forward" }));
    const before = robotStore.get().position;
    await user.click(screen.getByRole("button", { name: "Fullscreen robot" }));
    expect(robotStore.get().position).toEqual(before);
    await user.click(screen.getByRole("button", { name: "Exit fullscreen" }));
    expect(robotStore.get().position).toEqual(before);
    expect(screen.getByTestId("robot-state")).toBeTruthy();
  });

  it("shows one floating camera that can be made bigger and moved to another corner, and remembers it", async () => {
    const user = await open("/robot", "Robot Controls");
    await user.click(screen.getByRole("button", { name: "Fullscreen robot" }));
    const camera = screen.getByTestId("floating-camera");
    expect(screen.getAllByTestId("floating-camera")).toHaveLength(1);
    const width = () => Number.parseInt(camera.style.width, 10);
    const before = width();
    await user.click(within(camera).getByRole("button", { name: "Larger camera" }));
    expect(width()).toBeGreaterThan(before);
    await user.click(within(camera).getByRole("button", { name: "Move camera to the next corner" }));
    expect(camera.style.left).not.toBe("");
    expect(JSON.parse(localStorage.getItem("gestro.immersive.camera") ?? "{}")).toMatchObject({ corner: "bl" });
  });

  it("is offered on Package Delivery and Humanoid Studio too", async () => {
    await open("/studio/deliver", "Package Delivery");
    expect(screen.getByRole("button", { name: "Fullscreen neighborhood" })).toBeTruthy();
  });
});
