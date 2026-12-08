import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Eye,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { AddEditBatchModal } from "@/src/components/inventory/AddEditBatchModal";
import { InventoryDrawer } from "@/src/components/inventory/InventoryDrawer";
import { DemoNoticeBanner } from "@/src/components/shared/DemoNoticeBanner";
import { EmptyState } from "@/src/components/shared/EmptyState";
import { StatusIndicator } from "@/src/components/shared/StatusIndicator";
import { Button } from "@/src/components/ui/button";
import { Card, CardContent } from "@/src/components/ui/card";
import { Input, Select } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import type { InventoryBatch } from "@/src/types";
import {
  getDaysOfStock,
  getExpiryStatus,
  getStockStatus,
} from "@/src/utils/calculations";
import { formatDateShort } from "@/src/utils/formatters";

type SortKey =
  | "medicineName"
  | "medicineId"
  | "facility"
  | "quantity"
  | "daily"
  | "daysOfStock"
  | "expiryDate";

export function InventoryExplorerPage() {
  const [searchParams] = useSearchParams();
  const {
    batches,
    facilities,
    settings,
    getFacility,
    getMedicine,
    deleteBatch,
  } = useMedRelayStore();

  const [searchQuery, setSearchQuery] = useState(searchParams.get("q") ?? "");
  const [facilityFilter, setFacilityFilter] = useState("ALL");
  const [stockFilter, setStockFilter] = useState("ALL");
  const [expiryFilter, setExpiryFilter] = useState("ALL");
  const [sortKey, setSortKey] = useState<SortKey>("daysOfStock");
  const [sortAsc, setSortAsc] = useState(true);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [drawerBatchId, setDrawerBatchId] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingBatch, setEditingBatch] = useState<InventoryBatch | null>(null);

  useEffect(() => {
    const q = searchParams.get("q");
    if (q !== null) {
      setSearchQuery(q);
      setPage(1);
    }
  }, [searchParams]);

  const enriched = useMemo(() => {
    return batches.map((b) => {
      const med = getMedicine(b.medicineId);
      const fac = getFacility(b.facilityId);
      const daysOfStock = getDaysOfStock(b.quantity, b.averageDailyConsumption);
      const stockStatus = getStockStatus(
        b,
        settings.criticalThresholdDays,
        settings.lowStockThresholdDays
      );
      const expiryStatus = getExpiryStatus(b.expiryDate, settings.expiryAlertDays);
      return {
        batch: b,
        medicineName: med?.name ?? b.medicineId,
        unit: med?.unit ?? "units",
        facilityName: fac?.shortName ?? b.facilityId,
        daysOfStock,
        stockStatus,
        expiryStatus,
      };
    });
  }, [
    batches,
    getFacility,
    getMedicine,
    settings.criticalThresholdDays,
    settings.expiryAlertDays,
    settings.lowStockThresholdDays,
  ]);

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return enriched
      .filter((row) => {
        if (q) {
          const matchesText =
            row.medicineName.toLowerCase().includes(q) ||
            row.batch.medicineId.toLowerCase().includes(q) ||
            row.batch.batchNumber.toLowerCase().includes(q) ||
            row.facilityName.toLowerCase().includes(q);
          if (!matchesText) return false;
        }
        if (facilityFilter !== "ALL" && row.batch.facilityId !== facilityFilter) {
          return false;
        }
        if (stockFilter !== "ALL" && row.stockStatus !== stockFilter) {
          return false;
        }
        if (expiryFilter !== "ALL" && row.expiryStatus !== expiryFilter) {
          return false;
        }
        return true;
      })
      .sort((a, b) => {
        let cmp = 0;
        switch (sortKey) {
          case "medicineName":
            cmp = a.medicineName.localeCompare(b.medicineName);
            break;
          case "medicineId":
            cmp = a.batch.medicineId.localeCompare(b.batch.medicineId);
            break;
          case "facility":
            cmp = a.facilityName.localeCompare(b.facilityName);
            break;
          case "quantity":
            cmp = a.batch.quantity - b.batch.quantity;
            break;
          case "daily":
            cmp = a.batch.averageDailyConsumption - b.batch.averageDailyConsumption;
            break;
          case "daysOfStock":
            cmp = a.daysOfStock - b.daysOfStock;
            break;
          case "expiryDate":
            cmp = a.batch.expiryDate.localeCompare(b.batch.expiryDate);
            break;
        }
        return sortAsc ? cmp : -cmp;
      });
  }, [
    enriched,
    expiryFilter,
    facilityFilter,
    searchQuery,
    sortAsc,
    sortKey,
    stockFilter,
  ]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedRows = filtered.slice((safePage - 1) * pageSize, safePage * pageSize);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortAsc((prev) => !prev);
    } else {
      setSortKey(key);
      setSortAsc(true);
    }
  };

  const drawerBatch = batches.find((b) => b.id === drawerBatchId) ?? null;

  return (
    <div className="space-y-5">
      <DemoNoticeBanner contextNote="Batch-level inventory records are synthetic demo values for supply-chain operations only, never for clinical patient suitability." />

      {/* Toolbar & Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label
                  htmlFor="inv-search"
                  className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400"
                >
                  Search Medicine / ID / Batch
                </label>
                <div className="relative">
                  <Search
                    className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
                    aria-hidden="true"
                  />
                  <Input
                    id="inv-search"
                    value={searchQuery}
                    onChange={(e) => {
                      setSearchQuery(e.target.value);
                      setPage(1);
                    }}
                    placeholder="e.g. Medicine X, MED-X01..."
                    className="pl-8"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="inv-facility"
                  className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400"
                >
                  Facility
                </label>
                <Select
                  id="inv-facility"
                  value={facilityFilter}
                  onChange={(e) => {
                    setFacilityFilter(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="ALL">All Facilities ({facilities.length})</option>
                  {facilities.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.shortName}
                    </option>
                  ))}
                </Select>
              </div>

              <div>
                <label
                  htmlFor="inv-stock-status"
                  className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400"
                >
                  Stock Status
                </label>
                <Select
                  id="inv-stock-status"
                  value={stockFilter}
                  onChange={(e) => {
                    setStockFilter(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="ALL">All Stock Statuses</option>
                  <option value="Critical">Critical</option>
                  <option value="Low Stock">Low Stock</option>
                  <option value="Healthy">Healthy</option>
                  <option value="Surplus">Surplus</option>
                </Select>
              </div>

              <div>
                <label
                  htmlFor="inv-expiry-status"
                  className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400"
                >
                  Expiry Status
                </label>
                <Select
                  id="inv-expiry-status"
                  value={expiryFilter}
                  onChange={(e) => {
                    setExpiryFilter(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="ALL">All Expiry Windows</option>
                  <option value="Expired">Expired</option>
                  <option value="Expiring Soon">Expiring Soon</option>
                  <option value="Watch">Watch (31–60d)</option>
                  <option value="Normal">Normal (&gt;60d)</option>
                </Select>
              </div>
            </div>

            <Button
              onClick={() => {
                setEditingBatch(null);
                setModalOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Add Demo Entry
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Data Table */}
      <Card>
        <CardContent className="p-0">
          {pagedRows.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No inventory batches match your filters"
                description="Try clearing your search or status filters, or add a new synthetic demo batch entry."
                actionLabel="Reset Filters"
                onAction={() => {
                  setSearchQuery("");
                  setFacilityFilter("ALL");
                  setStockFilter("ALL");
                  setExpiryFilter("ALL");
                }}
              />
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50/70 text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-300">
                    <tr>
                      <th className="px-4 py-3 font-medium">
                        <button
                          type="button"
                          onClick={() => toggleSort("medicineName")}
                          className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                        >
                          Medicine Name <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-4 py-3 font-medium">
                        <button
                          type="button"
                          onClick={() => toggleSort("medicineId")}
                          className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                        >
                          Medicine ID <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-4 py-3 font-medium">
                        <button
                          type="button"
                          onClick={() => toggleSort("facility")}
                          className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                        >
                          Facility <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-4 py-3 font-medium">Batch Number</th>
                      <th className="px-4 py-3 text-right font-medium">
                        <button
                          type="button"
                          onClick={() => toggleSort("quantity")}
                          className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                        >
                          Available Qty <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-4 py-3 text-right font-medium">
                        <button
                          type="button"
                          onClick={() => toggleSort("daily")}
                          className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                        >
                          Avg Daily <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-4 py-3 text-right font-medium">
                        <button
                          type="button"
                          onClick={() => toggleSort("daysOfStock")}
                          className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                        >
                          Days of Stock <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-4 py-3 font-medium">
                        <button
                          type="button"
                          onClick={() => toggleSort("expiryDate")}
                          className="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white"
                        >
                          Expiry Date <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                    {pagedRows.map((row) => (
                      <tr
                        key={row.batch.id}
                        className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                      >
                        <td
                          className={`px-4 ${settings.compactTables ? "py-2" : "py-3"} font-medium text-slate-900 dark:text-slate-100`}
                        >
                          {row.medicineName}
                        </td>
                        <td className="px-4 py-2 font-mono text-slate-600 dark:text-slate-300">
                          {row.batch.medicineId}
                        </td>
                        <td className="px-4 py-2 text-slate-700 dark:text-slate-300">
                          {row.facilityName}
                        </td>
                        <td className="px-4 py-2 font-mono text-slate-600 dark:text-slate-300">
                          {row.batch.batchNumber}
                        </td>
                        <td className="px-4 py-2 text-right font-mono font-semibold">
                          {row.batch.quantity} {row.unit}
                        </td>
                        <td className="px-4 py-2 text-right font-mono text-slate-600 dark:text-slate-300">
                          {row.batch.averageDailyConsumption}/d
                        </td>
                        <td className="px-4 py-2 text-right font-mono font-semibold">
                          {row.daysOfStock}d
                        </td>
                        <td className="px-4 py-2 font-mono text-slate-600 dark:text-slate-300">
                          {formatDateShort(row.batch.expiryDate)}
                        </td>
                        <td className="px-4 py-2">
                          <div className="flex flex-col gap-0.5">
                            <StatusIndicator status={row.stockStatus} />
                            {row.expiryStatus !== "Normal" && (
                              <StatusIndicator status={row.expiryStatus} />
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-2 text-right">
                          <div className="inline-flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => setDrawerBatchId(row.batch.id)}
                              aria-label={`View details for ${row.batch.batchNumber}`}
                              title="Inspect batch details"
                              className="rounded p-1.5 text-slate-600 hover:bg-slate-100 hover:text-[#0B1F3A] dark:text-slate-300 dark:hover:bg-slate-800"
                            >
                              <Eye className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setEditingBatch(row.batch);
                                setModalOpen(true);
                              }}
                              aria-label={`Edit batch ${row.batch.batchNumber}`}
                              title="Edit batch"
                              className="rounded p-1.5 text-slate-600 hover:bg-slate-100 hover:text-teal-700 dark:text-slate-300 dark:hover:bg-slate-800"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => deleteBatch(row.batch.id)}
                              aria-label={`Delete batch ${row.batch.batchNumber}`}
                              title="Delete batch"
                              className="rounded p-1.5 text-slate-600 hover:bg-red-50 hover:text-red-700 dark:text-slate-300 dark:hover:bg-red-950/40 dark:hover:text-red-400"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-4 py-3 text-xs text-slate-600 dark:border-slate-800 dark:text-slate-400">
                <span className="tabular-nums">
                  Showing {(safePage - 1) * pageSize + 1}–
                  {Math.min(safePage * pageSize, filtered.length)} of{" "}
                  {filtered.length} batch records
                </span>
                <div className="flex items-center gap-1.5">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Previous
                  </Button>
                  <span className="px-2 font-mono tabular-nums">
                    Page {safePage} / {totalPages}
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <InventoryDrawer
        batch={drawerBatch}
        onClose={() => setDrawerBatchId(null)}
        onEdit={(b) => {
          setEditingBatch(b);
          setModalOpen(true);
        }}
      />

      <AddEditBatchModal
        open={modalOpen}
        editingBatch={editingBatch}
        onClose={() => {
          setModalOpen(false);
          setEditingBatch(null);
        }}
      />
    </div>
  );
}
