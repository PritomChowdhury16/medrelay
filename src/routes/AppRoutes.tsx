import { Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute, PublicOnlyRoute } from "@/src/components/auth/ProtectedRoute";
import { AppShell } from "@/src/components/layout/AppShell";
import { MedRelayProvider } from "@/src/hooks/useMedRelayStore";
import { AuditLogsPage } from "@/src/pages/AuditLogsPage";
import { CommandCenterPage } from "@/src/pages/CommandCenterPage";
import { DecisionCenterPage } from "@/src/pages/DecisionCenterPage";
import { ExpiryIntelligencePage } from "@/src/pages/ExpiryIntelligencePage";
import { FacilityMapPage } from "@/src/pages/FacilityMapPage";
import { InventoryExplorerPage } from "@/src/pages/InventoryExplorerPage";
import { ProcurementPlannerPage } from "@/src/pages/ProcurementPlannerPage";
import { RedistributionNetworkPage } from "@/src/pages/RedistributionNetworkPage";
import { SettingsPage } from "@/src/pages/SettingsPage";
import { StockoutPredictionsPage } from "@/src/pages/StockoutPredictionsPage";
import { WhatIfSimulatorPage } from "@/src/pages/WhatIfSimulatorPage";
import { AuthCallbackPage } from "@/src/pages/auth/AuthCallbackPage";
import { ForgotPasswordPage } from "@/src/pages/auth/ForgotPasswordPage";
import { LoginPage } from "@/src/pages/auth/LoginPage";
import { RegisterPage } from "@/src/pages/auth/RegisterPage";
import { ResetPasswordPage } from "@/src/pages/auth/ResetPasswordPage";
import { VerifyEmailPage } from "@/src/pages/auth/VerifyEmailPage";

function ProtectedDashboardLayout() {
  return (
    <ProtectedRoute>
      <MedRelayProvider>
        <AppShell>
          <Routes>
            <Route path="/" element={<CommandCenterPage />} />
            <Route path="/inventory" element={<InventoryExplorerPage />} />
            <Route path="/predictions" element={<StockoutPredictionsPage />} />
            <Route path="/expiry" element={<ExpiryIntelligencePage />} />
            <Route path="/redistribution" element={<RedistributionNetworkPage />} />
            <Route path="/procurement" element={<ProcurementPlannerPage />} />
            <Route path="/map" element={<FacilityMapPage />} />
            <Route path="/simulator" element={<WhatIfSimulatorPage />} />
            <Route path="/decisions" element={<DecisionCenterPage />} />
            <Route path="/audit" element={<AuditLogsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AppShell>
      </MedRelayProvider>
    </ProtectedRoute>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      <Route
        path="/login"
        element={
          <PublicOnlyRoute>
            <LoginPage />
          </PublicOnlyRoute>
        }
      />
      <Route
        path="/register"
        element={
          <PublicOnlyRoute>
            <RegisterPage />
          </PublicOnlyRoute>
        }
      />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/auth/callback" element={<AuthCallbackPage />} />
      <Route path="/auth/callback/" element={<AuthCallbackPage />} />
      <Route path="/*" element={<ProtectedDashboardLayout />} />
    </Routes>
  );
}
