import { Info } from "lucide-react";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";

export function DemoNoticeBanner({ contextNote }: { contextNote?: string }) {
  const { settings } = useMedRelayStore();
  if (!settings.showSyntheticBadges) return null;

  return (
    <div
      role="note"
      className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-300"
    >
      <div className="flex items-center gap-2">
        <Info className="h-3.5 w-3.5 shrink-0 text-teal-600 dark:text-teal-400" aria-hidden="true" />
        <span>
          <strong className="font-semibold text-slate-800 dark:text-slate-100">
            Synthetic Demo Data
          </strong>
          {" · "}
          <span>
            {contextNote ??
              "Simulated hackathon demonstration dataset for supply-chain modeling only. Not real hospital records or clinical validation."}
          </span>
        </span>
      </div>
      <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
        Ref Date: 2026-12-06
      </span>
    </div>
  );
}
