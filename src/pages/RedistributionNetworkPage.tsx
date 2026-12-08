import { useMemo, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  GitCompare,
  ShieldCheck,
  XCircle,
} from "lucide-react";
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
import { Input, Select } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import type { RedistributionProposal } from "@/src/types";
import { getDaysOfStock, getDaysUntilExpiry } from "@/src/utils/calculations";
import { cn } from "@/src/utils/cn";
import { formatDateShort } from "@/src/utils/formatters";

export function RedistributionNetworkPage() {
  const {
    batches,
    medicines,
    proposals,
    getFacility,
    getMedicine,
    updateProposalStatus,
    createProposalFromMatch,
  } = useMedRelayStore();

  const [statusFilter, setStatusFilter] = useState<
    "ALL" | "Pending" | "Approved" | "Completed" | "Rejected"
  >("ALL");
  const [inspectProposal, setInspectProposal] = useState<RedistributionProposal | null>(null);
  const [compareProposal, setCompareProposal] = useState<RedistributionProposal | null>(null);

  // Interactive Matching Builder state
  const [matchMedicineId, setMatchMedicineId] = useState<string>("MED-X01");
  const [matchDestFacilityId, setMatchDestFacilityId] = useState<string>("FAC-A");
  const [matchSourceBatchId, setMatchSourceBatchId] = useState<string>("BAT-1002");
  const [matchQty, setMatchQty] = useState<string>("35");

  const matchCandidates = useMemo(() => {
    const medBatches = batches.filter((b) => b.medicineId === matchMedicineId);
    // Eligible sources: non-expired and above safety stock
    const sources = medBatches.filter(
      (b) => getDaysUntilExpiry(b.expiryDate) >= 3 && b.quantity > b.safetyStockUnits + 5
    );
    const shortages = medBatches.filter(
      (b) => getDaysOfStock(b.quantity, b.averageDailyConsumption) < 20
    );
    const destFacilities = Array.from(
      medBatches
        .reduce((acc, b) => {
          const prev = acc.get(b.facilityId);
          if (!prev) {
            acc.set(b.facilityId, {
              facilityId: b.facilityId,
              quantity: b.quantity,
              averageDailyConsumption: b.averageDailyConsumption,
            });
          } else {
            prev.quantity += b.quantity;
            prev.averageDailyConsumption = Math.max(
              prev.averageDailyConsumption,
              b.averageDailyConsumption
            );
          }
          return acc;
        }, new Map<string, { facilityId: string; quantity: number; averageDailyConsumption: number }>())
        .values()
    );
    return { sources, shortages, destFacilities, all: medBatches };
  }, [batches, matchMedicineId]);

  const selectedSourceBatch = batches.find((b) => b.id === matchSourceBatchId) ?? matchCandidates.sources[0];

  const filteredProposals = useMemo(() => {
    if (statusFilter === "ALL") return proposals;
    return proposals.filter((p) => p.status === statusFilter);
  }, [proposals, statusFilter]);

  const handleCreateProposal = () => {
    if (!selectedSourceBatch) return;
    const maxSafe = Math.max(0, selectedSourceBatch.quantity - selectedSourceBatch.safetyStockUnits);
    const qty = Math.min(maxSafe, Math.max(1, Number(matchQty) || 10));
    if (qty <= 0 || selectedSourceBatch.facilityId === matchDestFacilityId) return;
    createProposalFromMatch({
      medicineId: matchMedicineId,
      batchId: selectedSourceBatch.id,
      sourceFacilityId: selectedSourceBatch.facilityId,
      destinationFacilityId: matchDestFacilityId,
      quantity: qty,
    });
  };

  return (
    <div className="space-y-6">
      <DemoNoticeBanner contextNote="Approving or rejecting proposals updates local synthetic state only. No physical logistics transfers are automatically executed." />

      {/* Interactive Network Matching Builder */}
      <Card>
        <CardHeader>
          <CardTitle>Network Surplus-to-Shortage Matcher</CardTitle>
          <CardDescription>
            Inspect live synthetic balances across facilities and build constraint-checked demo transfer proposals
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <div>
              <label htmlFor="match-med" className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Target Medicine
              </label>
              <Select
                id="match-med"
                value={matchMedicineId}
                onChange={(e) => {
                  const nextMed = e.target.value;
                  setMatchMedicineId(nextMed);
                  const medBatches = batches.filter((b) => b.medicineId === nextMed);
                  const src = medBatches.find(
                    (b) => getDaysUntilExpiry(b.expiryDate) >= 3 && b.quantity > b.safetyStockUnits + 5
                  );
                  const dst = medBatches.find((b) => b.id !== src?.id) ?? medBatches[0];
                  if (src) setMatchSourceBatchId(src.id);
                  if (dst) setMatchDestFacilityId(dst.facilityId);
                }}
              >
                {medicines.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label htmlFor="match-source" className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Source Surplus Batch (Non-Expired)
              </label>
              <Select
                id="match-source"
                value={selectedSourceBatch?.id ?? ""}
                onChange={(e) => setMatchSourceBatchId(e.target.value)}
              >
                {matchCandidates.sources.length === 0 ? (
                  <option value="">No eligible surplus batch</option>
                ) : (
                  matchCandidates.sources.map((b) => {
                    const fac = getFacility(b.facilityId);
                    const safeExcess = b.quantity - b.safetyStockUnits;
                    return (
                      <option key={b.id} value={b.id}>
                        {fac?.shortName} · {b.batchNumber} (+{safeExcess} avail, exp {b.expiryDate})
                      </option>
                    );
                  })
                )}
              </Select>
            </div>

            <div>
              <label htmlFor="match-dest" className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Destination Shortage Facility
              </label>
              <Select
                id="match-dest"
                value={matchDestFacilityId}
                onChange={(e) => setMatchDestFacilityId(e.target.value)}
              >
                {matchCandidates.destFacilities.map((entry) => {
                  const fac = getFacility(entry.facilityId);
                  const days = getDaysOfStock(entry.quantity, entry.averageDailyConsumption);
                  return (
                    <option key={entry.facilityId} value={entry.facilityId}>
                      {fac?.shortName ?? entry.facilityId} ({entry.quantity} units · {days}d cover)
                    </option>
                  );
                })}
              </Select>
            </div>

            <div className="flex items-end gap-2">
              <div className="flex-1">
                <label htmlFor="match-qty" className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                  Proposed Qty
                </label>
                <Input
                  id="match-qty"
                  type="number"
                  min="1"
                  max={
                    selectedSourceBatch
                      ? Math.max(1, selectedSourceBatch.quantity - selectedSourceBatch.safetyStockUnits)
                      : 100
                  }
                  value={matchQty}
                  onChange={(e) => setMatchQty(e.target.value)}
                />
              </div>
              <Button
                onClick={handleCreateProposal}
                disabled={
                  !selectedSourceBatch ||
                  selectedSourceBatch.facilityId === matchDestFacilityId ||
                  matchCandidates.sources.length === 0
                }
              >
                Propose Match
              </Button>
            </div>
          </div>

          {/* Live balance strip for selected medicine */}
          <div className="grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2 lg:grid-cols-4 dark:border-slate-800">
            {matchCandidates.all.map((b) => {
              const fac = getFacility(b.facilityId);
              const med = getMedicine(b.medicineId);
              const days = getDaysOfStock(b.quantity, b.averageDailyConsumption);
              const expDays = getDaysUntilExpiry(b.expiryDate);
              return (
                <div
                  key={b.id}
                  className="rounded-md border border-slate-200 bg-slate-50/70 p-3 text-xs dark:border-slate-800 dark:bg-slate-900/50"
                >
                  <div className="flex items-center justify-between font-semibold text-slate-900 dark:text-slate-100">
                    <span>{fac?.shortName}</span>
                    <span className="font-mono">{b.quantity} {med?.unit}</span>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500 tabular-nums">
                    <span>Cover: {days}d · Safety: {b.safetyStockUnits}</span>
                    <span>Exp: {expDays}d</span>
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Filter bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-base font-semibold text-[#0B1F3A] dark:text-slate-100">
          Redistribution Proposals ({filteredProposals.length})
        </h2>
        <div
          role="group"
          aria-label="Filter proposals by status"
          className="inline-flex rounded-md border border-slate-200 bg-slate-100 p-0.5 dark:border-slate-700 dark:bg-slate-800"
        >
          {(["ALL", "Pending", "Approved", "Completed", "Rejected"] as const).map((status) => (
            <button
              key={status}
              type="button"
              onClick={() => setStatusFilter(status)}
              className={cn(
                "rounded px-3 py-1 text-xs font-medium whitespace-nowrap transition-colors",
                statusFilter === status
                  ? "bg-white text-[#0B1F3A] shadow-xs dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
              )}
            >
              {status === "ALL" ? "All Proposals" : status}
            </button>
          ))}
        </div>
      </div>

      {/* Proposal Cards */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {filteredProposals.map((proposal) => {
          const med = getMedicine(proposal.medicineId);
          const src = getFacility(proposal.sourceFacilityId);
          const dst = getFacility(proposal.destinationFacilityId);

          return (
            <Card key={proposal.id} className="flex flex-col justify-between">
              <CardHeader className="flex flex-row items-start justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                    <span className="font-mono font-medium">{proposal.id}</span>
                    <span aria-hidden="true">·</span>
                    <StatusIndicator status={proposal.priority} />
                    <span aria-hidden="true">·</span>
                    <StatusIndicator status={proposal.status} />
                  </div>
                  <CardTitle className="mt-1">
                    {med?.name ?? proposal.medicineId}
                  </CardTitle>
                </div>
                <div className="text-right font-mono tabular-nums">
                  <div className="text-base font-bold text-teal-700 dark:text-teal-400">
                    {proposal.proposedQuantity} {med?.unit}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Batch {proposal.batchNumber}
                  </div>
                </div>
              </CardHeader>

              <CardContent className="flex-1 space-y-4 text-xs">
                {/* Route summary */}
                <div className="grid grid-cols-1 gap-2 rounded-md border border-slate-200 bg-slate-50 p-3 sm:grid-cols-3 dark:border-slate-800 dark:bg-slate-900/60">
                  <div>
                    <div className="text-[11px] text-slate-500">Source (Surplus)</div>
                    <div className="font-semibold text-slate-900 dark:text-slate-100">
                      {src?.shortName}
                    </div>
                    <div className="font-mono text-[11px] text-slate-500">
                      {proposal.sourceAvailableQty} on hand (min {proposal.sourceSafetyStock})
                    </div>
                  </div>
                  <div className="flex flex-col justify-center sm:items-center">
                    <div className="inline-flex items-center gap-1 font-mono text-teal-700 dark:text-teal-400">
                      <ArrowRight className="h-3.5 w-3.5" />
                      {proposal.estimatedTravelHours}h ({proposal.distanceKm} km)
                    </div>
                    <div className="font-mono text-[11px] text-slate-500">
                      Exp {formatDateShort(proposal.batchExpiryDate)}
                    </div>
                  </div>
                  <div className="sm:text-right">
                    <div className="text-[11px] text-slate-500">Destination (Shortage)</div>
                    <div className="font-semibold text-slate-900 dark:text-slate-100">
                      {dst?.shortName}
                    </div>
                    <div className="font-mono text-[11px] text-slate-500">
                      {proposal.destinationCurrentQty} on hand ({proposal.destinationDailyDemand}/d)
                    </div>
                  </div>
                </div>

                {/* Explanations */}
                <div className="space-y-2 text-slate-600 dark:text-slate-300">
                  <div>
                    <span className="font-semibold text-slate-900 dark:text-slate-100">
                      Why selected:
                    </span>{" "}
                    {proposal.selectionReason}
                  </div>
                  <div>
                    <span className="font-semibold text-slate-900 dark:text-slate-100">
                      Feasibility:
                    </span>{" "}
                    {proposal.feasibilityReason}
                  </div>
                </div>

                {/* Constraints checked */}
                <div className="space-y-1">
                  <div className="font-semibold text-slate-900 dark:text-slate-100">
                    Constraints Checked
                  </div>
                  <ul className="space-y-1 text-slate-600 dark:text-slate-300">
                    {proposal.constraintsChecked.slice(0, 3).map((c) => (
                      <li key={c} className="flex items-start gap-1.5">
                        <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                        <span>{c}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Verification conditions */}
                <div className="space-y-1">
                  <div className="font-semibold text-slate-900 dark:text-slate-100">
                    Conditions Requiring Human Verification
                  </div>
                  <ul className="space-y-1 text-slate-600 dark:text-slate-300">
                    {proposal.verificationConditions.map((v) => (
                      <li key={v} className="flex items-start gap-1.5">
                        <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                        <span>{v}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Actions */}
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setInspectProposal(proposal)}
                    >
                      View Proposal
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => setCompareProposal(proposal)}
                    >
                      <GitCompare className="h-3.5 w-3.5" />
                      Compare Alternatives
                    </Button>
                  </div>

                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={proposal.status === "Rejected" || proposal.status === "Completed"}
                      onClick={() => updateProposalStatus(proposal.id, "Rejected")}
                    >
                      <XCircle className="h-3.5 w-3.5 text-red-600" />
                      Reject
                    </Button>
                    {proposal.status === "Approved" ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => updateProposalStatus(proposal.id, "Completed")}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Complete Transfer
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={proposal.status === "Completed"}
                        onClick={() => updateProposalStatus(proposal.id, "Approved")}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {proposal.status === "Completed" ? "Completed" : "Approve Demo"}
                      </Button>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Proposal Full Detail Modal */}
      <Modal
        open={Boolean(inspectProposal)}
        onClose={() => setInspectProposal(null)}
        title={`Redistribution Proposal ${inspectProposal?.id ?? ""}`}
        subtitle="Constraint verification & logistics manifest preview (Demo Only)"
      >
        {inspectProposal && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-md border border-slate-200 p-3.5 dark:border-slate-800">
              <div>
                <div className="text-slate-500">Medicine</div>
                <div className="font-semibold text-slate-900 dark:text-slate-100">
                  {getMedicine(inspectProposal.medicineId)?.name}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Batch & Expiry</div>
                <div className="font-mono font-semibold">
                  {inspectProposal.batchNumber} · {formatDateShort(inspectProposal.batchExpiryDate)}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Route</div>
                <div className="font-medium">
                  {getFacility(inspectProposal.sourceFacilityId)?.name} →{" "}
                  {getFacility(inspectProposal.destinationFacilityId)?.name}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Proposed Quantity</div>
                <div className="font-mono font-bold text-teal-700 dark:text-teal-400">
                  {inspectProposal.proposedQuantity}{" "}
                  {getMedicine(inspectProposal.medicineId)?.unit}
                </div>
              </div>
            </div>

            <div>
              <h3 className="font-semibold text-slate-900 dark:text-slate-100">
                All Checked Constraints
              </h3>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                {inspectProposal.constraintsChecked.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="font-semibold text-slate-900 dark:text-slate-100">
                Verification Checklist Before Dispatch
              </h3>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                {inspectProposal.verificationConditions.map((v) => (
                  <li key={v}>{v}</li>
                ))}
              </ul>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setInspectProposal(null)}>
                Close
              </Button>
              {inspectProposal.status === "Pending" && (
                <Button
                  variant="secondary"
                  onClick={() => {
                    updateProposalStatus(inspectProposal.id, "Approved");
                    setInspectProposal(null);
                  }}
                >
                  Approve Demo Proposal
                </Button>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Compare Alternatives Modal */}
      <Modal
        open={Boolean(compareProposal)}
        onClose={() => setCompareProposal(null)}
        title={`Alternative Source Comparison — ${compareProposal?.id ?? ""}`}
        subtitle={getMedicine(compareProposal?.medicineId ?? "")?.name}
      >
        {compareProposal && (
          <div className="space-y-4 text-xs">
            <div className="rounded-md border border-teal-200 bg-teal-50/60 p-3 dark:border-teal-900 dark:bg-teal-950/30">
              <div className="font-semibold text-teal-900 dark:text-teal-300">
                Recommended Primary Source: {getFacility(compareProposal.sourceFacilityId)?.name}
              </div>
              <p className="mt-1 text-slate-700 dark:text-slate-300">
                {compareProposal.selectionReason} ({compareProposal.estimatedTravelHours}h transit, {compareProposal.distanceKm} km)
              </p>
            </div>

            {compareProposal.alternatives.length === 0 ? (
              <p className="text-slate-500">
                No other facilities currently hold excess non-expired stock for this medicine in the synthetic dataset.
              </p>
            ) : (
              <div className="divide-y divide-slate-200 rounded-md border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
                {compareProposal.alternatives.map((alt) => (
                  <div key={alt.facilityId} className="space-y-1 p-3">
                    <div className="flex items-center justify-between font-semibold text-slate-900 dark:text-slate-100">
                      <span>{getFacility(alt.facilityId)?.name}</span>
                      <span className="font-mono">
                        {alt.availableQty} units · {alt.travelHours}h ({alt.distanceKm} km)
                      </span>
                    </div>
                    <p className="text-slate-600 dark:text-slate-400">{alt.note}</p>
                  </div>
                ))}
              </div>
            )}

            <div className="flex justify-end">
              <Button variant="outline" onClick={() => setCompareProposal(null)}>
                Close Comparison
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
