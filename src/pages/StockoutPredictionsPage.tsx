import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, ArrowRight } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { ChartDataToggle } from "@/src/components/shared/ChartDataToggle";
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
  buildForecastSeries,
  getDaysOfStock,
  getPredictedStockoutDate,
  getRiskEvidence,
  getRiskLevelFromDays,
} from "@/src/utils/calculations";
import { cn } from "@/src/utils/cn";
import { formatDateShort } from "@/src/utils/formatters";

export function StockoutPredictionsPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { batches, facilities, medicines, getFacility, getMedicine } =
    useMedRelayStore();

  const [horizon, setHorizon] = useState<7 | 14 | 30>(14);
  const [medicineFilter, setMedicineFilter] = useState<string>(
    searchParams.get("medicine") ?? "ALL"
  );
  const [facilityFilter, setFacilityFilter] = useState<string>(
    searchParams.get("facility") ?? "ALL"
  );
  const [selectedBatchId, setSelectedBatchId] = useState<string>("BAT-1001");
  const [chartMode, setChartMode] = useState<"chart" | "table">("chart");

  useEffect(() => {
    const m = searchParams.get("medicine");
    const f = searchParams.get("facility");
    if (m) setMedicineFilter(m);
    if (f) setFacilityFilter(f);
    if (m || f) {
      const match = batches.find(
        (b) => (!m || b.medicineId === m) && (!f || b.facilityId === f)
      );
      if (match) setSelectedBatchId(match.id);
    }
  }, [batches, searchParams]);

  const predictions = useMemo(() => {
    return batches
      .filter((b) => {
        if (medicineFilter !== "ALL" && b.medicineId !== medicineFilter) return false;
        if (facilityFilter !== "ALL" && b.facilityId !== facilityFilter) return false;
        return true;
      })
      .map((b) => {
        const med = getMedicine(b.medicineId);
        const fac = getFacility(b.facilityId);
        const daysLeft = getDaysOfStock(b.quantity, b.averageDailyConsumption);
        const forecastedDemand = Math.round(b.averageDailyConsumption * horizon);
        const risk = getRiskLevelFromDays(daysLeft, b.leadTimeDays);
        const stockoutDate = getPredictedStockoutDate(b.quantity, b.averageDailyConsumption);
        return {
          batch: b,
          med,
          fac,
          daysLeft,
          forecastedDemand,
          risk,
          stockoutDate,
        };
      })
      .sort((a, b) => a.daysLeft - b.daysLeft);
  }, [batches, facilityFilter, getFacility, getMedicine, horizon, medicineFilter]);

  const activeItem =
    predictions.find((p) => p.batch.id === selectedBatchId) ?? predictions[0] ?? null;

  const forecastSeries = useMemo(() => {
    if (!activeItem) return [];
    return buildForecastSeries(activeItem.batch, horizon);
  }, [activeItem, horizon]);

  const evidence = useMemo(() => {
    if (!activeItem) return [];
    return getRiskEvidence(activeItem.batch, activeItem.med);
  }, [activeItem]);

  return (
    <div className="space-y-6">
      <DemoNoticeBanner contextNote="Forecast projections use deterministic synthetic consumption baselines (not a live ML model or accuracy score)." />

      {/* Controls */}
      <Card>
        <CardContent className="flex flex-col gap-4 p-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-2 lg:max-w-2xl">
            <div>
              <label
                htmlFor="pred-medicine"
                className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400"
              >
                Filter by Medicine
              </label>
              <Select
                id="pred-medicine"
                value={medicineFilter}
                onChange={(e) => setMedicineFilter(e.target.value)}
              >
                <option value="ALL">All Medicines ({medicines.length})</option>
                {medicines.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label
                htmlFor="pred-facility"
                className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400"
              >
                Filter by Facility
              </label>
              <Select
                id="pred-facility"
                value={facilityFilter}
                onChange={(e) => setFacilityFilter(e.target.value)}
              >
                <option value="ALL">All Facilities ({facilities.length})</option>
                {facilities.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.shortName}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-slate-500">Forecast Window:</span>
            <div
              role="group"
              aria-label="Forecast horizon"
              className="inline-flex rounded-md border border-slate-200 bg-slate-100 p-0.5 dark:border-slate-700 dark:bg-slate-800"
            >
              {([7, 14, 30] as const).map((days) => (
                <button
                  key={days}
                  type="button"
                  onClick={() => setHorizon(days)}
                  className={cn(
                    "rounded px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors",
                    horizon === days
                      ? "bg-white text-[#0B1F3A] shadow-xs dark:bg-slate-900 dark:text-slate-100"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                  )}
                >
                  {days}-Day Forecast
                </button>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      {!activeItem ? (
        <EmptyState
          title="No forecast records match your filter"
          description="Clear the medicine or facility filter to inspect stockout predictions across the network."
          actionLabel="Show All Predictions"
          onAction={() => {
            setMedicineFilter("ALL");
            setFacilityFilter("ALL");
          }}
        />
      ) : (
        <>
          {/* Forecast Chart + Risk Explanation Panel */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-8">
              <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle>
                    {activeItem.med?.name} — {activeItem.fac?.shortName}
                  </CardTitle>
                  <CardDescription>
                    Solid line: historical observed stock · Dashed line: {horizon}-day projected stock · Amber line: safety threshold ({activeItem.batch.safetyStockUnits} {activeItem.med?.unit})
                  </CardDescription>
                </div>
                <ChartDataToggle mode={chartMode} onChange={setChartMode} />
              </CardHeader>
              <CardContent>
                {chartMode === "chart" ? (
                  <div className="h-[300px] w-full" aria-label="Historical vs forecasted stock chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart
                        data={forecastSeries}
                        margin={{ top: 10, right: 20, left: -8, bottom: 0 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis
                          dataKey="dayLabel"
                          tick={{ fontSize: 11, fill: "#64748B" }}
                          interval="preserveStartEnd"
                        />
                        <YAxis tick={{ fontSize: 11, fill: "#64748B" }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#FFFFFF",
                            borderColor: "#E2E8F0",
                            borderRadius: "6px",
                            fontSize: "12px",
                          }}
                        />
                        <Legend wrapperStyle={{ fontSize: "12px" }} />
                        <ReferenceLine
                          y={activeItem.batch.safetyStockUnits}
                          stroke="#D97706"
                          strokeDasharray="4 4"
                          label={{
                            value: "Safety Stock",
                            position: "insideTopRight",
                            fill: "#D97706",
                            fontSize: 11,
                          }}
                        />
                        <ReferenceLine
                          x="Today"
                          stroke="#94A3B8"
                          strokeDasharray="2 2"
                        />
                        <Line
                          type="monotone"
                          dataKey="historicalStock"
                          name="Observed Stock (Historical)"
                          stroke="#0B1F3A"
                          strokeWidth={2.5}
                          dot={{ r: 3 }}
                          connectNulls={false}
                        />
                        <Line
                          type="monotone"
                          dataKey="forecastedStock"
                          name="Projected Stock (Simulated Forecast)"
                          stroke="#0891B2"
                          strokeWidth={2.5}
                          strokeDasharray="6 4"
                          dot={false}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                ) : (
                  <div className="max-h-[300px] overflow-auto">
                    <table className="w-full text-left text-xs tabular-nums">
                      <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                        <tr>
                          <th className="py-2 pr-3 font-medium">Day</th>
                          <th className="py-2 pr-3 text-right font-medium">Observed Stock</th>
                          <th className="py-2 pr-3 text-right font-medium">Forecasted Stock</th>
                          <th className="py-2 pr-3 text-right font-medium">Safety Threshold</th>
                          <th className="py-2 text-right font-medium">Daily Demand</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {forecastSeries.map((pt) => (
                          <tr key={pt.dayLabel}>
                            <td className="py-1.5 pr-3 font-medium">{pt.dayLabel}</td>
                            <td className="py-1.5 pr-3 text-right font-mono">
                              {pt.historicalStock ?? "—"}
                            </td>
                            <td className="py-1.5 pr-3 text-right font-mono text-cyan-700 dark:text-cyan-400">
                              {pt.forecastedStock ?? "—"}
                            </td>
                            <td className="py-1.5 pr-3 text-right font-mono">
                              {pt.safetyStock}
                            </td>
                            <td className="py-1.5 text-right font-mono">
                              {pt.dailyDemand}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Risk Explanation Panel */}
            <Card className="lg:col-span-4">
              <CardHeader>
                <CardTitle>Why is this medicine at risk?</CardTitle>
                <CardDescription>
                  Transparent evidence derived from synthetic batch metrics
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3 dark:border-slate-800">
                  <span className="text-xs text-slate-500">Current Risk Level</span>
                  <StatusIndicator status={activeItem.risk} />
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs tabular-nums">
                  <div>
                    <div className="text-slate-500">Current Inventory</div>
                    <div className="mt-0.5 font-mono font-semibold text-slate-900 dark:text-slate-100">
                      {activeItem.batch.quantity} {activeItem.med?.unit}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Est. Days Remaining</div>
                    <div className="mt-0.5 font-mono font-semibold text-slate-900 dark:text-slate-100">
                      {activeItem.daysLeft} days
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">{horizon}-Day Demand</div>
                    <div className="mt-0.5 font-mono font-semibold text-slate-900 dark:text-slate-100">
                      {activeItem.forecastedDemand} {activeItem.med?.unit}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Supplier Lead Time</div>
                    <div className="mt-0.5 font-mono font-semibold text-slate-900 dark:text-slate-100">
                      {activeItem.batch.leadTimeDays} days
                    </div>
                  </div>
                </div>

                <div className="space-y-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                  <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                    Supporting Evidence
                  </div>
                  <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-300">
                    {evidence.map((reason) => (
                      <li key={reason} className="flex items-start gap-2">
                        <AlertCircle
                          className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600"
                          aria-hidden="true"
                        />
                        <span>{reason}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="flex flex-wrap gap-2 pt-2">
                  <Button
                    size="sm"
                    onClick={() => navigate("/redistribution")}
                    className="flex-1"
                  >
                    Find Redistribution Match
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => navigate("/simulator")}
                  >
                    Simulate
                  </Button>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Prediction Table */}
          <Card>
            <CardHeader>
              <CardTitle>Network Stockout Risk Queue ({horizon}-Day Horizon)</CardTitle>
              <CardDescription>
                Select any row to inspect its historical vs. projected stock trajectory above
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50/70 text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-300">
                    <tr>
                      <th className="px-4 py-3 font-medium">Medicine</th>
                      <th className="px-4 py-3 font-medium">Facility</th>
                      <th className="px-4 py-3 text-right font-medium">Current Stock</th>
                      <th className="px-4 py-3 text-right font-medium">Safety Stock</th>
                      <th className="px-4 py-3 text-right font-medium">{horizon}d Demand</th>
                      <th className="px-4 py-3 text-right font-medium">Lead Time</th>
                      <th className="px-4 py-3 text-right font-medium">Days Until Stockout</th>
                      <th className="px-4 py-3 font-medium">Est. Stockout Date</th>
                      <th className="px-4 py-3 font-medium">Risk Level</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                    {predictions.map((row) => {
                      const isSelected = row.batch.id === activeItem.batch.id;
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
                          <td className="px-4 py-3 font-medium text-slate-900 dark:text-slate-100">
                            {row.med?.name}
                          </td>
                          <td className="px-4 py-3 text-slate-700 dark:text-slate-300">
                            {row.fac?.shortName}
                          </td>
                          <td className="px-4 py-3 text-right font-mono font-semibold">
                            {row.batch.quantity} {row.med?.unit}
                          </td>
                          <td className="px-4 py-3 text-right font-mono text-slate-500">
                            {row.batch.safetyStockUnits}
                          </td>
                          <td className="px-4 py-3 text-right font-mono">
                            {row.forecastedDemand}
                          </td>
                          <td className="px-4 py-3 text-right font-mono">
                            {row.batch.leadTimeDays}d
                          </td>
                          <td className="px-4 py-3 text-right font-mono font-semibold">
                            {row.daysLeft}d
                          </td>
                          <td className="px-4 py-3 font-mono text-slate-600 dark:text-slate-300">
                            {formatDateShort(row.stockoutDate)}
                          </td>
                          <td className="px-4 py-3">
                            <StatusIndicator status={row.risk} />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
