import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertOctagon, ArrowRight, ShieldAlert } from "lucide-react";
import { DemoNoticeBanner } from "@/src/components/shared/DemoNoticeBanner";
import { EmptyState } from "@/src/components/shared/EmptyState";
import { StatusIndicator } from "@/src/components/shared/StatusIndicator";
import { Button } from "@/src/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/src/components/ui/card";
import { Select } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import {
  getDaysUntilExpiry,
  getExpiryStatus,
} from "@/src/utils/calculations";
import { cn } from "@/src/utils/cn";
import { formatCurrency, formatDateShort, formatNumber } from "@/src/utils/formatters";

type WindowFilter = "7" | "30" | "60" | "EXPIRED" | "ALL";

export function ExpiryIntelligencePage() {
  const navigate = useNavigate();
  const { batches, facilities, medicines, settings, getFacility, getMedicine } =
    useMedRelayStore();

  const [windowFilter, setWindowFilter] = useState<WindowFilter>("60");
  const [facilityFilter, setFacilityFilter] = useState("ALL");
  const [medicineFilter, setMedicineFilter] = useState("ALL");
  const [selectedBatchId, setSelectedBatchId] = useState<string>("BAT-1002");

  const enriched = useMemo(() => {
    return batches
      .map((b) => {
        const med = getMedicine(b.medicineId);
        const fac = getFacility(b.facilityId);
        const daysLeft = getDaysUntilExpiry(b.expiryDate);
        const status = getExpiryStatus(b.expiryDate, settings.expiryAlertDays);
        const projectedUsedBeforeExpiry =
          daysLeft > 0 ? Math.round(b.averageDailyConsumption * daysLeft) : 0;
        const estimatedUnusedAtExpiry =
          daysLeft < 0
            ? b.quantity
            : Math.max(0, b.quantity - projectedUsedBeforeExpiry);
        const wastageValue = estimatedUnusedAtExpiry * (med?.unitReferenceCost ?? 10);

        return {
          batch: b,
          med,
          fac,
          daysLeft,
          status,
          projectedUsedBeforeExpiry,
          estimatedUnusedAtExpiry,
          wastageValue,
        };
      })
      .sort((a, b) => a.daysLeft - b.daysLeft);
  }, [batches, getFacility, getMedicine, settings.expiryAlertDays]);

  const metrics = useMemo(() => {
    const expiringSoon = enriched.filter((x) => x.daysLeft >= 0 && x.daysLeft <= 30);
    const expired = enriched.filter((x) => x.daysLeft < 0);
    const recoverableUnits = expiringSoon.reduce(
      (sum, x) => sum + x.estimatedUnusedAtExpiry,
      0
    );
    const totalWastageExposure = enriched
      .filter((x) => x.daysLeft <= 60)
      .reduce((sum, x) => sum + x.wastageValue, 0);

    return {
      expiringSoonCount: expiringSoon.length,
      expiredCount: expired.length,
      recoverableUnits,
      totalWastageExposure,
    };
  }, [enriched]);

  const filtered = useMemo(() => {
    return enriched.filter((x) => {
      if (facilityFilter !== "ALL" && x.batch.facilityId !== facilityFilter) return false;
      if (medicineFilter !== "ALL" && x.batch.medicineId !== medicineFilter) return false;
      switch (windowFilter) {
        case "7":
          return x.daysLeft >= 0 && x.daysLeft <= 7;
        case "30":
          return x.daysLeft >= 0 && x.daysLeft <= 30;
        case "60":
          return x.daysLeft <= 60;
        case "EXPIRED":
          return x.daysLeft < 0;
        case "ALL":
          return true;
      }
    });
  }, [enriched, facilityFilter, medicineFilter, windowFilter]);

  const selectedItem =
    filtered.find((x) => x.batch.id === selectedBatchId) ?? filtered[0] ?? null;

  return (
    <div className="space-y-6">
      <DemoNoticeBanner contextNote="FEFO (First Expiry, First Out) queues prevent wastage by prioritizing near-expiry non-expired batches. Expired batches are strictly blocked from redistribution." />

      {/* Expiry KPI Summary */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-4">
            <div className="text-xs font-medium text-slate-500">
              Expiring Soon Batches (&le;30d)
            </div>
            <div className="mt-2 font-display text-2xl font-bold text-amber-700 tabular-nums dark:text-amber-400">
              {metrics.expiringSoonCount}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Active non-expired FEFO candidates
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="text-xs font-medium text-slate-500">
              Already Expired Batches
            </div>
            <div className="mt-2 font-display text-2xl font-bold text-red-700 tabular-nums dark:text-red-400">
              {metrics.expiredCount}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Quarantined · Never recommended for transfer
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="text-xs font-medium text-slate-500">
              Potentially Recoverable Stock
            </div>
            <div className="mt-2 font-display text-2xl font-bold text-teal-700 tabular-nums dark:text-teal-400">
              {formatNumber(metrics.recoverableUnits)} units
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Excess units above local burn before expiry
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="text-xs font-medium text-slate-500">
              Estimated Wastage Exposure
            </div>
            <div className="mt-2 font-display text-2xl font-bold text-[#0B1F3A] tabular-nums dark:text-slate-100">
              {formatCurrency(metrics.totalWastageExposure)}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">
              Synthetic reference cost within 60-day window
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="flex flex-col gap-4 p-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                { id: "7", label: "Within 7 Days" },
                { id: "30", label: "Within 30 Days" },
                { id: "60", label: "Within 60 Days" },
                { id: "EXPIRED", label: "Expired Only" },
                { id: "ALL", label: "All Batches" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setWindowFilter(opt.id)}
                className={cn(
                  "rounded-md border px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors",
                  windowFilter === opt.id
                    ? "border-[#0B1F3A] bg-[#0B1F3A] text-white dark:border-teal-500 dark:bg-teal-600"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:w-[420px]">
            <div>
              <label htmlFor="exp-fac" className="mb-1 block text-xs font-medium text-slate-500">
                Facility
              </label>
              <Select
                id="exp-fac"
                value={facilityFilter}
                onChange={(e) => setFacilityFilter(e.target.value)}
              >
                <option value="ALL">All Facilities</option>
                {facilities.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.shortName}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label htmlFor="exp-med" className="mb-1 block text-xs font-medium text-slate-500">
                Medicine
              </label>
              <Select
                id="exp-med"
                value={medicineFilter}
                onChange={(e) => setMedicineFilter(e.target.value)}
              >
                <option value="ALL">All Medicines</option>
                {medicines.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Main Grid: FEFO Queue Table + Wastage Analysis Panel */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader>
            <CardTitle>Batch-Level FEFO Expiry Queue</CardTitle>
            <CardDescription>
              Ordered strictly by earliest expiry date (FEFO #1 dispensed or reallocated first)
            </CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {filtered.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  title="No batches in this expiry window"
                  description="Adjust the expiry day filter or clear facility/medicine filters."
                  actionLabel="View All Batches"
                  onAction={() => {
                    setWindowFilter("ALL");
                    setFacilityFilter("ALL");
                    setMedicineFilter("ALL");
                  }}
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50/70 text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-300">
                    <tr>
                      <th className="px-4 py-3 font-medium">FEFO Order</th>
                      <th className="px-4 py-3 font-medium">Medicine & Batch</th>
                      <th className="px-4 py-3 font-medium">Facility</th>
                      <th className="px-4 py-3 text-right font-medium">On Hand</th>
                      <th className="px-4 py-3 text-right font-medium">At-Risk Excess</th>
                      <th className="px-4 py-3 font-medium">Expiry Date</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                    {filtered.map((row, idx) => {
                      const isExpired = row.daysLeft < 0;
                      const isSelected = selectedItem?.batch.id === row.batch.id;
                      return (
                        <tr
                          key={row.batch.id}
                          onClick={() => setSelectedBatchId(row.batch.id)}
                          className={cn(
                            "cursor-pointer transition-colors",
                            isSelected
                              ? "bg-cyan-50/70 dark:bg-cyan-950/30"
                              : "hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                          )}
                        >
                          <td className="px-4 py-3 font-mono font-semibold">
                            {isExpired ? (
                              <span className="text-red-700 dark:text-red-400">
                                BLOCKED
                              </span>
                            ) : (
                              <span className="text-teal-700 dark:text-teal-400">
                                FEFO #{idx + 1}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <div className="font-medium text-slate-900 dark:text-slate-100">
                              {row.med?.name}
                            </div>
                            <div className="font-mono text-[11px] text-slate-500">
                              {row.batch.batchNumber}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-slate-700 dark:text-slate-300">
                            {row.fac?.shortName}
                          </td>
                          <td className="px-4 py-3 text-right font-mono">
                            {row.batch.quantity} {row.med?.unit}
                          </td>
                          <td className="px-4 py-3 text-right font-mono font-semibold text-amber-700 dark:text-amber-400">
                            {row.estimatedUnusedAtExpiry} {row.med?.unit}
                          </td>
                          <td className="px-4 py-3 font-mono">
                            {formatDateShort(row.batch.expiryDate)}{" "}
                            <span className="text-slate-400">
                              ({isExpired ? `${Math.abs(row.daysLeft)}d past` : `${row.daysLeft}d`})
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            <StatusIndicator status={row.status} />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Expiry Analysis Panel */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle>Expiry Wastage Analysis</CardTitle>
            <CardDescription>
              Why the selected batch is exposed to potential wastage
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {selectedItem ? (
              <>
                <div className="border-b border-slate-100 pb-3 dark:border-slate-800">
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {selectedItem.med?.name}
                  </div>
                  <div className="mt-0.5 font-mono text-xs text-slate-500">
                    Batch {selectedItem.batch.batchNumber} · {selectedItem.fac?.shortName}
                  </div>
                </div>

                {selectedItem.daysLeft < 0 ? (
                  <div className="flex items-start gap-2.5 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300">
                    <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0" />
                    <div>
                      <div className="font-semibold">
                        Expired Batch — Transfer Strictly Blocked
                      </div>
                      <p className="mt-1">
                        This batch passed its expiry date ({formatDateShort(selectedItem.batch.expiryDate)}). MedRelay AI never recommends redistributing expired stock. Quarantine and log disposal per protocol.
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-3 text-xs text-slate-600 dark:text-slate-300">
                    <div className="flex items-start gap-2 rounded-md border border-slate-200 bg-slate-50 p-3 dark:border-slate-700 dark:bg-slate-900">
                      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                      <div>
                        <span className="font-semibold text-slate-900 dark:text-slate-100">
                          Projected Wastage Mechanism:
                        </span>{" "}
                        At {selectedItem.batch.averageDailyConsumption} {selectedItem.med?.unit}/day, {selectedItem.fac?.shortName} will consume approximately{" "}
                        <span className="font-mono font-semibold">
                          {selectedItem.projectedUsedBeforeExpiry}
                        </span>{" "}
                        units over the remaining {selectedItem.daysLeft} days—leaving{" "}
                        <span className="font-mono font-semibold text-amber-700 dark:text-amber-400">
                          {selectedItem.estimatedUnusedAtExpiry}
                        </span>{" "}
                        units unused (~{formatCurrency(selectedItem.wastageValue)} reference exposure).
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <div className="font-semibold text-slate-900 dark:text-slate-100">
                        FEFO Operational Guidance
                      </div>
                      <ul className="list-disc space-y-1 pl-4">
                        <li>Prioritize local dispensing from {selectedItem.batch.batchNumber} before newer batches.</li>
                        {selectedItem.estimatedUnusedAtExpiry > 0 && (
                          <li>
                            Evaluate safe redistribution to partner facilities with immediate shortages before shelf life drops under 7 days.
                          </li>
                        )}
                      </ul>
                    </div>

                    {selectedItem.estimatedUnusedAtExpiry > 0 && (
                      <Button
                        size="sm"
                        className="w-full"
                        onClick={() => navigate("/redistribution")}
                      >
                        Review Redistribution Matches
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </div>
                )}
              </>
            ) : (
              <p className="text-xs text-slate-500">
                Select a batch row to inspect its wastage risk breakdown.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
