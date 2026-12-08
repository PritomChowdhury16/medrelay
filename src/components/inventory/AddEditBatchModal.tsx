import React, { useEffect, useState } from "react";
import { Button } from "@/src/components/ui/button";
import { Modal } from "@/src/components/ui/dialog";
import { Input, Select } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import type { InventoryBatch } from "@/src/types";

export function AddEditBatchModal({
  open,
  editingBatch,
  onClose,
}: {
  open: boolean;
  editingBatch: InventoryBatch | null;
  onClose: () => void;
}) {
  const { facilities, medicines, addBatch, updateBatch } = useMedRelayStore();

  const [medicineId, setMedicineId] = useState("MED-X01");
  const [facilityId, setFacilityId] = useState("FAC-A");
  const [batchNumber, setBatchNumber] = useState("");
  const [quantity, setQuantity] = useState("50");
  const [averageDailyConsumption, setAverageDailyConsumption] = useState("2.5");
  const [safetyStockUnits, setSafetyStockUnits] = useState("25");
  const [leadTimeDays, setLeadTimeDays] = useState("8");
  const [expiryDate, setExpiryDate] = useState("2027-06-15");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    setError("");
    setSubmitting(false);
    if (editingBatch) {
      setMedicineId(editingBatch.medicineId);
      setFacilityId(editingBatch.facilityId);
      setBatchNumber(editingBatch.batchNumber);
      setQuantity(String(editingBatch.quantity));
      setAverageDailyConsumption(String(editingBatch.averageDailyConsumption));
      setSafetyStockUnits(String(editingBatch.safetyStockUnits));
      setLeadTimeDays(String(editingBatch.leadTimeDays));
      setExpiryDate(editingBatch.expiryDate);
    } else {
      setMedicineId("MED-X01");
      setFacilityId("FAC-A");
      setBatchNumber(`DEMO-${Math.floor(100 + Math.random() * 899)}`);
      setQuantity("45");
      setAverageDailyConsumption("2.2");
      setSafetyStockUnits("20");
      setLeadTimeDays("8");
      setExpiryDate("2027-06-15");
    }
  }, [editingBatch, open]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    const trimmedBatch = batchNumber.trim();
    if (trimmedBatch.length < 2) {
      setError("Batch number must be at least 2 characters.");
      return;
    }
    const receivedDate = editingBatch?.receivedDate ?? "2026-12-06";
    if (!/^\d{4}-\d{2}-\d{2}$/.test(expiryDate)) {
      setError("Expiry date must use YYYY-MM-DD format.");
      return;
    }
    if (!editingBatch && expiryDate <= receivedDate) {
      setError("Expiry date must be after the manufacturing/received date.");
      return;
    }

    const parsedQty = Math.max(0, Number(quantity) || 0);
    const parsedDaily = Math.max(0.1, Number(averageDailyConsumption) || 1);
    const parsedSafety = Math.max(0, Number(safetyStockUnits) || 0);
    const parsedLead = Math.max(1, Number(leadTimeDays) || 7);

    setSubmitting(true);
    try {
      const ok = editingBatch
        ? await updateBatch(editingBatch.id, {
            medicineId,
            facilityId,
            batchNumber: trimmedBatch || editingBatch.batchNumber,
            quantity: parsedQty,
            averageDailyConsumption: parsedDaily,
            safetyStockUnits: parsedSafety,
            leadTimeDays: parsedLead,
            expiryDate,
          })
        : await addBatch({
            medicineId,
            facilityId,
            batchNumber: trimmedBatch || `DEMO-${Date.now().toString().slice(-4)}`,
            quantity: parsedQty,
            averageDailyConsumption: parsedDaily,
            safetyStockUnits: parsedSafety,
            leadTimeDays: parsedLead,
            expiryDate,
            receivedDate,
          });
      if (ok) {
        onClose();
      } else {
        setError("Could not save batch. Check permissions or input dates and try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={editingBatch ? "Edit Demo Inventory Batch" : "Add Demo Inventory Entry"}
      subtitle="Updates local synthetic state only (no database connection)"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label
              htmlFor="batch-medicine"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Medicine
            </label>
            <Select
              id="batch-medicine"
              value={medicineId}
              onChange={(e) => setMedicineId(e.target.value)}
            >
              {medicines.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} ({m.id})
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label
              htmlFor="batch-facility"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Facility
            </label>
            <Select
              id="batch-facility"
              value={facilityId}
              onChange={(e) => setFacilityId(e.target.value)}
            >
              {facilities.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label
              htmlFor="batch-number"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Batch Number
            </label>
            <Input
              id="batch-number"
              value={batchNumber}
              onChange={(e) => setBatchNumber(e.target.value)}
              required
            />
          </div>

          <div>
            <label
              htmlFor="batch-expiry"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Expiry Date
            </label>
            <Input
              id="batch-expiry"
              type="date"
              value={expiryDate}
              onChange={(e) => setExpiryDate(e.target.value)}
              required
            />
          </div>

          <div>
            <label
              htmlFor="batch-qty"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Available Quantity
            </label>
            <Input
              id="batch-qty"
              type="number"
              min="0"
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              required
            />
          </div>

          <div>
            <label
              htmlFor="batch-daily"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Avg. Daily Consumption
            </label>
            <Input
              id="batch-daily"
              type="number"
              min="0.1"
              step="0.1"
              value={averageDailyConsumption}
              onChange={(e) => setAverageDailyConsumption(e.target.value)}
              required
            />
          </div>

          <div>
            <label
              htmlFor="batch-safety"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Safety Stock Threshold (Units)
            </label>
            <Input
              id="batch-safety"
              type="number"
              min="0"
              value={safetyStockUnits}
              onChange={(e) => setSafetyStockUnits(e.target.value)}
              required
            />
          </div>

          <div>
            <label
              htmlFor="batch-lead"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Replenishment Lead Time (Days)
            </label>
            <Input
              id="batch-lead"
              type="number"
              min="1"
              value={leadTimeDays}
              onChange={(e) => setLeadTimeDays(e.target.value)}
              required
            />
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
          >
            {error}
          </div>
        )}

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4 dark:border-slate-800">
          <Button type="button" variant="outline" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" disabled={submitting}>
            {submitting ? "Saving..." : editingBatch ? "Save Changes" : "Add Demo Batch"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
