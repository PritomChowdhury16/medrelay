import React, { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Lock } from "lucide-react";
import { AuthLayout } from "@/src/components/auth/AuthLayout";
import { Button } from "@/src/components/ui/button";
import { Input } from "@/src/components/ui/input";
import { useAuth } from "@/src/hooks/useAuth";

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { authConfig, isLoading, passwordRecoveryMode, isAuthenticated, completePasswordReset } =
    useAuth();

  const token = searchParams.get("token")?.trim() ?? "";
  const urlError =
    searchParams.get("error_description")?.trim() || searchParams.get("error")?.trim() || "";

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(urlError);
  const [completed, setCompleted] = useState(false);

  const isSupabaseMode = authConfig?.authMode === "supabase";
  const canResetViaSupabase = isSupabaseMode && (passwordRecoveryMode || isAuthenticated);
  const missingLocalToken = !isLoading && authConfig !== null && !isSupabaseMode && !token;
  const missingSupabaseRecovery = !isLoading && isSupabaseMode && !canResetViaSupabase;

  const passwordChecks = useMemo(() => {
    const hasLength = newPassword.length >= 8;
    const hasLetter = /[a-zA-Z]/.test(newPassword);
    const hasNumberOrSymbol = /[0-9]|[^a-zA-Z0-9]/.test(newPassword);
    return {
      hasLength,
      hasLetter,
      hasNumberOrSymbol,
      valid: hasLength && hasLetter && hasNumberOrSymbol,
    };
  }, [newPassword]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    if (!passwordChecks.valid) {
      setError(
        "Password must be at least 8 characters and include letters plus at least one number or symbol."
      );
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Password confirmation does not match.");
      return;
    }

    setSubmitting(true);
    try {
      await completePasswordReset(newPassword, token || undefined);
      setCompleted(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to reset password.");
    } finally {
      setSubmitting(false);
    }
  };

  if (completed) {
    return (
      <AuthLayout
        title="Password updated"
        subtitle="Your new password is active."
      >
        <div className="space-y-4">
          <div className="flex items-start gap-2.5 rounded-md border border-teal-200 bg-teal-50 p-4 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-600 dark:text-teal-400" />
            <div>
              <div className="font-semibold">Password reset complete</div>
              <p className="mt-1">
                {canResetViaSupabase
                  ? "Your session is active with the updated password."
                  : "Sign in using your email and new password."}
              </p>
            </div>
          </div>
          <Button
            type="button"
            className="h-10 w-full"
            onClick={() => navigate(canResetViaSupabase ? "/" : "/login", { replace: true })}
          >
            {canResetViaSupabase ? "Open MedRelay Dashboard" : "Continue to Sign In"}
          </Button>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title="Set a new password"
      subtitle="Choose a strong password to protect your MedRelay AI account."
    >
      {isLoading || authConfig === null ? (
        <div className="py-6 text-center text-xs text-slate-500">
          Verifying password recovery session...
        </div>
      ) : missingLocalToken || missingSupabaseRecovery ? (
        <div className="space-y-4">
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              {urlError ||
                "A valid password reset session or token is required. Request a new password reset link first."}
            </span>
          </div>
          <Button type="button" className="h-10 w-full" onClick={() => navigate("/forgot-password")}>
            Request Password Reset
          </Button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div>
            <label
              htmlFor="reset-password"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              New Password
            </label>
            <div className="relative">
              <Lock
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <Input
                id="reset-password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                placeholder="At least 8 characters"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="h-10 pr-10 pl-9"
                required
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-1 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            <div className="mt-2 grid grid-cols-3 gap-1.5 text-[11px]">
              <span
                className={
                  passwordChecks.hasLength
                    ? "text-teal-700 dark:text-teal-400"
                    : "text-slate-400"
                }
              >
                8+ characters
              </span>
              <span
                className={
                  passwordChecks.hasLetter
                    ? "text-teal-700 dark:text-teal-400"
                    : "text-slate-400"
                }
              >
                Includes letter
              </span>
              <span
                className={
                  passwordChecks.hasNumberOrSymbol
                    ? "text-teal-700 dark:text-teal-400"
                    : "text-slate-400"
                }
              >
                Number or symbol
              </span>
            </div>
          </div>

          <div>
            <label
              htmlFor="reset-confirm"
              className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Confirm New Password
            </label>
            <Input
              id="reset-confirm"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="Re-enter your new password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="h-10"
              required
            />
          </div>

          <Button type="submit" className="h-10 w-full" disabled={submitting}>
            {submitting ? "Updating password..." : "Update Password"}
          </Button>

          <div className="border-t border-slate-100 pt-4 text-center text-xs dark:border-slate-800">
            <Link
              to="/login"
              className="font-semibold text-teal-700 hover:underline dark:text-teal-400"
            >
              Back to Sign In
            </Link>
          </div>
        </form>
      )}
    </AuthLayout>
  );
}
