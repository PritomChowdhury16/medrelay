import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { Loader2, ShieldAlert } from "lucide-react";
import { useAuth } from "@/src/hooks/useAuth";
import type { UserRole } from "@/src/types/auth";

export function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: React.ReactNode;
  allowedRoles?: UserRole[];
}) {
  const { isLoading, isAuthenticated, user } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[#F4F7FA] text-slate-700 dark:bg-[#0B1320] dark:text-slate-200">
        <Loader2 className="h-7 w-7 animate-spin text-teal-600" />
        <p className="text-sm font-medium">Verifying MedRelay AI session...</p>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F4F7FA] p-6 dark:bg-[#0B1320]">
        <div className="max-w-md rounded-lg border border-slate-200 bg-white p-6 text-center shadow-xs dark:border-slate-800 dark:bg-[#111C2E]">
          <ShieldAlert className="mx-auto h-8 w-8 text-red-600 dark:text-red-400" />
          <h2 className="font-display mt-3 text-lg font-bold text-[#0B1F3A] dark:text-slate-100">
            Access Restricted
          </h2>
          <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-400">
            Your current role ({user.role}) does not have permission to view this section.
          </p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}

export function PublicOnlyRoute({ children }: { children: React.ReactNode }) {
  const { isLoading, isAuthenticated } = useAuth();

  if (isLoading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[#F4F7FA] text-slate-700 dark:bg-[#0B1320] dark:text-slate-200">
        <Loader2 className="h-7 w-7 animate-spin text-teal-600" />
        <p className="text-sm font-medium">Loading MedRelay AI...</p>
      </div>
    );
  }

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  return <>{children}</>;
}
