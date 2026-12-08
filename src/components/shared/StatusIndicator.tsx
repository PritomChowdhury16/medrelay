import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  XCircle,
} from "lucide-react";
import type { ExpiryStatus, ProposalStatus, RiskLevel, StockStatus } from "@/src/types";
import { cn } from "@/src/utils/cn";

type StatusKind =
  | StockStatus
  | ExpiryStatus
  | RiskLevel
  | ProposalStatus
  | "Recommended"
  | "Draft Order"
  | "Normal";

export function StatusIndicator({
  status,
  className,
}: {
  status: StatusKind;
  className?: string;
}) {
  const config: Record<
    string,
    { colorClass: string; icon: typeof CheckCircle2 }
  > = {
    Critical: {
      colorClass: "text-red-700 dark:text-red-400",
      icon: AlertOctagon,
    },
    Expired: {
      colorClass: "text-red-700 dark:text-red-400",
      icon: XCircle,
    },
    Rejected: {
      colorClass: "text-red-700 dark:text-red-400",
      icon: XCircle,
    },
    High: {
      colorClass: "text-amber-700 dark:text-amber-400",
      icon: AlertTriangle,
    },
    "Low Stock": {
      colorClass: "text-amber-700 dark:text-amber-400",
      icon: AlertTriangle,
    },
    "Expiring Soon": {
      colorClass: "text-amber-700 dark:text-amber-400",
      icon: Clock,
    },
    Moderate: {
      colorClass: "text-cyan-700 dark:text-cyan-400",
      icon: Info,
    },
    Watch: {
      colorClass: "text-cyan-700 dark:text-cyan-400",
      icon: Clock,
    },
    Pending: {
      colorClass: "text-amber-700 dark:text-amber-400",
      icon: Clock,
    },
    "Review Requested": {
      colorClass: "text-cyan-700 dark:text-cyan-400",
      icon: Info,
    },
    Recommended: {
      colorClass: "text-cyan-700 dark:text-cyan-400",
      icon: Info,
    },
    "Draft Order": {
      colorClass: "text-amber-700 dark:text-amber-400",
      icon: Clock,
    },
    Healthy: {
      colorClass: "text-emerald-700 dark:text-emerald-400",
      icon: CheckCircle2,
    },
    Normal: {
      colorClass: "text-emerald-700 dark:text-emerald-400",
      icon: CheckCircle2,
    },
    Low: {
      colorClass: "text-emerald-700 dark:text-emerald-400",
      icon: CheckCircle2,
    },
    Surplus: {
      colorClass: "text-teal-700 dark:text-teal-400",
      icon: CheckCircle2,
    },
    Approved: {
      colorClass: "text-emerald-700 dark:text-emerald-400",
      icon: CheckCircle2,
    },
    Completed: {
      colorClass: "text-teal-700 dark:text-teal-400",
      icon: CheckCircle2,
    },
  };

  const entry = config[status] ?? {
    colorClass: "text-slate-600 dark:text-slate-300",
    icon: Info,
  };
  const Icon = entry.icon;

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 text-xs font-semibold whitespace-nowrap",
        entry.colorClass,
        className
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{status}</span>
    </span>
  );
}
