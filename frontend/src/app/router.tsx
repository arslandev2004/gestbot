import { createBrowserRouter, type RouteObject } from "react-router";
import { AppShell } from "../components/layout/AppShell";
import { NotFound, RouteError } from "../components/feedback/RouteError";

export interface RouteHandle {
  title: string;
  parent?: { title: string; to: string };
}

/* Screens are loaded when first opened. */
export const routes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    HydrateFallback: () => <p className="p-6">Loading Gestro…</p>,
    children: [
      {
        errorElement: <RouteError />,
        children: [
          { index: true, handle: { title: "Overview" }, lazy: () => import("../features/overview/OverviewPage") },
          { path: "studio", handle: { title: "Live Studio" }, lazy: () => import("../features/studio/StudioPage") },
          { path: "lab", handle: { title: "Testing Lab" }, lazy: () => import("../features/lab/LabPage") },
          { path: "robot", handle: { title: "Robot Controls" }, lazy: () => import("../features/robot/RobotPage") },
          { path: "performance", handle: { title: "Model Performance" }, lazy: () => import("../features/performance/PerformancePage") },
          { path: "guide", handle: { title: "Gesture Guide" }, lazy: () => import("../features/guide/GuidePage") },
          { path: "guide/:gesture", handle: { title: "Gesture", parent: { title: "Gesture Guide", to: "/guide" } }, lazy: () => import("../features/guide/GestureDetailPage") },
          { path: "settings", handle: { title: "Settings" }, lazy: () => import("../features/settings/SettingsPage") },
          { path: "*", handle: { title: "Page not found" }, element: <NotFound /> },
        ],
      },
    ],
  },
];

export const createAppRouter = () => createBrowserRouter(routes);
