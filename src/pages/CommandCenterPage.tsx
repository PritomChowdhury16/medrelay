import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, ExternalLink, Sparkles } from "lucide-react";
import { ConsumptionTrendChart } from "@/src/components/dashboard/ConsumptionTrendChart";
import { KpiGrid } from "@/src/components/dashboard/KpiGrid";
import { DemoNoticeBanner } from "@/src/components/shared/DemoNoticeBanner";
import { StatusIndicator } from "@/src/components/shared/StatusIndicator";
import { Button } from "@/src/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/src/components/ui/card";
import { Modal } from "@/src/components/ui/dialog";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import type { DecisionRecommendation } from "@/src/types";
import {
  getDaysOfStock,
  getDaysUntilExpiry,
  getExpiryStatus,
  getPredictedStockoutDate,
  getRiskLevelFromDays,
  getStockStatus,
} from "@/src/utils/calculations";
import { formatDateShort, formatTimestamp } from "@/src/utils/formatters";

export function CommandCenterPage() {
  const navigate = useNavigate();
  const {
    batches,
    decisions,
    auditLogs,
    settings,
    getFacility,
    getMedicine,
  } = useMedRelayStore();

  const [selectedDecision, setSelectedDecision] = useState<DecisionRecommendation | null>(
    null
  );

  const stockoutRows = useMemo(() => {
    return batches
      .map((b) => {
        const med = getMedicine(b.medicineId);
        const fac = getFacility(b.facilityId);
        const daysOfStock = getDaysOfStock(b.quantity, b.averageDailyConsumption);
        const risk = getRiskLevelFromDays(daysOfStock, b.leadTimeDays);
        const stockoutDate = getPredictedStockoutDate(b.quantity, b.averageDailyConsumption);
        return { batch: b, med, fac, daysOfStock, risk, stockoutDate };
      })
      .sort((a, b) => a.daysOfStock - b.daysOfStock)
      .slice(0, 6);
  }, [batches, getFacility, getMedicine]);

  const inventoryHealth = useMemo(() => {
    let healthy = 0;
    let low = 0;
    let critical = 0;
    let expiring = 0;

    batches.forEach((b) => {
      const s = getStockStatus(b, settings.criticalThresholdDays, settings.lowStockThresholdDays);
      if (s === "Critical") critical += 1;
      else if (s === "Low Stock") low += 1;
      else healthy += 1;

      const e = getExpiryStatus(b.expiryDate, settings.expiryAlertDays);
      if (e === "Expiring Soon" || e === "Expired") expiring += 1;
    });

    const total = Math.max(1, batches.length);
    return {
      total: batches.length,
      items: [
        {
          label: "Healthy Stock",
          count: healthy,
          pct: Math.round((healthy / total) * 100),
          barClass: "bg-emerald-600",
          status: "Healthy" as const,
        },
        {
          label: "Low Stock",
          count: low,
          pct: Math.round((low / total) * 100),
          barClass: "bg-amber-500",
          status: "Low Stock" as const,
        },
        {
          label: "Critical Stock",
          count: critical,
          pct: Math.round((critical / total) * 100),
          barClass: "bg-red-600",
          status: "Critical" as const,
        },
        {
          label: "Expiring / Expired Stock",
          count: expiring,
          pct: Math.round((expiring / total) * 100),
          barClass: "bg-cyan-600",
          status: "Expiring Soon" as const,
        },
      ],
    };
  }, [batches, settings.criticalThresholdDays, settings.expiryAlertDays, settings.lowStockThresholdDays]);

  const expiryRiskBatches = useMemo(() => {
    return batches
      .map((b) => ({
        batch: b,
        med: getMedicine(b.medicineId),
        fac: getFacility(b.facilityId),
        daysLeft: getDaysUntilExpiry(b.expiryDate),
        expiryStatus: getExpiryStatus(b.expiryDate, settings.expiryAlertDays),
      }))
      .filter((x) => x.daysLeft <= 45)
      .sort((a, b) => a.daysLeft - b.daysLeft)
      .slice(0, 6);
  }, [batches, getFacility, getMedicine, settings.expiryAlertDays]);

  return (
    <div className="space-y-6">
      <DemoNoticeBanner />

      {/* Top Executive KPI Grid */}
      <KpiGrid />

      {/* Section A (Stockout Risk Overview) + Section B (Inventory Health) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Stockout Risk Overview</CardTitle>
              <CardDescription>
                Highest-priority facilities ranked by remaining days of stock
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => navigate("/predictions")}
            >
              Open Predictions
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50/70 text-slate-500 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-400">
                  <tr>
                    <th className="px-4 py-3 font-medium">Medicine</th>
                    <th className="px-4 py-3 font-medium">Facility</th>
                    <th className="px-4 py-3 text-right font-medium">Current Stock</th>
                    <th className="px-4 py-3 text-right font-medium">Days Left</th>
                    <th className="px-4 py-3 font-medium">Risk Level</th>
                    <th className="px-4 py-3 font-medium">Predicted Stockout</th>
                    <th className="px-4 py-3 text-right font-medium">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                  {stockoutRows.map(({ batch, med, fac, daysOfStock, risk, stockoutDate }) => (
                    <tr
                      key={batch.id}
                      className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                    >
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900 dark:text-slate-100">
                          {med?.name ?? batch.medicineId}
                        </div>
                        <div className="font-mono text-[11px] text-slate-500">
                          {batch.batchNumber}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-slate-700 dark:text-slate-300">
                        {fac?.shortName ?? batch.facilityId}
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-medium">
                        {batch.quantity} {med?.unit}
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-semibold">
                        {daysOfStock}d
                      </td>
                      <td className="px-4 py-3">
                        <StatusIndicator status={risk} />
                      </td>
                      <td className="px-4 py-3 font-mono text-slate-600 dark:text-slate-300">
                        {formatDateShort(stockoutDate)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() =>
                            navigate(
                              `/predictions?medicine=${encodeURIComponent(batch.medicineId)}&facility=${encodeURIComponent(batch.facilityId)}`
                            )
                          }
                        >
                          View details
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle>Inventory Health</CardTitle>
            <CardDescription>
              Distribution across {inventoryHealth.total} active demo batches
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {inventoryHealth.items.map((item) => (
              <div key={item.label} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <StatusIndicator status={item.status} />
                  <span className="font-mono font-semibold tabular-nums text-slate-800 dark:text-slate-100">
                    {item.count} batches ({item.pct}%)
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-sm bg-slate-100 dark:bg-slate-800">
                  <div
                    className={`h-full ${item.barClass}`}
                    style={{ width: `${Math.min(100, item.pct)}%` }}
                  />
                </div>
              </div>
            ))}

            <div className="border-t border-slate-100 pt-3 dark:border-slate-800">
              <div className="flex items-center justify-between text-xs text-slate-600 dark:text-slate-400">
                <span>Featured Scenario</span>
                <button
                  type="button"
                  onClick={() => navigate("/redistribution")}
                  className="inline-flex items-center gap-1 font-medium text-teal-700 hover:underline dark:text-teal-400"
                >
                  Medicine X Plan <ExternalLink className="h-3 w-3" />
                </button>
              </div>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                Facility A (5 vials) can be safely replenished from Facility B (100 vials, exp Dec 28) via FEFO routing.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Section C (Consumption Trends) + Section D (Expiry Risk) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <ConsumptionTrendChart />
        </div>

        <Card className="lg:col-span-5">
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Expiry Risk Monitor</CardTitle>
              <CardDescription>Batches approaching expiry or quarantined</CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => navigate("/expiry")}
            >
              Expiry Queue
            </Button>
          </CardHeader>
          <CardContent className="divide-y divide-slate-100 p-0 dark:divide-slate-800">
            {expiryRiskBatches.map(({ batch, med, fac, daysLeft, expiryStatus }) => (
              <div
                key={batch.id}
                className="flex items-center justify-between gap-3 px-5 py-3 text-xs"
              >
                <div className="min-w-0">
                  <div className="truncate font-medium text-slate-900 dark:text-slate-100">
                    {med?.name ?? batch.medicineId}
                  </div>
                  <div className="mt-0.5 text-slate-500 dark:text-slate-400">
                    <span>{fac?.shortName}</span>
                    <span aria-hidden="true"> · </span>
                    <span className="font-mono">{batch.batchNumber}</span>
                    <span aria-hidden="true"> · </span>
                    <span className="font-mono">{batch.quantity} {med?.unit}</span>
                  </div>
                </div>
                <div className="shrink-0 text-right">
                  <StatusIndicator status={expiryStatus} />
                  <div className="mt-0.5 font-mono text-[11px] text-slate-500 tabular-nums">
                    {formatDateShort(batch.expiryDate)} ({daysLeft < 0 ? `${Math.abs(daysLeft)}d ago` : `${daysLeft}d`})
                  </div>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Section E (Recent AI Recommendations) + Section F (Recent Activities) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Recent AI Recommendations</CardTitle>
              <CardDescription>
                Explainable decision proposals awaiting review (simulated)
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => navigate("/decisions")}
            >
              Decision Center
            </Button>
          </CardHeader>
          <CardContent className="divide-y divide-slate-100 p-0 dark:divide-slate-800">
            {decisions.slice(0, 4).map((rec) => {
              const med = getMedicine(rec.medicineId);
              const dst = getFacility(rec.destinationFacilityId);
              return (
                <div
                  key={rec.id}
                  className="flex flex-col justify-between gap-3 px-5 py-3.5 sm:flex-row sm:items-center"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                        {rec.title}
                      </span>
                      <StatusIndicator status={rec.status} />
                    </div>
                    <div className="text-xs text-slate-600 dark:text-slate-300">
                      {rec.proposedAction}
                    </div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">
                      <span>{dst?.shortName ?? rec.destinationFacilityId}</span>
                      <span aria-hidden="true"> · </span>
                      <span>{med?.name ?? rec.medicineId}</span>
                      <span aria-hidden="true"> · </span>
                      <span>{rec.evidenceStatus}</span>
                    </div>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setSelectedDecision(rec)}
                  >
                    <Sparkles className="h-3.5 w-3.5 text-teal-600" />
                    View explanation
                  </Button>
                </div>
              );
            })}
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Recent Activities</CardTitle>
              <CardDescription>Latest inventory, alert, and approval events</CardDescription>
            </div>
            <Button variant="outline" size="sm" onClick={() => navigate("/audit")}>
              Full Audit Log
            </Button>
          </CardHeader>
          <CardContent className="divide-y divide-slate-100 p-0 dark:divide-slate-800">
            {auditLogs.slice(0, 5).map((log) => (
              <div key={log.id} className="space-y-1 px-5 py-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900 dark:text-slate-100">
                    {log.action}
                  </span>
                  <span className="font-mono text-[11px] text-slate-400 tabular-nums">
                    {formatTimestamp(log.timestamp)}
                  </span>
                </div>
                <div className="text-slate-600 dark:text-slate-300">
                  {log.affectedFacility} · {log.relatedMedicine}
                </div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400">
                  {log.previousState} → <span className="font-medium text-slate-700 dark:text-slate-200">{log.newState}</span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Recommendation Explanation Modal */}
      <Modal
        open={Boolean(selectedDecision)}
        onClose={() => setSelectedDecision(null)}
        title={selectedDecision?.title ?? "Recommendation Explanation"}
        subtitle={`${selectedDecision?.id} · ${selectedDecision?.evidenceStatus}`}
      >
        {selectedDecision && (
          <div className="space-y-4 text-sm">
            <div className="rounded-md border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-700 dark:bg-slate-900">
              <div className="text-xs font-medium text-slate-500">Suggested Action</div>
              <div className="mt-1 font-medium text-slate-900 dark:text-slate-100">
                {selectedDecision.proposedAction}
              </div>
            </div>

            <div>
              <h3 className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
                Evidence Observed (Simulated)
              </h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-700 dark:text-slate-300">
                {selectedDecision.evidencePoints.map((pt) => (
                  <li key={pt}>{pt}</li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
                Constraints Checked
              </h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-700 dark:text-slate-300">
                {selectedDecision.constraintsChecked.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setSelectedDecision(null)}>
                Close
              </Button>
              <Button
                onClick={() => {
                  setSelectedDecision(null);
                  navigate("/decisions");
                }}
              >
                Open in Decision Center
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
