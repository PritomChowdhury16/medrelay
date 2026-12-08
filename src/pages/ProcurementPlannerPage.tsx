import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CheckCircle2, FileText } from "lucide-react";
import { ChartDataToggle } from "@/src/components/shared/ChartDataToggle";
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
import { Select } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import { formatCurrency, formatNumber } from "@/src/utils/formatters";

export function ProcurementPlannerPage() {
  const {
    procurementPlans,
    suppliers,
    getFacility,
    getMedicine,
    updateProcurementPlan,
  } = useMedRelayStore();

  const [selectedPlanId, setSelectedPlanId] = useState<string>(
    procurementPlans[0]?.id ?? "PROC-001"
  );
  const [chartMode, setChartMode] = useState<"chart" | "table">("chart");

  const activePlan =
    procurementPlans.find((p) => p.id === selectedPlanId) ?? procurementPlans[0];

  const demandChartData = useMemo(() => {
    return procurementPlans.map((plan) => {
      const med = getMedicine(plan.medicineId);
      const fac = getFacility(plan.facilityId);
      return {
        label: `${med?.id ?? plan.medicineId} (${fac?.shortName ?? plan.facilityId})`,
        currentStock: plan.currentStock,
        forecastedDemand: plan.forecasted30DayDemand,
        suggestedOrder: plan.suggestedQuantity,
      };
    });
  }, [getFacility, getMedicine, procurementPlans]);

  return (
    <div className="space-y-6">
      <DemoNoticeBanner contextNote="Procurement quantities use illustrative formula calculations (30-day demand + safety stock - current stock) and synthetic supplier benchmarks, not live vendor quotations." />

      {/* Top Grid: Demand Trend Chart + Procurement Explanation Panel */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>30-Day Forecasted Demand vs. Current Stock</CardTitle>
              <CardDescription>
                Illustrative replenishment gaps across high-priority facilities
              </CardDescription>
            </div>
            <ChartDataToggle mode={chartMode} onChange={setChartMode} />
          </CardHeader>
          <CardContent>
            {chartMode === "chart" ? (
              <div className="h-[280px] w-full" aria-label="Procurement demand vs current stock chart">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={demandChartData}
                    margin={{ top: 8, right: 16, left: -12, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#64748B" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748B" }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar dataKey="currentStock" name="Current Stock" fill="#0B1F3A" />
                    <Bar dataKey="forecastedDemand" name="30-Day Demand" fill="#0891B2" />
                    <Bar dataKey="suggestedOrder" name="Suggested Order" fill="#0D9488" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="max-h-[280px] overflow-auto">
                <table className="w-full text-left text-xs tabular-nums">
                  <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                    <tr>
                      <th className="py-2 pr-3 font-medium">Item & Facility</th>
                      <th className="py-2 pr-3 text-right font-medium">Current</th>
                      <th className="py-2 pr-3 text-right font-medium">30d Demand</th>
                      <th className="py-2 text-right font-medium">Suggested Order</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {demandChartData.map((row) => (
                      <tr key={row.label}>
                        <td className="py-2 pr-3 font-medium">{row.label}</td>
                        <td className="py-2 pr-3 text-right font-mono">{row.currentStock}</td>
                        <td className="py-2 pr-3 text-right font-mono">{row.forecastedDemand}</td>
                        <td className="py-2 text-right font-mono font-semibold text-teal-700 dark:text-teal-400">
                          {row.suggestedOrder}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Procurement Explanation Panel */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Procurement Calculation Breakdown</CardTitle>
            <CardDescription>
              Transparent formula applied to selected purchase line
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            {activePlan && (
              <>
                <div className="border-b border-slate-100 pb-3 dark:border-slate-800">
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {getMedicine(activePlan.medicineId)?.name}
                  </div>
                  <div className="text-slate-500">
                    {getFacility(activePlan.facilityId)?.name}
                  </div>
                </div>

                <div className="rounded-md border border-slate-200 bg-slate-50 p-3 font-mono text-[11px] dark:border-slate-800 dark:bg-slate-900">
                  Suggested Qty = 30d Demand ({activePlan.forecasted30DayDemand}) + Safety Stock (
                  {activePlan.safetyStock}) - Current Stock ({activePlan.currentStock}) ={" "}
                  <strong className="text-teal-700 dark:text-teal-400">
                    {activePlan.suggestedQuantity}{" "}
                    {getMedicine(activePlan.medicineId)?.unit}
                  </strong>
                </div>

                <p className="text-slate-600 dark:text-slate-300">
                  {activePlan.rationale}
                </p>

                <div className="grid grid-cols-2 gap-3 rounded-md border border-slate-200 p-3 tabular-nums dark:border-slate-800">
                  <div>
                    <div className="text-slate-500">Illustrative Reference Cost</div>
                    <div className="mt-0.5 font-mono text-sm font-bold">
                      {formatCurrency(
                        activePlan.suggestedQuantity *
                          (getMedicine(activePlan.medicineId)?.unitReferenceCost ?? 10)
                      )}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Expected Lead Time</div>
                    <div className="mt-0.5 font-mono text-sm font-bold">
                      {suppliers.find((s) => s.id === activePlan.selectedSupplierId)
                        ?.leadTimeDays ?? activePlan.leadTimeDays}{" "}
                      days
                    </div>
                  </div>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recommended Purchase List */}
      <Card>
        <CardHeader>
          <CardTitle>Recommended Purchase List</CardTitle>
          <CardDescription>
            Select supplier options and stage draft or approved demo purchase orders
          </CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50/70 text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-300">
                <tr>
                  <th className="px-4 py-3 font-medium">Medicine & Facility</th>
                  <th className="px-4 py-3 text-right font-medium">Current</th>
                  <th className="px-4 py-3 text-right font-medium">Safety</th>
                  <th className="px-4 py-3 text-right font-medium">30d Demand</th>
                  <th className="px-4 py-3 text-right font-medium">Suggested Qty</th>
                  <th className="px-4 py-3 font-medium">Assigned Supplier (Demo)</th>
                  <th className="px-4 py-3 font-medium">Priority</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                {procurementPlans.map((plan) => {
                  const med = getMedicine(plan.medicineId);
                  const fac = getFacility(plan.facilityId);
                  const isSelected = plan.id === activePlan?.id;
                  return (
                    <tr
                      key={plan.id}
                      onClick={() => setSelectedPlanId(plan.id)}
                      className={
                        isSelected
                          ? "bg-cyan-50/60 dark:bg-cyan-950/25"
                          : "hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                      }
                    >
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900 dark:text-slate-100">
                          {med?.name}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {fac?.shortName} · Lead {plan.leadTimeDays}d
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right font-mono">{plan.currentStock}</td>
                      <td className="px-4 py-3 text-right font-mono text-slate-500">
                        {plan.safetyStock}
                      </td>
                      <td className="px-4 py-3 text-right font-mono">
                        {plan.forecasted30DayDemand}
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-bold text-teal-700 dark:text-teal-400">
                        {formatNumber(plan.suggestedQuantity)} {med?.unit}
                      </td>
                      <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                        <Select
                          aria-label={`Supplier for ${plan.id}`}
                          value={plan.selectedSupplierId}
                          onChange={(e) =>
                            updateProcurementPlan(plan.id, {
                              selectedSupplierId: e.target.value,
                            })
                          }
                          className="h-8 text-xs"
                        >
                          {suppliers.map((sup) => (
                            <option key={sup.id} value={sup.id}>
                              {sup.name} ({sup.leadTimeDays}d)
                            </option>
                          ))}
                        </Select>
                      </td>
                      <td className="px-4 py-3">
                        <StatusIndicator status={plan.priority} />
                      </td>
                      <td className="px-4 py-3">
                        <StatusIndicator status={plan.status} />
                      </td>
                      <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                        <div className="inline-flex gap-1.5">
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={plan.status !== "Recommended"}
                            onClick={() =>
                              updateProcurementPlan(plan.id, { status: "Draft Order" })
                            }
                          >
                            <FileText className="h-3.5 w-3.5" />
                            Stage Draft
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={plan.status === "Approved"}
                            onClick={() =>
                              updateProcurementPlan(plan.id, { status: "Approved" })
                            }
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Approve
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Supplier Comparison */}
      <Card>
        <CardHeader>
          <CardTitle>Synthetic Supplier Comparison</CardTitle>
          <CardDescription>
            Illustrative lead times, reliability benchmarks, and cold-chain capabilities
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {suppliers.map((sup) => (
            <div
              key={sup.id}
              className="rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="font-semibold text-slate-900 dark:text-slate-100">
                  {sup.name}
                </div>
                <span className="font-mono text-[11px] text-teal-700 dark:text-teal-400">
                  {sup.contractTier}
                </span>
              </div>
              <div className="mt-1 text-slate-500">{sup.region}</div>
              <div className="mt-3 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3 tabular-nums dark:border-slate-800">
                <div>
                  <div className="text-slate-500">Lead Time</div>
                  <div className="font-mono font-semibold">{sup.leadTimeDays} days</div>
                </div>
                <div>
                  <div className="text-slate-500">Reliability (Demo)</div>
                  <div className="font-mono font-semibold">{sup.reliabilityScorePct}%</div>
                </div>
                <div>
                  <div className="text-slate-500">Min Order</div>
                  <div className="font-mono font-semibold">{sup.minOrderUnits} units</div>
                </div>
                <div>
                  <div className="text-slate-500">Cold Chain</div>
                  <div className="font-medium">
                    {sup.coldChainCertified ? "2–8°C Certified" : "Ambient Only"}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
