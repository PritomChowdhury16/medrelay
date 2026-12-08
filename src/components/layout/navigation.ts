import {
  Activity,
  ArrowLeftRight,
  BrainCircuit,
  CalendarClock,
  ClipboardCheck,
  FileClock,
  LayoutDashboard,
  MapPinned,
  Package,
  Settings,
  ShoppingCart,
  SlidersHorizontal,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  path: string;
  label: string;
  shortTitle: string;
  breadcrumb: string;
  icon: LucideIcon;
  section: "Operations" | "Intelligence" | "Governance";
}

export const NAV_ITEMS: NavItem[] = [
  {
    path: "/",
    label: "Command Center",
    shortTitle: "Command Center",
    breadcrumb: "Operations / Command Center",
    icon: LayoutDashboard,
    section: "Operations",
  },
  {
    path: "/inventory",
    label: "Inventory Explorer",
    shortTitle: "Inventory Explorer",
    breadcrumb: "Operations / Inventory Explorer",
    icon: Package,
    section: "Operations",
  },
  {
    path: "/predictions",
    label: "Stockout Predictions",
    shortTitle: "Stockout Predictions",
    breadcrumb: "Intelligence / Stockout Predictions",
    icon: Activity,
    section: "Intelligence",
  },
  {
    path: "/expiry",
    label: "Expiry Intelligence",
    shortTitle: "Expiry Intelligence",
    breadcrumb: "Intelligence / Expiry Intelligence",
    icon: CalendarClock,
    section: "Intelligence",
  },
  {
    path: "/redistribution",
    label: "Redistribution Network",
    shortTitle: "Redistribution Network",
    breadcrumb: "Operations / Redistribution Network",
    icon: ArrowLeftRight,
    section: "Operations",
  },
  {
    path: "/procurement",
    label: "Procurement Planner",
    shortTitle: "Procurement Planner",
    breadcrumb: "Operations / Procurement Planner",
    icon: ShoppingCart,
    section: "Operations",
  },
  {
    path: "/map",
    label: "Facility Network Map",
    shortTitle: "Facility Network Map",
    breadcrumb: "Operations / Facility Network Map",
    icon: MapPinned,
    section: "Operations",
  },
  {
    path: "/simulator",
    label: "What-if Simulator",
    shortTitle: "What-if Simulator",
    breadcrumb: "Intelligence / What-if Simulator",
    icon: SlidersHorizontal,
    section: "Intelligence",
  },
  {
    path: "/decisions",
    label: "Decision Center",
    shortTitle: "Decision Center",
    breadcrumb: "Governance / Decision Center",
    icon: BrainCircuit,
    section: "Governance",
  },
  {
    path: "/audit",
    label: "Audit & Activity Logs",
    shortTitle: "Audit & Activity Logs",
    breadcrumb: "Governance / Audit & Activity Logs",
    icon: FileClock,
    section: "Governance",
  },
  {
    path: "/settings",
    label: "Settings",
    shortTitle: "Settings",
    breadcrumb: "System / Settings",
    icon: Settings,
    section: "Governance",
  },
];

export const SECTION_ORDER: NavItem["section"][] = [
  "Operations",
  "Intelligence",
  "Governance",
];

export { ClipboardCheck };
