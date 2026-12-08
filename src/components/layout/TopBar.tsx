import React, { useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Bell,
  Check,
  HelpCircle,
  LogOut,
  Menu,
  Moon,
  RotateCcw,
  Search,
  Settings,
  Sun,
  User,
} from "lucide-react";
import { NAV_ITEMS } from "@/src/components/layout/navigation";
import { StatusIndicator } from "@/src/components/shared/StatusIndicator";
import { Button } from "@/src/components/ui/button";
import { Modal } from "@/src/components/ui/dialog";
import { useAuth } from "@/src/hooks/useAuth";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import { formatTimestamp } from "@/src/utils/formatters";

export function TopBar({ onOpenMobileNav }: { onOpenMobileNav: () => void }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const {
    medicines,
    facilities,
    batches,
    notifications,
    settings,
    markNotificationRead,
    markAllNotificationsRead,
    updateSettings,
    resetDemoData,
  } = useMedRelayStore();

  const [searchQuery, setSearchQuery] = useState("");
  const [searchFocused, setSearchFocused] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const [showHelpModal, setShowHelpModal] = useState(false);

  const currentNav =
    NAV_ITEMS.find((n) => n.path === location.pathname) ?? NAV_ITEMS[0];

  const unreadCount = notifications.filter((n) => !n.read).length;

  const searchResults = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    const medHits = medicines
      .filter(
        (m) =>
          m.name.toLowerCase().includes(q) ||
          m.id.toLowerCase().includes(q) ||
          m.category.toLowerCase().includes(q)
      )
      .slice(0, 4)
      .map((m) => ({
        id: m.id,
        label: m.name,
        meta: `${m.id} · ${m.category}`,
        route: `/inventory?q=${encodeURIComponent(m.name)}`,
      }));

    const facHits = facilities
      .filter(
        (f) =>
          f.name.toLowerCase().includes(q) ||
          f.id.toLowerCase().includes(q) ||
          f.region.toLowerCase().includes(q)
      )
      .slice(0, 3)
      .map((f) => ({
        id: f.id,
        label: f.name,
        meta: `${f.id} · ${f.type}`,
        route: `/map?facility=${encodeURIComponent(f.id)}`,
      }));

    const batchHits = batches
      .filter((b) => b.batchNumber.toLowerCase().includes(q))
      .slice(0, 3)
      .map((b) => ({
        id: b.id,
        label: `Batch ${b.batchNumber}`,
        meta: `${b.quantity} units · Exp ${b.expiryDate}`,
        route: `/inventory?q=${encodeURIComponent(b.batchNumber)}`,
      }));

    return [...medHits, ...facHits, ...batchHits].slice(0, 8);
  }, [batches, facilities, medicines, searchQuery]);

  return (
    <>
      <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white px-4 lg:px-6 dark:border-slate-800 dark:bg-[#111C2E]">
        {/* Left: Mobile menu button + Breadcrumb / Page Title */}
        <div className="flex min-w-0 items-center gap-3">
          <button
            type="button"
            onClick={onOpenMobileNav}
            aria-label="Open navigation menu"
            className="rounded-md p-2 text-slate-600 hover:bg-slate-100 lg:hidden dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="min-w-0">
            <div className="hidden text-[11px] font-medium text-slate-500 sm:block dark:text-slate-400">
              {currentNav.breadcrumb}
            </div>
            <h1 className="font-display truncate text-base font-bold text-[#0B1F3A] sm:text-lg dark:text-slate-100">
              {currentNav.shortTitle}
            </h1>
          </div>
        </div>

        {/* Center: Global Search */}
        <div className="relative hidden max-w-md flex-1 md:block">
          <label htmlFor="global-search" className="sr-only">
            Search medicines, facilities, or batch IDs
          </label>
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            id="global-search"
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onFocus={() => setSearchFocused(true)}
            onBlur={() => setTimeout(() => setSearchFocused(false), 180)}
            placeholder="Search medicines, facilities, or batch numbers..."
            className="h-9 w-full rounded-md border border-slate-200 bg-slate-50 pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus-visible:border-[#0891B2] focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0891B2]/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:focus-visible:bg-slate-900"
          />
          {searchFocused && searchQuery.trim() && (
            <div className="absolute right-0 left-0 z-50 mt-1.5 rounded-lg border border-slate-200 bg-white py-1.5 shadow-lg dark:border-slate-700 dark:bg-[#111C2E]">
              {searchResults.length === 0 ? (
                <div className="px-3.5 py-2.5 text-xs text-slate-500 dark:text-slate-400">
                  No synthetic records matched "{searchQuery}".
                </div>
              ) : (
                <ul>
                  {searchResults.map((hit) => (
                    <li key={hit.id}>
                      <button
                        type="button"
                        onMouseDown={() => {
                          navigate(hit.route);
                          setSearchQuery("");
                          setSearchFocused(false);
                        }}
                        className="flex w-full flex-col px-3.5 py-2 text-left hover:bg-slate-50 dark:hover:bg-slate-800/70"
                      >
                        <span className="text-sm font-medium text-slate-900 dark:text-slate-100">
                          {hit.label}
                        </span>
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          {hit.meta}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        {/* Right: Demo Environment Indicator, Notifications, Help, User Profile */}
        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          <span className="hidden border-r border-slate-200 pr-3 text-xs font-medium text-slate-500 xl:inline-block dark:border-slate-700 dark:text-slate-400">
            Demo Environment · Synthetic Data
          </span>

          {/* Notifications Popover */}
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setShowNotifications((prev) => !prev);
                setShowProfileMenu(false);
              }}
              aria-label={`Notifications (${unreadCount} unread)`}
              className="relative rounded-md p-2 text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0891B2] dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Bell className="h-4.5 w-4.5" />
              {unreadCount > 0 && (
                <span className="absolute top-1 right-1 flex h-4 min-w-4 items-center justify-center rounded-sm bg-red-600 px-1 font-mono text-[10px] font-semibold text-white">
                  {unreadCount}
                </span>
              )}
            </button>

            {showNotifications && (
              <div
                role="region"
                aria-label="Notifications panel"
                className="absolute right-0 z-50 mt-2 w-80 max-w-[90vw] rounded-lg border border-slate-200 bg-white shadow-xl dark:border-slate-700 dark:bg-[#111C2E]"
              >
                <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3 dark:border-slate-800">
                  <span className="font-display text-sm font-semibold text-[#0B1F3A] dark:text-slate-100">
                    Alerts & Notifications
                  </span>
                  <button
                    type="button"
                    onClick={markAllNotificationsRead}
                    className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:underline dark:text-teal-400"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Mark all read
                  </button>
                </div>
                <div className="max-h-80 divide-y divide-slate-100 overflow-y-auto dark:divide-slate-800">
                  {notifications.map((n) => (
                    <button
                      key={n.id}
                      type="button"
                      onClick={() => {
                        markNotificationRead(n.id);
                        setShowNotifications(false);
                        navigate(n.targetRoute);
                      }}
                      className={`flex w-full flex-col gap-1 px-4 py-3 text-left transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/60 ${
                        !n.read ? "bg-cyan-50/40 dark:bg-cyan-950/20" : ""
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <StatusIndicator status={n.severity} />
                        <span className="font-mono text-[11px] text-slate-400">
                          {formatTimestamp(n.timestamp)}
                        </span>
                      </div>
                      <span className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                        {n.title}
                      </span>
                      <span className="text-xs text-slate-600 dark:text-slate-400">
                        {n.description}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Help Button */}
          <button
            type="button"
            onClick={() => {
              setShowHelpModal(true);
              setShowNotifications(false);
              setShowProfileMenu(false);
            }}
            aria-label="Platform help and demo documentation"
            className="rounded-md p-2 text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0891B2] dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <HelpCircle className="h-4.5 w-4.5" />
          </button>

          {/* Profile Menu */}
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setShowProfileMenu((prev) => !prev);
                setShowNotifications(false);
              }}
              aria-label="Open user profile menu"
              className="flex items-center gap-2 rounded-md border border-slate-200 px-2.5 py-1.5 text-left hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0891B2] dark:border-slate-700 dark:hover:bg-slate-800"
            >
              <User className="h-4 w-4 text-[#0B1F3A] dark:text-teal-400" />
              <span className="hidden text-xs font-medium text-slate-800 sm:inline dark:text-slate-100">
                {user?.fullName ?? settings.profileName}
              </span>
            </button>

            {showProfileMenu && (
              <div className="absolute right-0 z-50 mt-2 w-72 rounded-lg border border-slate-200 bg-white py-2 shadow-xl dark:border-slate-700 dark:bg-[#111C2E]">
                <div className="border-b border-slate-100 px-4 py-2.5 dark:border-slate-800">
                  <div className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                    {user?.fullName ?? settings.profileName}
                  </div>
                  {user?.email && (
                    <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                      {user.email}
                    </div>
                  )}
                  <div className="mt-1 text-[11px] font-medium text-teal-700 dark:text-teal-400">
                    {user?.role ?? settings.profileRole}
                    {user?.assignedFacilityName ? ` · ${user.assignedFacilityName}` : ""}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    updateSettings({
                      theme: settings.theme === "light" ? "dark" : "light",
                    });
                    setShowProfileMenu(false);
                  }}
                  className="flex w-full items-center gap-2.5 px-4 py-2 text-left text-xs text-slate-700 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  {settings.theme === "light" ? (
                    <Moon className="h-3.5 w-3.5" />
                  ) : (
                    <Sun className="h-3.5 w-3.5" />
                  )}
                  Switch to {settings.theme === "light" ? "Dark" : "Light"} Theme
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowProfileMenu(false);
                    navigate("/settings");
                  }}
                  className="flex w-full items-center gap-2.5 px-4 py-2 text-left text-xs text-slate-700 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <Settings className="h-3.5 w-3.5" />
                  Account &amp; Role Settings
                </button>
                {user?.role === "Admin" && (
                  <button
                    type="button"
                    onClick={() => {
                      resetDemoData();
                      setShowProfileMenu(false);
                    }}
                    className="flex w-full items-center gap-2.5 px-4 py-2 text-left text-xs text-amber-700 hover:bg-amber-50 dark:text-amber-400 dark:hover:bg-amber-950/30"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Reset Synthetic Demo Data
                  </button>
                )}
                <div className="my-1 border-t border-slate-100 dark:border-slate-800" />
                <button
                  type="button"
                  onClick={async () => {
                    setShowProfileMenu(false);
                    await logout();
                    navigate("/login", { replace: true });
                  }}
                  className="flex w-full items-center gap-2.5 px-4 py-2 text-left text-xs font-medium text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/30"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign Out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <Modal
        open={showHelpModal}
        onClose={() => setShowHelpModal(false)}
        title="About MedRelay AI — Demo Guide"
        subtitle="Predict Shortages. Prevent Waste. Save Lives."
      >
        <div className="space-y-4 text-sm text-slate-700 dark:text-slate-300">
          <p>
            <strong>MedRelay AI</strong> is a simulated healthcare supply-chain
            decision intelligence prototype built for hackathon demonstration. It
            models stockout forecasting, FEFO expiry mitigation, and
            constraint-checked inter-facility redistribution.
          </p>
          <div className="rounded-md border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-700 dark:bg-slate-900">
            <div className="font-semibold text-slate-900 dark:text-slate-100">
              Featured Walkthrough: Medicine X Scenario
            </div>
            <ul className="mt-1.5 list-disc space-y-1 pl-4">
              <li>
                <strong>Facility A:</strong> 5 vials on hand (~2.0 days coverage — Critical Risk).
              </li>
              <li>
                <strong>Facility B:</strong> 100 vials from batch MX-2026-B14 expiring Dec 28 (Surplus + Expiry Risk).
              </li>
              <li>
                <strong>Facility C:</strong> 20 vials (~14.3 days coverage — near safety threshold).
              </li>
              <li>
                Visit <strong>Redistribution Network</strong> or{" "}
                <strong>Decision Center</strong> to inspect and approve or reject
                proposal <span className="font-mono">RED-2026-001</span>.
              </li>
            </ul>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Disclaimer: All facilities, medicines, inventory counts, and
            forecasts are synthetic demo data. This prototype does not connect
            to clinical systems or validate medical suitability for patients.
          </p>
          <div className="flex justify-end">
            <Button onClick={() => setShowHelpModal(false)}>Close Guide</Button>
          </div>
        </div>
      </Modal>
    </>
  );
}
