import React from "react";
import { Lock, ShieldCheck, Users } from "lucide-react";

export function AuthLayout({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <div className="grid min-h-screen bg-[#F4F7FA] text-slate-900 lg:grid-cols-12 dark:bg-[#0B1320] dark:text-slate-100">
      {/* Left Brand & Governance Context Column */}
      <aside className="relative hidden flex-col justify-between bg-[#0B1F3A] p-10 text-white lg:col-span-5 lg:flex dark:bg-[#071120]">
        <div>
          <div className="flex items-center gap-3">
            <svg
              width="36"
              height="36"
              viewBox="0 0 32 32"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              className="shrink-0"
              aria-hidden="true"
            >
              <rect width="32" height="32" rx="7" fill="#0D9488" />
              <path
                d="M16 7V25M7 16H25"
                stroke="white"
                strokeWidth="2.5"
                strokeLinecap="round"
              />
              <circle cx="16" cy="16" r="4" fill="#0B1F3A" stroke="white" strokeWidth="1.75" />
            </svg>
            <div>
              <div className="font-display text-lg font-bold tracking-tight text-white">
                MedRelay AI
              </div>
              <div className="text-xs text-slate-300">
                Predictive Healthcare Inventory Intelligence
              </div>
            </div>
          </div>

          <div className="mt-14 max-w-md space-y-4">
            <h1 className="font-display text-3xl leading-tight font-bold tracking-tight text-balance text-white">
              Predict Shortages. Prevent Waste. Save Lives.
            </h1>
            <p className="text-sm leading-relaxed text-slate-300">
              Sign in to monitor facility inventory coverage, inspect FEFO expiry risk,
              and govern inter-facility medicine redistribution workflows.
            </p>
          </div>
        </div>

        <div className="space-y-4 border-t border-white/10 pt-8 text-xs text-slate-300">
          <div className="flex items-start gap-3">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" aria-hidden="true" />
            <div>
              <div className="font-semibold text-white">Server-Verified Role Security</div>
              <p className="mt-0.5 text-slate-300">
                Every API request verifies your signed session token and database role permissions.
              </p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <Users className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" aria-hidden="true" />
            <div>
              <div className="font-semibold text-white">Least-Privilege Onboarding</div>
              <p className="mt-0.5 text-slate-300">
                New accounts start with read-only Viewer access until an authorized Admin assigns operational privileges.
              </p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <Lock className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" aria-hidden="true" />
            <div>
              <div className="font-semibold text-white">Full Audit Accountability</div>
              <p className="mt-0.5 text-slate-300">
                All inventory adjustments, transfer approvals, and role changes are recorded to immutable audit trails.
              </p>
            </div>
          </div>
        </div>
      </aside>

      {/* Right Authentication Form Canvas */}
      <main className="flex flex-col items-center justify-center px-4 py-10 sm:px-8 lg:col-span-7">
        <div className="w-full max-w-md">
          {/* Compact mobile brand header */}
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <svg
              width="32"
              height="32"
              viewBox="0 0 32 32"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              aria-hidden="true"
            >
              <rect width="32" height="32" rx="7" fill="#0D9488" />
              <path d="M16 7V25M7 16H25" stroke="white" strokeWidth="2.5" strokeLinecap="round" />
              <circle cx="16" cy="16" r="4" fill="#0B1F3A" stroke="white" strokeWidth="1.75" />
            </svg>
            <div>
              <div className="font-display text-base font-bold text-[#0B1F3A] dark:text-white">
                MedRelay AI
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                Predict Shortages. Prevent Waste. Save Lives.
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-xs sm:p-8 dark:border-slate-800 dark:bg-[#111C2E]">
            <div className="mb-6">
              <h2 className="font-display text-xl font-bold tracking-tight text-[#0B1F3A] dark:text-slate-100">
                {title}
              </h2>
              <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{subtitle}</p>
            </div>
            {children}
          </div>
        </div>
      </main>
    </div>
  );
}
