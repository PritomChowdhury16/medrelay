import { NavLink } from "react-router-dom";
import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { NAV_ITEMS, SECTION_ORDER } from "@/src/components/layout/navigation";
import { cn } from "@/src/utils/cn";

export function BrandLogo({ collapsed }: { collapsed: boolean }) {
  return (
    <div className="flex items-center gap-2.5 overflow-hidden">
      <svg
        width="30"
        height="30"
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="shrink-0"
        aria-hidden="true"
      >
        <rect width="32" height="32" rx="7" fill="#0D9488" />
        <path
          d="M16 7V25M7 16H25"
          stroke="white"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        <circle cx="16" cy="16" r="4" fill="#0B1F3A" stroke="white" strokeWidth="1.75" />
      </svg>
      {!collapsed && (
        <div className="min-w-0">
          <div className="font-display text-sm font-bold tracking-tight text-white whitespace-nowrap">
            MedRelay AI
          </div>
          <div className="text-[11px] text-slate-300 truncate">
            Supply Intelligence
          </div>
        </div>
      )}
    </div>
  );
}

export function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}) {
  const navContent = (isMobile: boolean) => (
    <div className="flex h-full flex-col bg-[#0B1F3A] text-slate-100 dark:bg-[#071120]">
      <div className="flex h-16 items-center justify-between border-b border-white/10 px-4">
        <BrandLogo collapsed={!isMobile && collapsed} />
        {isMobile ? (
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="rounded-md p-1.5 text-slate-300 hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-md p-1.5 text-slate-300 hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        )}
      </div>

      <nav
        aria-label="Primary Sidebar Navigation"
        className="flex-1 space-y-5 overflow-y-auto px-3 py-4"
      >
        {SECTION_ORDER.map((section) => {
          const items = NAV_ITEMS.filter((item) => item.section === section);
          return (
            <div key={section}>
              {(!collapsed || isMobile) && (
                <div className="mb-1.5 px-2.5 text-[11px] font-medium tracking-wide text-slate-400">
                  {section}
                </div>
              )}
              <ul className="space-y-0.5">
                {items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.path}>
                      <NavLink
                        to={item.path}
                        end={item.path === "/"}
                        onClick={isMobile ? onCloseMobile : undefined}
                        title={collapsed && !isMobile ? item.label : undefined}
                        className={({ isActive }) =>
                          cn(
                            "flex items-center gap-3 rounded-md px-2.5 py-2 text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400",
                            isActive
                              ? "bg-teal-600 text-white"
                              : "text-slate-300 hover:bg-white/8 hover:text-white",
                            collapsed && !isMobile && "justify-center px-2"
                          )
                        }
                      >
                        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                        {(!collapsed || isMobile) && (
                          <span className="truncate whitespace-nowrap">
                            {item.label}
                          </span>
                        )}
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </nav>

      {(!collapsed || isMobile) && (
        <div className="border-t border-white/10 px-4 py-3 text-[11px] text-slate-400">
          <div className="font-medium text-slate-200">MedRelay AI Prototype</div>
          <div className="mt-0.5">Predict Shortages. Prevent Waste.</div>
        </div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-slate-200 transition-all duration-200 lg:block dark:border-slate-800",
          collapsed ? "w-[68px]" : "w-[252px]"
        )}
      >
        <div className="sticky top-0 h-screen">{navContent(false)}</div>
      </aside>

      {/* Mobile Drawer Navigation */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile Navigation"
        >
          <div
            className="fixed inset-0 bg-slate-950/60"
            onClick={onCloseMobile}
          />
          <div className="relative z-10 w-72 max-w-[82vw]">{navContent(true)}</div>
        </div>
      )}
    </>
  );
}
