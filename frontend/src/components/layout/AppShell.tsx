import * as Dialog from "@radix-ui/react-dialog";
import * as RadixTooltip from "@radix-ui/react-tooltip";
import { Menu, Moon, Play, Sun, Video, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, Outlet, ScrollRestoration, useLocation, useMatches } from "react-router";
import type { RouteHandle } from "../../app/router";
import { findGesture } from "../../lib/gestures";
import { simulator } from "../../lib/mock/simulator";
import { CameraBadge, CameraButtons } from "../../features/studio/Live";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore, sessionStore } from "../../lib/stores/stores";
import { Announcer } from "../feedback/Announcer";
import { Toasts } from "../feedback/Toasts";
import { StopButton } from "../robot/StopControls";
import { useRobotActions } from "../robot/useRobotActions";
import { Button } from "../ui/Button";
import { StatusBadge } from "../ui/StatusBadge";
import { Logo } from "./Logo";
import { Navigation } from "./Navigation";
import { useAppearance } from "./useAppearance";
import { useMediaQuery } from "./useMediaQuery";

const Brand = ({ rail }: { rail?: boolean }) => (
  <p className="flex items-center gap-2 px-3 pb-4 text-lg font-semibold">
    <Logo /><span className={rail ? "sr-only xl:not-sr-only" : undefined}>Gestro</span>
  </p>
);

function usePageInfo() {
  const matches = useMatches();
  const { pathname } = useLocation();
  const handle = [...matches].reverse().find((m) => m.handle)?.handle as RouteHandle | undefined;
  const gesture = pathname.startsWith("/guide/") ? findGesture(pathname.split("/")[2]) : undefined;
  return { pathname, title: gesture?.name ?? handle?.title ?? "Gestro", parent: handle?.parent };
}

export function AppShell() {
  const { pathname, title, parent } = usePageInfo();
  const { dark, toggle } = useAppearance();
  const { stop } = useRobotActions();
  const session = useStore(sessionStore);
  const link = useStore(linkStore, (l) => l.state);
  const live = useStore(linkStore, isLive);
  const wide = useMediaQuery("(min-width: 1280px)");
  const [menuOpen, setMenuOpen] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const previous = useRef(pathname);

  useEffect(() => {
    document.title = `${title} · Gestro`;
    if (previous.current !== pathname) {
      previous.current = pathname;
      heading.current?.focus(); // screen readers hear the new page
    }
  }, [pathname, title]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.ctrlKey && event.key === ".") {
        event.preventDefault();
        stop();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [stop]);

  return (
    <RadixTooltip.Provider delayDuration={300}>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-500 focus:rounded-md focus:bg-surface focus:p-3">
        Skip to content
      </a>
      <div className="min-h-screen lg:grid lg:grid-cols-[4.5rem_minmax(0,1fr)] xl:grid-cols-[14.5rem_minmax(0,1fr)]">
        <aside aria-label="Sidebar" className="hidden border-r border-line bg-surface lg:block">
          <div className="sticky top-0 px-2 py-4">
            <Brand rail />
            <Navigation rail wide={wide} />
          </div>
        </aside>

        <div className="flex min-w-0 flex-col">
          <header className="sticky top-0 z-100 flex flex-wrap items-center gap-2 border-b border-line bg-bg px-3 py-2 md:gap-3 md:px-6">
            <Dialog.Root open={menuOpen} onOpenChange={setMenuOpen}>
              <Dialog.Trigger asChild>
                <Button className="min-w-11 px-0 lg:hidden" aria-label="Open navigation"><Menu aria-hidden /></Button>
              </Dialog.Trigger>
              <Dialog.Portal>
                <Dialog.Overlay className="fixed inset-0 z-200 bg-black/50" />
                <Dialog.Content aria-describedby={undefined}
                  className="fixed inset-y-0 left-0 z-200 flex w-64 max-w-[85vw] flex-col overflow-y-auto bg-surface p-3 shadow-2">
                  <Dialog.Title className="sr-only">Navigation</Dialog.Title>
                  <div className="flex items-start justify-between">
                    <Brand />
                    <Dialog.Close asChild>
                      <Button variant="quiet" className="min-w-11 px-0" aria-label="Close navigation"><X aria-hidden /></Button>
                    </Dialog.Close>
                  </div>
                  <Navigation onNavigate={() => setMenuOpen(false)} />
                  <StopButton className="mt-4" />
                </Dialog.Content>
              </Dialog.Portal>
            </Dialog.Root>

            <div className="flex-1">
              {parent && (
                <nav aria-label="Breadcrumb" className="text-sm">
                  <Link to={parent.to} className="inline-block min-h-6 text-primary underline">{parent.title}</Link>
                  <span aria-hidden> / </span><span aria-current="page">{title}</span>
                </nav>
              )}
              <h1 ref={heading} tabIndex={-1}>{title}</h1>
            </div>
            {/* Below the title until there is room beside it. */}
            <div className="order-last flex w-full flex-wrap gap-2 lg:order-none lg:w-auto">
              {live ? (
                <>
                  <StatusBadge tone={link === "connected" ? "ok" : "warning"}>
                    {link === "connected" ? "Backend connected" : "Reconnecting"}
                  </StatusBadge>
                  <CameraBadge />
                </>
              ) : (
                <>
                  <StatusBadge tone="info">{session === "off" ? "Simulation mode" : `Simulation ${session}`}</StatusBadge>
                  <StatusBadge tone="off">Camera not connected</StatusBadge>
                </>
              )}
            </div>
            {/* On phones the bottom bar carries Stop. */}
            <div className="hidden md:block"><StopButton /></div>
            <Button className="min-w-11 px-0" onClick={toggle}
              aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}>
              {dark ? <Sun aria-hidden /> : <Moon aria-hidden />}
            </Button>
          </header>

          <main id="main" tabIndex={-1} className="min-w-0 flex-1 p-3 pb-28 md:p-6">
            <div key={pathname} className="page-enter grid min-w-0 content-start gap-6">
              <Outlet />
            </div>
          </main>
        </div>
      </div>

      <div className="fixed inset-x-0 bottom-0 z-100 flex gap-2 border-t border-edge bg-surface p-2 md:hidden">
        {live ? <CameraButtons className="flex-1" /> : session === "running" ? (
          <Button className="flex-1" onClick={() => simulator.stopSession()}><Video aria-hidden /> End simulation</Button>
        ) : (
          <Button className="flex-1" onClick={() => simulator.startSession()}><Play aria-hidden /> Start simulation</Button>
        )}
        <StopButton className="flex-1" />
      </div>
      <Announcer />
      <Toasts />
      <ScrollRestoration />
    </RadixTooltip.Provider>
  );
}
