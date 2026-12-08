import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle } from "lucide-react";
import { ChartDataToggle } from "@/src/components/shared/ChartDataToggle";
import { StatusIndicator } from "@/src/components/shared/StatusIndicator";
import { Button } from "@/src/components/ui/button";
import { Drawer } from "@/src/components/ui/dialog";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import type { InventoryBatch } from "@/src/types";
import {
  getDaysOfStock,
  getDaysUntilExpiry,
  getExpiryStatus,
  getStockStatus,
} from "@/src/utils/calculations";
import { formatDateShort } from "@/src/utils/formatters";

export function InventoryDrawer({
  batch,
  onClose,
  onEdit,
}: {
  batch: InventoryBatch | null;
  onClose: () => void;
  onEdit: (batch: InventoryBatch) => void;
}) {
  const { getFacility, getMedicine, settings } = useMedRelayStore();
  const [chartMode, setChartMode] = useState<"chart" | "table">("chart");

  if (!batch) return null;

  const med = getMedicine(batch.medicineId);
  const fac = getFacility(batch.facilityId);
  const daysOfStock = getDaysOfStock(batch.quantity, batch.averageDailyConsumption);
  const stockStatus = getStockStatus(
    batch,
    settings.criticalThresholdDays,
    settings.lowStockThresholdDays
  );
  const expiryStatus = getExpiryStatus(batch.expiryDate, settings.expiryAlertDays);
  const daysLeft = getDaysUntilExpiry(batch.expiryDate);

  const historyData = batch.recentConsumptionHistory.map((val, idx) => ({
    day: idx === 13 ? "Today" : `D-${13 - idx}`,
    units: val,
  }));

  return (
    <Drawer
      open={Boolean(batch)}
      onClose={onClose}
      title={`${med?.name ?? batch.medicineId}`}
      subtitle={`Batch ${batch.batchNumber} · ${fac?.name ?? batch.facilityId}`}
    >
      <div className="space-y-6">
        {/* Inventory intelligence scope notice */}
        <div className="flex items-start gap-2.5 rounded-md border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
          <span>
            Inventory intelligence record only (synthetic demo data). This platform tracks logistics quantities and expiry windows and does not evaluate clinical suitability for individual patients.
          </span>
        </div>

        {/* Batch Metadata Grid */}
        <div className="grid grid-cols-2 gap-3 rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800">
          <div>
            <div className="text-slate-500">Available Quantity</div>
            <div className="mt-0.5 font-mono text-base font-bold tabular-nums text-slate-900 dark:text-slate-100">
              {batch.quantity} {med?.unit}
            </div>
          </div>
          <div>
            <div className="text-slate-500">Days of Stock</div>
            <div className="mt-0.5 font-mono text-base font-bold tabular-nums text-slate-900 dark:text-slate-100">
              {daysOfStock} days
            </div>
          </div>
          <div>
            <div className="text-slate-500">Stock Status</div>
            <div className="mt-1">
              <StatusIndicator status={stockStatus} />
            </div>
          </div>
          <div>
            <div className="text-slate-500">Expiry Status</div>
            <div className="mt-1 flex items-center gap-2">
              <StatusIndicator status={expiryStatus} />
              <span className="font-mono text-[11px] text-slate-500">
                ({daysLeft < 0 ? `${Math.abs(daysLeft)}d past` : `${daysLeft}d`})
              </span>
            </div>
          </div>
          <div>
            <div className="text-slate-500">Safety Stock Floor</div>
            <div className="mt-0.5 font-mono font-medium tabular-nums">
              {batch.safetyStockUnits} {med?.unit}
            </div>
          </div>
          <div>
            <div className="text-slate-500">Supplier Lead Time</div>
            <div className="mt-0.5 font-mono font-medium tabular-nums">
              {batch.leadTimeDays} days
            </div>
          </div>
          <div>
            <div className="text-slate-500">Expiry Date</div>
            <div className="mt-0.5 font-mono font-medium">
              {formatDateShort(batch.expiryDate)}
            </div>
          </div>
          <div>
            <div className="text-slate-500">Storage Requirement</div>
            <div className="mt-0.5 font-medium">{med?.storageRequirement}</div>
          </div>
        </div>

        {/* Consumption History Chart */}
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-sm font-semibold text-[#0B1F3A] dark:text-slate-100">
              14-Day Consumption History
            </h3>
            <ChartDataToggle mode={chartMode} onChange={setChartMode} />
          </div>

          {chartMode === "chart" ? (
            <div className="h-48 w-full rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={historyData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="day" tick={{ fontSize: 10, fill: "#64748B" }} />
                  <YAxis tick={{ fontSize: 10, fill: "#64748B" }} />
                  <Tooltip />
                  <Bar dataKey="units" fill="#0D9488" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="max-h-48 overflow-auto rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <table className="w-full text-left text-xs tabular-nums">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                    <th className="py-1.5">Day</th>
                    <th className="py-1.5 text-right">Dispensed ({med?.unit})</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {historyData.map((row) => (
                    <tr key={row.day}>
                      <td className="py-1.5">{row.day}</td>
                      <td className="py-1.5 text-right font-mono">{row.units}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Stock Movement History */}
        <div className="space-y-2.5">
          <h3 className="font-display text-sm font-semibold text-[#0B1F3A] dark:text-slate-100">
            Stock Movement History
          </h3>
          <div className="divide-y divide-slate-100 rounded-lg border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
            {batch.movements.map((mov) => (
              <div
                key={mov.id}
                className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-xs"
              >
                <div>
                  <div className="font-medium text-slate-900 dark:text-slate-100">
                    {mov.type}
                  </div>
                  <div className="text-[11px] text-slate-500">{mov.note}</div>
                </div>
                <div className="text-right font-mono tabular-nums">
                  <div
                    className={
                      mov.quantityDelta >= 0
                        ? "font-semibold text-emerald-700 dark:text-emerald-400"
                        : "font-semibold text-slate-700 dark:text-slate-300"
                    }
                  >
                    {mov.quantityDelta > 0 ? `+${mov.quantityDelta}` : mov.quantityDelta}
                  </div>
                  <div className="text-[11px] text-slate-400">{mov.date}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="flex justify-end gap-2 border-t border-slate-200 pt-4 dark:border-slate-800">
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
          <Button
            onClick={() => {
              onClose();
              onEdit(batch);
            }}
          >
            Edit Demo Batch
          </Button>
        </div>
      </div>
    </Drawer>
  );
}
