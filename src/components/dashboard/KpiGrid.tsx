import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeftRight,
  Boxes,
  Building2,
  CalendarClock,
  Pill,
} from "lucide-react";
import { Card, CardContent } from "@/src/components/ui/card";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import { formatNumber } from "@/src/utils/formatters";

export function KpiGrid() {
  const { kpis } = useMedRelayStore();
  const navigate = useNavigate();

  const items = [
    {
      label: "Total Healthcare Facilities",
      value: formatNumber(kpis.totalFacilities),
      subtext: "Synthetic network nodes",
      icon: Building2,
      route: "/map",
      accentClass: "text-[#0B1F3A] dark:text-slate-100",
    },
    {
      label: "Medicines Tracked",
      value: formatNumber(kpis.medicinesTracked),
      subtext: "Across 8 clinical categories",
      icon: Pill,
      route: "/inventory",
      accentClass: "text-[#0B1F3A] dark:text-slate-100",
    },
    {
      label: "High-Risk Stockout Alerts",
      value: formatNumber(kpis.highRiskStockouts),
      subtext: "Immediate coverage attention",
      icon: AlertTriangle,
      route: "/predictions",
      accentClass: "text-red-700 dark:text-red-400",
    },
    {
      label: "Expiring Medicine Batches",
      value: formatNumber(kpis.expiringBatches),
      subtext: "Within alert threshold or expired",
      icon: CalendarClock,
      route: "/expiry",
      accentClass: "text-amber-700 dark:text-amber-400",
    },
    {
      label: "Available Surplus Units",
      value: formatNumber(kpis.availableSurplusUnits),
      subtext: "Non-expired transferable pool",
      icon: Boxes,
      route: "/redistribution",
      accentClass: "text-teal-700 dark:text-teal-400",
    },
    {
      label: "Pending Transfer Proposals",
      value: formatNumber(kpis.pendingProposals),
      subtext: "Awaiting human sign-off",
      icon: ArrowLeftRight,
      route: "/redistribution",
      accentClass: "text-cyan-700 dark:text-cyan-400",
    },
  ];

  return (
    <section aria-label="Executive Supply Chain Metrics">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.label}
              type="button"
              onClick={() => navigate(item.route)}
              className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0891B2] rounded-lg"
            >
              <Card className="h-full transition-colors hover:border-slate-300 dark:hover:border-slate-700">
                <CardContent className="flex h-full flex-col justify-between p-4">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-medium text-slate-600 dark:text-slate-400">
                      {item.label}
                    </span>
                    <Icon
                      className="h-4 w-4 shrink-0 text-slate-400"
                      aria-hidden="true"
                    />
                  </div>
                  <div className="mt-3">
                    <div
                      className={`font-display text-2xl font-bold tabular-nums ${item.accentClass}`}
                    >
                      {item.value}
                    </div>
                    <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                      {item.subtext}
                    </div>
                  </div>
                </CardContent>
              </Card>
            </button>
          );
        })}
      </div>
    </section>
  );
}
