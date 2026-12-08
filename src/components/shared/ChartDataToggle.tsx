import { BarChart3, Table2 } from "lucide-react";
import { cn } from "@/src/utils/cn";

export function ChartDataToggle({
  mode,
  onChange,
  label = "Chart display mode",
}: {
  mode: "chart" | "table";
  onChange: (mode: "chart" | "table") => void;
  label?: string;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="inline-flex items-center rounded-md border border-slate-200 bg-slate-100 p-0.5 dark:border-slate-700 dark:bg-slate-800"
    >
      <button
        type="button"
        onClick={() => onChange("chart")}
        className={cn(
          "inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium whitespace-nowrap transition-colors",
          mode === "chart"
            ? "bg-white text-[#0B1F3A] shadow-xs dark:bg-slate-900 dark:text-slate-100"
            : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
        )}
      >
        <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
        Chart
      </button>
      <button
        type="button"
        onClick={() => onChange("table")}
        className={cn(
          "inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium whitespace-nowrap transition-colors",
          mode === "table"
            ? "bg-white text-[#0B1F3A] shadow-xs dark:bg-slate-900 dark:text-slate-100"
            : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
        )}
      >
        <Table2 className="h-3.5 w-3.5" aria-hidden="true" />
        Data Table
      </button>
    </div>
  );
}
