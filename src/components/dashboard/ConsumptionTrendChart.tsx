import { useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartDataToggle } from "@/src/components/shared/ChartDataToggle";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/src/components/ui/card";
import { Select } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import { cn } from "@/src/utils/cn";

export function ConsumptionTrendChart() {
  const { medicines, batches, getFacility } = useMedRelayStore();
  const [selectedMedicineId, setSelectedMedicineId] = useState<string>("MED-X01");
  const [granularity, setGranularity] = useState<"daily" | "weekly">("daily");
  const [viewMode, setViewMode] = useState<"chart" | "table">("chart");

  const medicine = medicines.find((m) => m.id === selectedMedicineId) ?? medicines[0];

  const matchingBatches = useMemo(
    () => batches.filter((b) => b.medicineId === selectedMedicineId),
    [batches, selectedMedicineId]
  );

  const chartData = useMemo(() => {
    if (matchingBatches.length === 0) return [];
    const daysCount = 14;
    const dailyRows = Array.from({ length: daysCount }, (_, idx) => {
      const dayNumber = idx - 13;
      const row: Record<string, string | number> = {
        period: dayNumber === 0 ? "Today" : `Day ${dayNumber}`,
      };
      let total = 0;
      matchingBatches.forEach((b) => {
        const fac = getFacility(b.facilityId);
        const key = fac?.shortName ?? b.facilityId;
        const val = Number((b.recentConsumptionHistory[idx] ?? b.averageDailyConsumption).toFixed(1));
        row[key] = val;
        total += val;
      });
      row["Network Total"] = Number(total.toFixed(1));
      return row;
    });

    if (granularity === "daily") return dailyRows;

    // Aggregate into 2 weekly windows (Week -1, Current Week) + 2 prior synthetic baseline weeks
    const week1Sum: Record<string, number> = {};
    const week2Sum: Record<string, number> = {};
    const facilityKeys = matchingBatches.map((b) => getFacility(b.facilityId)?.shortName ?? b.facilityId);

    facilityKeys.forEach((k) => {
      week1Sum[k] = Number(
        dailyRows.slice(0, 7).reduce((acc, r) => acc + Number(r[k] ?? 0), 0).toFixed(1)
      );
      week2Sum[k] = Number(
        dailyRows.slice(7, 14).reduce((acc, r) => acc + Number(r[k] ?? 0), 0).toFixed(1)
      );
    });

    const makeWeekRow = (label: string, source: Record<string, number>, scale: number) => {
      const out: Record<string, string | number> = { period: label };
      let total = 0;
      facilityKeys.forEach((k) => {
        const v = Number((source[k] * scale).toFixed(1));
        out[k] = v;
        total += v;
      });
      out["Network Total"] = Number(total.toFixed(1));
      return out;
    };

    return [
      makeWeekRow("Week -3", week1Sum, 0.92),
      makeWeekRow("Week -2", week1Sum, 0.96),
      makeWeekRow("Week -1", week1Sum, 1.0),
      makeWeekRow("Current Wk", week2Sum, 1.0),
    ];
  }, [getFacility, granularity, matchingBatches]);

  const facilitySeriesKeys = useMemo(() => {
    const keys = new Set<string>();
    matchingBatches.forEach((b) => {
      keys.add(getFacility(b.facilityId)?.shortName ?? b.facilityId);
    });
    return Array.from(keys);
  }, [getFacility, matchingBatches]);

  const seriesColors = ["#0B1F3A", "#0D9488", "#0891B2", "#D97706"];

  return (
    <Card className="flex flex-col">
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle>Consumption Trends</CardTitle>
          <CardDescription>
            {medicine?.name} ({medicine?.unit}) · Synthetic usage trajectory
          </CardDescription>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="w-56">
            <label htmlFor="trend-medicine-select" className="sr-only">
              Select medicine for consumption trend
            </label>
            <Select
              id="trend-medicine-select"
              value={selectedMedicineId}
              onChange={(e) => setSelectedMedicineId(e.target.value)}
            >
              {medicines.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </Select>
          </div>

          <div
            role="group"
            aria-label="Consumption granularity"
            className="inline-flex rounded-md border border-slate-200 bg-slate-100 p-0.5 dark:border-slate-700 dark:bg-slate-800"
          >
            {(["daily", "weekly"] as const).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => setGranularity(mode)}
                className={cn(
                  "rounded px-2.5 py-1 text-xs font-medium capitalize whitespace-nowrap transition-colors",
                  granularity === mode
                    ? "bg-white text-[#0B1F3A] shadow-xs dark:bg-slate-900 dark:text-slate-100"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
                )}
              >
                {mode}
              </button>
            ))}
          </div>

          <ChartDataToggle mode={viewMode} onChange={setViewMode} />
        </div>
      </CardHeader>

      <CardContent className="flex-1">
        {chartData.length === 0 ? (
          <p className="py-12 text-center text-xs text-slate-500">
            No consumption history available for the selected medicine.
          </p>
        ) : viewMode === "chart" ? (
          <div className="h-[270px] w-full" aria-label="Consumption trend line chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="period" tick={{ fontSize: 11, fill: "#64748B" }} />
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
                {facilitySeriesKeys.map((key, idx) => (
                  <Line
                    key={key}
                    type="monotone"
                    dataKey={key}
                    stroke={seriesColors[idx % seriesColors.length]}
                    strokeWidth={2}
                    dot={{ r: 2.5 }}
                    activeDot={{ r: 4 }}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="max-h-[270px] overflow-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <tr>
                  <th className="py-2 pr-3 font-medium">Period</th>
                  {facilitySeriesKeys.map((k) => (
                    <th key={k} className="py-2 pr-3 text-right font-medium">
                      {k}
                    </th>
                  ))}
                  <th className="py-2 text-right font-medium">Network Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                {chartData.map((row) => (
                  <tr key={String(row.period)}>
                    <td className="py-2 pr-3 font-medium">{row.period}</td>
                    {facilitySeriesKeys.map((k) => (
                      <td key={k} className="py-2 pr-3 text-right font-mono">
                        {row[k]}
                      </td>
                    ))}
                    <td className="py-2 text-right font-mono font-semibold">
                      {row["Network Total"]}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
