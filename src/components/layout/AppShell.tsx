import React, { useState } from "react";
import { CheckCircle2, X } from "lucide-react";
import { Sidebar } from "@/src/components/layout/Sidebar";
import { TopBar } from "@/src/components/layout/TopBar";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";

export function AppShell({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { toastMessage, dismissToast } = useMedRelayStore();

  return (
    <div className="flex min-h-screen bg-[#F4F7FA] text-slate-900 dark:bg-[#0B1320] dark:text-slate-100">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar onOpenMobileNav={() => setMobileOpen(true)} />
        <main className="mx-auto w-full max-w-[1440px] flex-1 space-y-6 p-4 sm:p-6">
          {children}
        </main>
      </div>

      {toastMessage && (
        <div
          role="status"
          aria-live="polite"
          className="fixed right-5 bottom-5 z-50 flex items-center gap-3 rounded-lg border border-slate-200 bg-[#0B1F3A] px-4 py-3 text-xs font-medium text-white shadow-lg dark:border-slate-700"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-teal-400" aria-hidden="true" />
          <span>{toastMessage}</span>
          <button
            type="button"
            onClick={dismissToast}
            aria-label="Dismiss notification"
            className="rounded p-0.5 text-slate-300 hover:text-white"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </div>
  );
}
