import { createBrowserRouter, Navigate, useLocation, useParams, type RouteObject } from "react-router";
import { AppShell } from "../components/layout/AppShell";
import { NotFound, RouteError } from "../components/feedback/RouteError";
import { legacyImitation, REDIRECTS } from "./navigation";

export interface RouteHandle {
  title: string;
  parent?: { title: string; to: string };
}

const STUDIO = { title: "Live Studio", to: "/studio" };
const LIBRARY = { title: "Gesture Library", to: "/library" };
const LegacyImitation = () => <Navigate replace to={legacyImitation(useLocation().search)} />;
const LegacyGesture = () => <Navigate replace to={`/library/${useParams().gesture ?? ""}`} />;

/* Screens are loaded when first opened. Old addresses redirect. */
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
          { path: "studio", handle: { title: "Live Studio" }, lazy: () => import("../features/hub/StudioHub") },
          { path: "studio/teaching", handle: { title: "Robot Teaching", parent: STUDIO }, lazy: async () => ({ Component: (await import("../features/imitation/Workspaces")).RobotTeaching }) },
          { path: "studio/deliver", handle: { title: "Package Delivery", parent: STUDIO }, lazy: () => import("../features/studio/StudioPage") },
          { path: "studio/signs", handle: { title: "ASL Recognition", parent: STUDIO }, lazy: async () => ({ Component: (await import("../features/imitation/Workspaces")).RecognizeSigns }) },
          { path: "library", handle: { title: "Gesture Library" }, lazy: () => import("../features/library/LibraryPage") },
          { path: "library/:gesture", handle: { title: "Gesture", parent: LIBRARY }, lazy: () => import("../features/guide/GestureDetailPage") },
          { path: "practice", handle: { title: "Practice Lab" }, lazy: () => import("../features/practice/PracticePage") },
          { path: "robot", handle: { title: "Robot Controls" }, lazy: () => import("../features/robot/RobotPage") },
          { path: "settings", handle: { title: "Settings" }, lazy: () => import("../features/settings/SettingsPage") },
          // old addresses keep working
          { path: "imitation", element: <LegacyImitation /> },
          { path: "guide/:gesture", element: <LegacyGesture /> },
          ...Object.entries(REDIRECTS).map(([from, to]) => ({ path: from.slice(1), element: <Navigate replace to={to} /> })),
          { path: "*", handle: { title: "Page not found" }, element: <NotFound /> },
        ],
      },
    ],
  },
];

export const createAppRouter = () => createBrowserRouter(routes);
