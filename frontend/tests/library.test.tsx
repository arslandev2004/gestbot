import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { StaticGuide } from "../src/features/guide/GuidePage";
import { Component as Library } from "../src/features/library/LibraryPage";
import { Pager, usePaged } from "../src/features/library/kit";
import { ALL_GESTURES } from "../src/lib/gestures";

const mount = (ui = <Library />, at = "/library") => render(<MemoryRouter initialEntries={[at]}>{ui}</MemoryRouter>);
const count = () => screen.getByTestId("gesture-count").textContent;

function Harness({ n, k }: { n: number; k: string }) {
  const p = usePaged(Array.from({ length: n }, (_, i) => i), k);
  return <><p data-testid="range">{p.first}-{p.last}/{p.pages}</p><Pager page={p.page} pages={p.pages} go={p.go} /></>;
}

describe("paging", () => {
  it("shows eight at a time and hides the pager when one page is enough", () => {
    const { rerender } = render(<Harness n={8} k="a" />);
    expect(screen.getByTestId("range").textContent).toBe("1-8/1");
    expect(screen.queryByRole("navigation", { name: "Pagination" })).toBeNull();
    rerender(<Harness n={250} k="a" />);
    expect(screen.getByTestId("range").textContent).toBe("1-8/32");
  });
  it("shortens a long list of pages with an ellipsis and goes back to page 1 when the filters change", () => {
    const { rerender } = render(<Harness n={250} k="a" />);
    fireEvent.click(screen.getByRole("button", { name: "Page 32" }));
    expect(screen.getByTestId("range").textContent).toBe("249-250/32");
    expect(screen.getAllByText("…").length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "Page 10" })).toBeNull();
    rerender(<Harness n={250} k="b" />);
    expect(screen.getByTestId("range").textContent).toBe("1-8/32");
    rerender(<Harness n={250} k="a" />); // changing back does not bring the old page back
    expect(screen.getByTestId("range").textContent).toBe("1-8/32");
  });
});

describe("hand poses", () => {
  it("shows eight drawn hands a page with only a name, one line and one action on each card", () => {
    mount(<StaticGuide />);
    expect(count()).toBe(`1–8 of ${ALL_GESTURES.length}`);
    const cards = document.querySelectorAll("[data-testid^='pose-']");
    expect(cards).toHaveLength(8);
    for (const card of cards) {
      expect(card.querySelector("svg[data-label]")).toBeTruthy();
      expect(card.querySelectorAll("h3, button")).toHaveLength(2);
      expect(card.textContent).not.toMatch(/model|class|E8/i);
    }
  });
  it("filters by category and search, and resets to page 1", () => {
    mount(<StaticGuide />);
    fireEvent.click(screen.getByRole("button", { name: "Page 2" }));
    expect(count()).toBe(`9–16 of ${ALL_GESTURES.length}`);
    fireEvent.click(screen.getByRole("button", { name: "Safety" }));
    const safety = ALL_GESTURES.filter((g) => g.category === "Safety").length;
    expect(count()).toBe(`1–${safety} of ${safety}`);
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "turn" } });
    expect(Number(count()?.split(" of ")[1])).toBeGreaterThan(0);
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "zzzz" } });
    expect(screen.getByText("Nothing matches")).toBeTruthy();
  });
  it("the dialog says what a pose does in standard mode and in Package Delivery", async () => {
    mount(<StaticGuide />);
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "fist" } });
    fireEvent.click(screen.getByRole("button", { name: "View details: Fist" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Fist" })).toBeTruthy();
    expect(within(dialog).getByText("Pick up")).toBeTruthy(); // Package Delivery: fist picks up
    expect(within(dialog).getByRole("button", { name: /Practise/ })).toBeTruthy();
    expect((dialog.querySelector("details") as HTMLDetailsElement).open).toBe(false);
    fireEvent.click(within(dialog).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});

describe("ASL vocabulary", () => {
  it("pages through all 250 signs without any video claim", async () => {
    mount(<Library />, "/library?section=asl");
    expect(count()).toBe("1–8 of 250");
    expect(document.querySelectorAll("video, img")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Page 32" }));
    expect(count()).toBe("249–250 of 250");
    fireEvent.click(screen.getByRole("button", { name: "Starter signs" }));
    expect(count()).toBe("1–8 of 15");
    expect(screen.getAllByText("Video lesson online").length).toBe(8);
  });
  it("the dialog links to the real lessons and opens them in a new tab", async () => {
    mount(<Library />, "/library?section=asl");
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "thank" } });
    fireEvent.click(screen.getByRole("button", { name: /View details: Thank/ }));
    const dialog = await screen.findByRole("dialog");
    const link = within(dialog).getByRole("link", { name: /Lifeprint/ }) as HTMLAnchorElement;
    expect(link.href).toContain("lifeprint.com");
    expect(link.target).toBe("_blank");
    expect(link.rel).toContain("noreferrer");
    expect(within(dialog).getByText(/Flat hand, fingertips near your lips/)).toBeTruthy();
  });
});
