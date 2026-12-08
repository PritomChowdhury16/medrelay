import { useState } from "react";
import {
  Calculator,
  CheckCircle2,
  MessageSquareWarning,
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
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import type { DecisionRecommendation } from "@/src/types";
import { cn } from "@/src/utils/cn";

export function DecisionCenterPage() {
  const { decisions, getFacility, getMedicine, updateDecisionStatus } =
    useMedRelayStore();

  const [categoryFilter, setCategoryFilter] = useState<string>("ALL");
  const [calcModalDecision, setCalcModalDecision] =
    useState<DecisionRecommendation | null>(null);

  const filtered = decisions.filter(
    (d) => categoryFilter === "ALL" || d.category === categoryFilter
  );

  return (
    <div className="space-y-6">
      <DemoNoticeBanner contextNote="Decision explanations show transparent rule-based evidence from synthetic data and require human approval. Simulated explanations are not verified clinical directives." />

      {/* Category Filter */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="group"
          aria-label="Filter decisions by category"
          className="inline-flex flex-wrap rounded-md border border-slate-200 bg-slate-100 p-0.5 dark:border-slate-700 dark:bg-slate-800"
        >
          {(
            [
              "ALL",
              "Redistribution",
              "Procurement",
              "Expiry Mitigation",
            ] as const
          ).map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={cn(
                "rounded px-3 py-1.5 text-xs font-medium whitespace-nowrap transition-colors",
                categoryFilter === cat
                  ? "bg-white text-[#0B1F3A] shadow-xs dark:bg-slate-900 dark:text-slate-100"
                  : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
              )}
            >
              {cat === "ALL" ? "All Recommendations" : cat}
            </button>
          ))}
        </div>
        <span className="text-xs text-slate-500">
          {filtered.filter((d) => d.status === "Pending").length} pending human sign-off
        </span>
      </div>

      {/* Decision Cards */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        {filtered.map((rec) => {
          const med = getMedicine(rec.medicineId);
          const src = rec.sourceFacilityId
            ? getFacility(rec.sourceFacilityId)
            : undefined;
          const dst = getFacility(rec.destinationFacilityId);

          return (
            <Card key={rec.id} className="flex flex-col justify-between">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold text-slate-700 dark:text-slate-300">
                      {rec.id}
                    </span>
                    <span aria-hidden="true">·</span>
                    <span>{rec.category}</span>
                    <span aria-hidden="true">·</span>
                    <StatusIndicator status={rec.riskLevel} />
                  </div>
                  <StatusIndicator status={rec.status} />
                </div>
                <CardTitle className="mt-1">{rec.title}</CardTitle>
                <CardDescription>
                  {med?.name} ·{" "}
                  {src ? `${src.shortName} → ${dst?.shortName}` : dst?.shortName}
                </CardDescription>
              </CardHeader>

              <CardContent className="flex-1 space-y-4 text-xs">
                <div className="rounded-md border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-900/60">
                  <div className="font-semibold text-slate-900 dark:text-slate-100">
                    Proposed Action
                  </div>
                  <div className="mt-0.5 text-slate-700 dark:text-slate-300">
                    {rec.proposedAction}
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <div className="font-semibold text-slate-900 dark:text-slate-100">
                      Supporting Evidence (Simulated)
                    </div>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                      {rec.evidencePoints.map((pt) => (
                        <li key={pt}>{pt}</li>
                      ))}
                    </ul>
                  </div>

                  <div>
                    <div className="font-semibold text-slate-900 dark:text-slate-100">
                      Constraints Checked
                    </div>
                    <ul className="mt-1.5 space-y-1 text-slate-600 dark:text-slate-300">
                      {rec.constraintsChecked.map((c) => (
                        <li key={c} className="flex items-start gap-1.5">
                          <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                          <span>{c}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-2 border-t border-slate-100 pt-3 sm:grid-cols-2 dark:border-slate-800">
                  <div>
                    <span className="text-slate-500">Expected Impact: </span>
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {rec.expectedOperationalImpact}
                    </span>
                  </div>
                  <div className="sm:text-right">
                    <span className="text-slate-500">Required Approval: </span>
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {rec.requiredApprovalRole}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setCalcModalDecision(rec)}
                  >
                    <Calculator className="h-3.5 w-3.5" />
                    Calculation Details
                  </Button>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={rec.status === "Review Requested"}
                      onClick={() =>
                        updateDecisionStatus(rec.id, "Review Requested")
                      }
                    >
                      <MessageSquareWarning className="h-3.5 w-3.5 text-cyan-700" />
                      Request Review
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={rec.status === "Rejected"}
                      onClick={() => updateDecisionStatus(rec.id, "Rejected")}
                    >
                      <XCircle className="h-3.5 w-3.5 text-red-600" />
                      Reject
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={rec.status === "Approved"}
                      onClick={() => updateDecisionStatus(rec.id, "Approved")}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Approve
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Calculation Details Modal */}
      <Modal
        open={Boolean(calcModalDecision)}
        onClose={() => setCalcModalDecision(null)}
        title={`Calculation Details — ${calcModalDecision?.id ?? ""}`}
        subtitle="Transparent deterministic demo formula (not a black-box score)"
      >
        {calcModalDecision && (
          <div className="space-y-4 text-xs">
            <div className="rounded-md border border-slate-200 bg-slate-50 p-3 font-mono dark:border-slate-800 dark:bg-slate-900">
              {calcModalDecision.calculationSummary.formula}
            </div>

            <div className="divide-y divide-slate-100 rounded-md border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
              {calcModalDecision.calculationSummary.inputs.map((inp) => (
                <div
                  key={inp.label}
                  className="flex items-center justify-between px-3.5 py-2"
                >
                  <span className="text-slate-600 dark:text-slate-400">
                    {inp.label}
                  </span>
                  <span className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                    {inp.value}
                  </span>
                </div>
              ))}
            </div>

            <div className="rounded-md border border-teal-200 bg-teal-50/70 p-3 font-semibold text-teal-900 dark:border-teal-900 dark:bg-teal-950/30 dark:text-teal-300">
              Computed Output: {calcModalDecision.calculationSummary.output}
            </div>

            <div className="flex justify-end">
              <Button variant="outline" onClick={() => setCalcModalDecision(null)}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
