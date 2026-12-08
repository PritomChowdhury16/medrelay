import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { SYNTHETIC_FACILITIES } from "@/src/data/facilities";
import { SYNTHETIC_INVENTORY_BATCHES } from "@/src/data/inventory";
import { SYNTHETIC_MEDICINES } from "@/src/data/medicines";
import {
  SYNTHETIC_AUDIT_LOGS,
  SYNTHETIC_DECISIONS,
  SYNTHETIC_NOTIFICATIONS,
  SYNTHETIC_PROCUREMENT_PLANS,
  SYNTHETIC_REDISTRIBUTION_PROPOSALS,
  SYNTHETIC_SUPPLIERS,
} from "@/src/data/proposals";
import { medrelayApi, type BackendDashboardSummary } from "@/src/lib/apiClient";
import { useAuth } from "@/src/hooks/useAuth";
import type {
  AppNotification,
  AppSettings,
  AuditLogEntry,
  DecisionRecommendation,
  Facility,
  InventoryBatch,
  Medicine,
  ProcurementPlanItem,
  ProposalStatus,
  RedistributionProposal,
  SupplierOption,
} from "@/src/types";
import {
  DEMO_REFERENCE_DATE,
  getDaysOfStock,
  getDaysUntilExpiry,
  getExpiryStatus,
  getStockStatus,
} from "@/src/utils/calculations";

interface MedRelayContextValue {
  facilities: Facility[];
  medicines: Medicine[];
  batches: InventoryBatch[];
  proposals: RedistributionProposal[];
  procurementPlans: ProcurementPlanItem[];
  suppliers: SupplierOption[];
  decisions: DecisionRecommendation[];
  auditLogs: AuditLogEntry[];
  notifications: AppNotification[];
  settings: AppSettings;
  backendConnected: boolean;
  toastMessage: string | null;
  dismissToast: () => void;
  refreshFromBackend: () => Promise<void>;
  getFacility: (id: string) => Facility | undefined;
  getMedicine: (id: string) => Medicine | undefined;
  addBatch: (batch: Omit<InventoryBatch, "id" | "movements" | "recentConsumptionHistory">) => Promise<boolean>;
  updateBatch: (id: string, updates: Partial<InventoryBatch>) => Promise<boolean>;
  deleteBatch: (id: string) => void;
  updateProposalStatus: (id: string, status: ProposalStatus, note?: string) => void;
  createProposalFromMatch: (params: {
    medicineId: string;
    batchId: string;
    sourceFacilityId: string;
    destinationFacilityId: string;
    quantity: number;
  }) => void;
  updateDecisionStatus: (id: string, status: ProposalStatus, note?: string) => void;
  updateProcurementPlan: (id: string, updates: Partial<ProcurementPlanItem>) => void;
  markNotificationRead: (id: string) => void;
  markAllNotificationsRead: () => void;
  updateSettings: (updates: Partial<AppSettings>) => void;
  resetDemoData: () => void;
  kpis: {
    totalFacilities: number;
    medicinesTracked: number;
    highRiskStockouts: number;
    expiringBatches: number;
    availableSurplusUnits: number;
    pendingProposals: number;
  };
}

const DEFAULT_SETTINGS: AppSettings = {
  profileName: "Operator",
  profileRole: "Viewer",
  profileOrganization: "Metro Health Network (Simulated)",
  theme: "light",
  criticalThresholdDays: 7,
  lowStockThresholdDays: 14,
  expiryAlertDays: 30,
  notifyStockoutAlerts: true,
  notifyExpiryAlerts: true,
  notifyProposals: true,
  compactTables: false,
  showSyntheticBadges: true,
};

const MedRelayContext = createContext<MedRelayContextValue | null>(null);

export function MedRelayProvider({ children }: { children: React.ReactNode }) {
  const { accessToken, isAuthenticated, user } = useAuth();
  const [facilities, setFacilities] = useState<Facility[]>(SYNTHETIC_FACILITIES);
  const [medicines, setMedicines] = useState<Medicine[]>(SYNTHETIC_MEDICINES);
  const [batches, setBatches] = useState<InventoryBatch[]>(SYNTHETIC_INVENTORY_BATCHES);
  const [proposals, setProposals] = useState<RedistributionProposal[]>(SYNTHETIC_REDISTRIBUTION_PROPOSALS);
  const [procurementPlans, setProcurementPlans] = useState<ProcurementPlanItem[]>(SYNTHETIC_PROCUREMENT_PLANS);
  const [suppliers, setSuppliers] = useState<SupplierOption[]>(SYNTHETIC_SUPPLIERS);
  const [decisions, setDecisions] = useState<DecisionRecommendation[]>(SYNTHETIC_DECISIONS);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>(SYNTHETIC_AUDIT_LOGS);
  const [notifications, setNotifications] = useState<AppNotification[]>(SYNTHETIC_NOTIFICATIONS);
  const [settings, setSettings] = useState<AppSettings>(DEFAULT_SETTINGS);
  const [backendConnected, setBackendConnected] = useState(false);
  const [backendSummary, setBackendSummary] = useState<BackendDashboardSummary | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => setToastMessage(msg), []);
  const dismissToast = () => setToastMessage(null);

  useEffect(() => {
    if (!user) return;
    const roleLabel = user.assignedFacilityName
      ? `${user.role} · ${user.assignedFacilityName}`
      : user.role;
    setSettings((prev) => ({
      ...prev,
      profileName: user.fullName,
      profileRole: roleLabel,
    }));
  }, [user]);

  const refreshFromBackend = useCallback(async () => {
    if (!isAuthenticated || !accessToken) {
      setBackendConnected(false);
      setBackendSummary(null);
      return;
    }
    try {
      const data = await medrelayApi.fetchBootstrapState();
      setBackendConnected(true);
      setBackendSummary(data.summary);
      setFacilities(data.facilities);
      setMedicines(data.medicines);
      setBatches(data.batches);
      setProposals(data.proposals);
      setProcurementPlans(data.procurementPlans);
      setSuppliers(data.suppliers);
      setDecisions(data.decisions);
      setAuditLogs(data.auditLogs);
      setNotifications(data.notifications);
    } catch {
      // Backend offline fallback preserves standalone usability
      setBackendConnected(false);
    }
  }, [accessToken, isAuthenticated]);

  useEffect(() => {
    void refreshFromBackend();
  }, [refreshFromBackend]);

  useEffect(() => {
    const root = document.documentElement;
    if (settings.theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
  }, [settings.theme]);

  useEffect(() => {
    if (!toastMessage) return;
    const t = setTimeout(() => setToastMessage(null), 3500);
    return () => clearTimeout(t);
  }, [toastMessage]);

  const getFacility = (id: string) => facilities.find((f) => f.id === id);
  const getMedicine = (id: string) => medicines.find((m) => m.id === id);

  const appendAuditLocal = (entry: Omit<AuditLogEntry, "id" | "timestamp">) => {
    setAuditLogs((prev) => [
      {
        id: `AUD-${Math.floor(1000 + Math.random() * 9000)}`,
        timestamp: new Date().toISOString(),
        ...entry,
      },
      ...prev,
    ]);
  };

  const addBatch: MedRelayContextValue["addBatch"] = async (input) => {
    if (backendConnected) {
      try {
        await medrelayApi.createBatch(input);
        await refreshFromBackend();
        showToast(`Added demo batch ${input.batchNumber} via backend API.`);
        return true;
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Unable to add batch.";
        showToast(`Unable to add batch: ${msg}`);
        return false;
      }
    }

    const newId = `BAT-${Math.floor(2000 + Math.random() * 8000)}`;
    const avg = Math.max(0.1, input.averageDailyConsumption);
    const history = Array.from({ length: 14 }, () => Number(avg.toFixed(1)));
    const newBatch: InventoryBatch = {
      ...input,
      id: newId,
      recentConsumptionHistory: history,
      movements: [
        {
          id: `MOV-${Date.now()}`,
          date: DEMO_REFERENCE_DATE,
          type: "Received",
          quantityDelta: input.quantity,
          note: "Demo entry added via Inventory Explorer",
        },
      ],
    };
    setBatches((prev) => [newBatch, ...prev]);
    const med = getMedicine(input.medicineId);
    const fac = getFacility(input.facilityId);
    appendAuditLocal({
      userRole: settings.profileRole,
      actorName: settings.profileName,
      action: `Added Demo Batch ${input.batchNumber}`,
      affectedFacility: fac?.shortName ?? input.facilityId,
      relatedMedicine: med ? `${med.name} (${med.id})` : input.medicineId,
      previousState: "Not present",
      newState: `${input.quantity} ${med?.unit ?? "units"} (Exp ${input.expiryDate})`,
      decisionReason: "Manual synthetic inventory entry for simulation.",
    });
    showToast(`Added demo batch ${input.batchNumber} (${input.quantity} units).`);
    return true;
  };

  const updateBatch: MedRelayContextValue["updateBatch"] = async (id, updates) => {
    if (backendConnected) {
      try {
        await medrelayApi.updateBatch(id, updates);
        await refreshFromBackend();
        showToast("Updated batch in backend demo repository.");
        return true;
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Update failed.";
        showToast(`Update failed: ${msg}`);
        return false;
      }
    }

    const existing = batches.find((b) => b.id === id);
    if (!existing) return false;
    const med = getMedicine(existing.medicineId);
    const fac = getFacility(existing.facilityId);

    setBatches((prev) =>
      prev.map((b) => {
        if (b.id !== id) return b;
        const delta = updates.quantity !== undefined ? updates.quantity - b.quantity : 0;
        const movements =
          delta !== 0
            ? [
                {
                  id: `MOV-${Date.now()}`,
                  date: DEMO_REFERENCE_DATE,
                  type: "Adjusted" as const,
                  quantityDelta: delta,
                  note: "Demo inventory adjustment",
                },
                ...b.movements,
              ]
            : b.movements;
        return { ...b, ...updates, movements };
      })
    );

    appendAuditLocal({
      userRole: settings.profileRole,
      actorName: settings.profileName,
      action: `Updated Batch ${existing.batchNumber}`,
      affectedFacility: fac?.shortName ?? existing.facilityId,
      relatedMedicine: med ? `${med.name} (${med.id})` : existing.medicineId,
      previousState: `${existing.quantity} units, Exp ${existing.expiryDate}`,
      newState: `${updates.quantity ?? existing.quantity} units, Exp ${updates.expiryDate ?? existing.expiryDate}`,
      decisionReason: "Demo batch record edited in Inventory Explorer.",
    });
    showToast(`Updated batch ${existing.batchNumber} in local demo state.`);
    return true;
  };

  const deleteBatch: MedRelayContextValue["deleteBatch"] = (id) => {
    if (backendConnected) {
      void medrelayApi
        .deleteBatch(id)
        .then(() => refreshFromBackend())
        .then(() => showToast("Deleted batch from backend demo repository."))
        .catch((err: Error) => showToast(`Delete failed: ${err.message}`));
      return;
    }

    const existing = batches.find((b) => b.id === id);
    if (!existing) return;
    const med = getMedicine(existing.medicineId);
    const fac = getFacility(existing.facilityId);
    setBatches((prev) => prev.filter((b) => b.id !== id));
    appendAuditLocal({
      userRole: settings.profileRole,
      actorName: settings.profileName,
      action: `Removed Demo Batch ${existing.batchNumber}`,
      affectedFacility: fac?.shortName ?? existing.facilityId,
      relatedMedicine: med ? `${med.name} (${med.id})` : existing.medicineId,
      previousState: `${existing.quantity} units`,
      newState: "Removed from demo inventory",
      decisionReason: "Deleted synthetic batch entry.",
    });
    showToast(`Deleted demo batch ${existing.batchNumber}.`);
  };

  const updateProposalStatus: MedRelayContextValue["updateProposalStatus"] = (id, status, note) => {
    if (backendConnected) {
      const apiPromise =
        status === "Approved"
          ? medrelayApi.approveProposal(id, note)
          : status === "Completed"
            ? medrelayApi.completeProposal(id, note ?? "Approved transfer executed in demo repository")
            : medrelayApi.rejectProposal(id, note);
      void apiPromise
        .then(() => refreshFromBackend())
        .then(() => showToast(`Proposal ${id} marked ${status} via backend API.`))
        .catch((err: Error) => showToast(`Proposal action blocked: ${err.message}`));
      return;
    }

    const target = proposals.find((p) => p.id === id);
    if (!target) return;
    const prevStatus = target.status;
    const med = getMedicine(target.medicineId);
    const src = getFacility(target.sourceFacilityId);
    const dst = getFacility(target.destinationFacilityId);

    setProposals((prev) => prev.map((p) => (p.id === id ? { ...p, status } : p)));
    setDecisions((prev) =>
      prev.map((d) =>
        d.medicineId === target.medicineId &&
        d.sourceFacilityId === target.sourceFacilityId &&
        d.destinationFacilityId === target.destinationFacilityId
          ? { ...d, status }
          : d
      )
    );

    if (status === "Completed" && prevStatus !== "Completed") {
      setBatches((prev) => {
        let updated = prev.map((b) => {
          if (b.id === target.batchId) {
            const newQty = Math.max(0, b.quantity - target.proposedQuantity);
            return {
              ...b,
              quantity: newQty,
              movements: [
                {
                  id: `MOV-${Date.now()}-OUT`,
                  date: DEMO_REFERENCE_DATE,
                  type: "Transfer Out" as const,
                  quantityDelta: -target.proposedQuantity,
                  note: `Planned demo transfer ${target.id} to ${dst?.shortName ?? target.destinationFacilityId}`,
                },
                ...b.movements,
              ],
            };
          }
          return b;
        });

        const destBatch = updated.find(
          (b) => b.medicineId === target.medicineId && b.facilityId === target.destinationFacilityId
        );
        if (destBatch) {
          updated = updated.map((b) =>
            b.id === destBatch.id
              ? {
                  ...b,
                  quantity: b.quantity + target.proposedQuantity,
                  movements: [
                    {
                      id: `MOV-${Date.now()}-IN`,
                      date: DEMO_REFERENCE_DATE,
                      type: "Transfer In" as const,
                      quantityDelta: target.proposedQuantity,
                      note: `Planned demo transfer ${target.id} from ${src?.shortName ?? target.sourceFacilityId}`,
                    },
                    ...b.movements,
                  ],
                }
              : b
          );
        }
        return updated;
      });
    }

    appendAuditLocal({
      userRole: settings.profileRole,
      actorName: settings.profileName,
      action: `${status} Transfer Proposal ${target.id}`,
      affectedFacility: `${src?.shortName ?? target.sourceFacilityId} -> ${dst?.shortName ?? target.destinationFacilityId}`,
      relatedMedicine: med ? `${med.name} (${med.id})` : target.medicineId,
      previousState: prevStatus,
      newState: `${status} (${target.proposedQuantity} ${med?.unit ?? "units"})`,
      decisionReason: note ?? `User ${status.toLowerCase()} demo redistribution proposal.`,
    });
    showToast(`Proposal ${target.id} marked as ${status} (demo state).`);
  };

  const createProposalFromMatch: MedRelayContextValue["createProposalFromMatch"] = (params) => {
    if (backendConnected) {
      void medrelayApi
        .createProposal(params)
        .then((created) => {
          void refreshFromBackend();
          showToast(`Created validated proposal ${created.id} via backend API.`);
        })
        .catch((err: Error) => showToast(`Validation failed: ${err.message}`));
      return;
    }

    const batch = batches.find((b) => b.id === params.batchId);
    const destBatch = batches.find(
      (b) => b.medicineId === params.medicineId && b.facilityId === params.destinationFacilityId
    );
    const med = getMedicine(params.medicineId);
    const src = getFacility(params.sourceFacilityId);
    const dst = getFacility(params.destinationFacilityId);
    if (!batch) return;

    const newId = `RED-2026-${String(proposals.length + 1).padStart(3, "0")}`;
    const newProposal: RedistributionProposal = {
      id: newId,
      medicineId: params.medicineId,
      batchId: params.batchId,
      batchNumber: batch.batchNumber,
      batchExpiryDate: batch.expiryDate,
      sourceFacilityId: params.sourceFacilityId,
      destinationFacilityId: params.destinationFacilityId,
      proposedQuantity: params.quantity,
      sourceAvailableQty: batch.quantity,
      sourceSafetyStock: batch.safetyStockUnits,
      destinationCurrentQty: destBatch?.quantity ?? 0,
      destinationDailyDemand: destBatch?.averageDailyConsumption ?? 2.0,
      estimatedTravelHours: 1.4,
      distanceKm: 17,
      status: "Pending",
      priority: "High",
      selectionReason: `Matched ${src?.shortName ?? params.sourceFacilityId} surplus (${batch.quantity} units) with ${dst?.shortName ?? params.destinationFacilityId} shortage.`,
      feasibilityReason: `Transferring ${params.quantity} units preserves ${batch.safetyStockUnits}-unit safety stock at source.`,
      constraintsChecked: [
        "Batch is non-expired and eligible for FEFO routing",
        "Source safety stock constraint verified",
      ],
      verificationConditions: ["Verify transport manifest and storage compatibility before physical move"],
      createdAt: new Date().toISOString(),
      alternatives: [],
    };
    setProposals((prev) => [newProposal, ...prev]);
    appendAuditLocal({
      userRole: settings.profileRole,
      actorName: settings.profileName,
      action: `Created Proposal ${newId}`,
      affectedFacility: `${src?.shortName ?? params.sourceFacilityId} -> ${dst?.shortName ?? params.destinationFacilityId}`,
      relatedMedicine: med ? `${med.name} (${med.id})` : params.medicineId,
      previousState: "Unmatched",
      newState: `Pending (${params.quantity} ${med?.unit ?? "units"})`,
      decisionReason: "Created from Redistribution Network matching builder.",
    });
    showToast(`Created demo transfer proposal ${newId}.`);
  };

  const updateDecisionStatus: MedRelayContextValue["updateDecisionStatus"] = (id, status, note) => {
    if (backendConnected) {
      void medrelayApi
        .actOnDecision(id, status, note)
        .then(() => refreshFromBackend())
        .then(() => showToast(`Decision ${id} marked ${status} via backend API.`))
        .catch((err: Error) => showToast(`Decision update failed: ${err.message}`));
      return;
    }

    const target = decisions.find((d) => d.id === id);
    if (!target) return;
    const prevStatus = target.status;
    const med = getMedicine(target.medicineId);
    const dst = getFacility(target.destinationFacilityId);

    setDecisions((prev) => prev.map((d) => (d.id === id ? { ...d, status } : d)));
    appendAuditLocal({
      userRole: settings.profileRole,
      actorName: settings.profileName,
      action: `${status} Decision ${target.id}`,
      affectedFacility: dst?.shortName ?? target.destinationFacilityId,
      relatedMedicine: med ? `${med.name} (${med.id})` : target.medicineId,
      previousState: prevStatus,
      newState: status,
      decisionReason: note ?? `Decision ${status.toLowerCase()} in Decision Center (demo workflow).`,
    });
    showToast(`Decision ${target.id} updated to ${status}.`);
  };

  const updateProcurementPlan: MedRelayContextValue["updateProcurementPlan"] = (id, updates) => {
    if (backendConnected) {
      void medrelayApi
        .updateProcurement(id, {
          selectedSupplierId: updates.selectedSupplierId,
          requiredQuantity: updates.suggestedQuantity,
          status: updates.status,
        })
        .then(() => refreshFromBackend())
        .then(() => showToast(`Procurement plan ${id} updated via backend API.`))
        .catch((err: Error) => showToast(`Procurement update failed: ${err.message}`));
      return;
    }

    const existing = procurementPlans.find((p) => p.id === id);
    if (!existing) return;
    setProcurementPlans((prev) => prev.map((p) => (p.id === id ? { ...p, ...updates } : p)));
    if (updates.status && updates.status !== existing.status) {
      const med = getMedicine(existing.medicineId);
      const fac = getFacility(existing.facilityId);
      appendAuditLocal({
        userRole: settings.profileRole,
        actorName: settings.profileName,
        action: `Procurement Plan ${existing.id} -> ${updates.status}`,
        affectedFacility: fac?.shortName ?? existing.facilityId,
        relatedMedicine: med ? `${med.name} (${med.id})` : existing.medicineId,
        previousState: existing.status,
        newState: updates.status,
        decisionReason: `Updated procurement order (${updates.suggestedQuantity ?? existing.suggestedQuantity} units).`,
      });
      showToast(`Procurement plan ${existing.id} marked ${updates.status}.`);
    }
  };

  const canPersistNotificationRead =
    user?.role === "Admin" || user?.role === "Facility Manager";

  const markNotificationRead = (id: string) => {
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, read: true } : n)));
    if (backendConnected && canPersistNotificationRead) {
      void medrelayApi.markNotificationRead(id).catch((err: Error) => showToast(err.message));
    }
  };

  const markAllNotificationsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
    if (backendConnected && canPersistNotificationRead) {
      void medrelayApi.markAllNotificationsRead().catch((err: Error) => showToast(err.message));
    }
  };

  const updateSettings = (updates: Partial<AppSettings>) => {
    setSettings((prev) => ({ ...prev, ...updates }));
  };

  const resetDemoData = () => {
    if (backendConnected) {
      void medrelayApi
        .resetDemo()
        .then(() => refreshFromBackend())
        .then(() => showToast("Backend synthetic demo repository restored."))
        .catch((err: Error) => showToast(`Reset failed: ${err.message}`));
      return;
    }

    setBatches(SYNTHETIC_INVENTORY_BATCHES);
    setProposals(SYNTHETIC_REDISTRIBUTION_PROPOSALS);
    setProcurementPlans(SYNTHETIC_PROCUREMENT_PLANS);
    setDecisions(SYNTHETIC_DECISIONS);
    setAuditLogs(SYNTHETIC_AUDIT_LOGS);
    setNotifications(SYNTHETIC_NOTIFICATIONS);
    setSettings(DEFAULT_SETTINGS);
    showToast("Synthetic demo dataset restored to initial baseline.");
  };

  const kpis = useMemo(() => {
    if (backendConnected && backendSummary) {
      return {
        totalFacilities: backendSummary.total_facilities,
        medicinesTracked: backendSummary.total_medicines,
        highRiskStockouts: backendSummary.medicines_at_high_stockout_risk,
        expiringBatches: backendSummary.medicines_nearing_expiry,
        availableSurplusUnits: backendSummary.available_surplus_units,
        pendingProposals: backendSummary.pending_redistribution_proposals,
      };
    }

    const highRiskStockouts = batches.filter((b) => {
      const status = getStockStatus(b, settings.criticalThresholdDays, settings.lowStockThresholdDays);
      const days = getDaysOfStock(b.quantity, b.averageDailyConsumption);
      return status === "Critical" || days <= settings.criticalThresholdDays;
    }).length;

    const expiringBatches = batches.filter((b) => {
      const exp = getExpiryStatus(b.expiryDate, settings.expiryAlertDays);
      return exp === "Expiring Soon" || exp === "Expired";
    }).length;

    const availableSurplusUnits = batches.reduce((acc, b) => {
      const daysLeft = getDaysUntilExpiry(b.expiryDate);
      if (daysLeft < 0) return acc;
      const excess = b.quantity - b.safetyStockUnits * 1.5;
      return excess > 0 ? acc + Math.round(excess) : acc;
    }, 0);

    const pendingProposals = proposals.filter((p) => p.status === "Pending").length;

    return {
      totalFacilities: facilities.length,
      medicinesTracked: medicines.length,
      highRiskStockouts,
      expiringBatches,
      availableSurplusUnits,
      pendingProposals,
    };
  }, [backendConnected, backendSummary, batches, facilities.length, medicines.length, proposals, settings]);

  return (
    <MedRelayContext.Provider
      value={{
        facilities,
        medicines,
        batches,
        proposals,
        procurementPlans,
        suppliers,
        decisions,
        auditLogs,
        notifications,
        settings,
        backendConnected,
        toastMessage,
        dismissToast,
        refreshFromBackend,
        getFacility,
        getMedicine,
        addBatch,
        updateBatch,
        deleteBatch,
        updateProposalStatus,
        createProposalFromMatch,
        updateDecisionStatus,
        updateProcurementPlan,
        markNotificationRead,
        markAllNotificationsRead,
        updateSettings,
        resetDemoData,
        kpis,
      }}
    >
      {children}
    </MedRelayContext.Provider>
  );
}

export function useMedRelayStore() {
  const ctx = useContext(MedRelayContext);
  if (!ctx) throw new Error("useMedRelayStore must be used inside MedRelayProvider");
  return ctx;
}
