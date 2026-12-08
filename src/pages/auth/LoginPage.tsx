import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Lock, Mail } from "lucide-react";
import { AuthLayout } from "@/src/components/auth/AuthLayout";
import { GoogleOAuthButton } from "@/src/components/auth/GoogleOAuthButton";
import { Button } from "@/src/components/ui/button";
import { Input } from "@/src/components/ui/input";
import { useAuth } from "@/src/hooks/useAuth";
import { ApiHttpError } from "@/src/lib/apiClient";

export function LoginPage() {
  const { authConfig, loginWithEmail, resendVerificationEmail } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTarget =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [needsVerification, setNeedsVerification] = useState(false);
  const [resending, setResending] = useState(false);
  const [resendNotice, setResendNotice] = useState("");
  const [previewVerifyToken, setPreviewVerifyToken] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setResendNotice("");
    setPreviewVerifyToken(null);
    setNeedsVerification(false);

    if (!email.trim() || !password) {
      setError("Enter both your email address and password.");
      return;
    }

    setSubmitting(true);
    try {
      await loginWithEmail(email, password);
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Unable to sign in.";
      const isUnverified =
        (err instanceof ApiHttpError && err.errorCode === "EMAIL_NOT_VERIFIED") ||
        msg.toLowerCase().includes("email not confirmed") ||
        msg.toLowerCase().includes("not verified");
      setNeedsVerification(isUnverified);
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendVerification = async () => {
    if (!email.trim()) return;
    setResending(true);
    setResendNotice("");
    try {
      const res = await resendVerificationEmail(email);
      setPreviewVerifyToken(res.previewToken);
      setResendNotice("A fresh verification link has been prepared for your email address.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to resend verification email.");
    } finally {
      setResending(false);
    }
  };

  return (
    <AuthLayout
      title="Sign in to MedRelay AI"
      subtitle="Access facility stockout forecasts, FEFO expiry intelligence, and redistribution workflows."
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {error && (
          <div
            role="alert"
            className="rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div className="space-y-2">
                <p>{error}</p>
                {needsVerification && (
                  <button
                    type="button"
                    disabled={resending}
                    onClick={handleResendVerification}
                    className="font-semibold text-red-900 underline hover:no-underline dark:text-red-100"
                  >
                    {resending ? "Preparing link..." : "Resend verification email"}
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {resendNotice && (
          <div
            role="status"
            className="space-y-2 rounded-md border border-teal-200 bg-teal-50 p-3 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200"
          >
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-600 dark:text-teal-400" />
              <span>{resendNotice}</span>
            </div>
            {previewVerifyToken && (
              <div>
                <Link
                  to={`/verify-email?token=${encodeURIComponent(previewVerifyToken)}`}
                  className="inline-block font-semibold text-teal-800 underline hover:no-underline dark:text-teal-300"
                >
                  Open preview verification link
                </Link>
              </div>
            )}
          </div>
        )}

        <div>
          <label
            htmlFor="login-email"
            className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
          >
            Work Email
          </label>
          <div className="relative">
            <Mail
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <Input
              id="login-email"
              type="email"
              autoComplete="email"
              placeholder="name@hospital.org"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="h-10 pl-9"
              required
            />
          </div>
        </div>

        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <label
              htmlFor="login-password"
              className="block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Password
            </label>
            <Link
              to="/forgot-password"
              className="text-xs font-medium text-teal-700 hover:underline dark:text-teal-400"
            >
              Forgot password?
            </Link>
          </div>
          <div className="relative">
            <Lock
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <Input
              id="login-password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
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
        </div>

        <Button type="submit" className="h-10 w-full" disabled={submitting}>
          {submitting ? "Signing in..." : "Sign In"}
        </Button>

        <div className="relative py-2">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t border-slate-200 dark:border-slate-700" />
          </div>
          <div className="relative flex justify-center text-xs uppercase">
            <span className="bg-white px-2.5 text-slate-400 dark:bg-[#111C2E]">or</span>
          </div>
        </div>

        <GoogleOAuthButton onError={setError} />
      </form>

      <div className="mt-6 border-t border-slate-100 pt-4 text-center text-xs text-slate-600 dark:border-slate-800 dark:text-slate-400">
        Need an account?{" "}
        <Link
          to="/register"
          className="font-semibold text-teal-700 hover:underline dark:text-teal-400"
        >
          Create Viewer Account
        </Link>
      </div>

      {authConfig?.authMode === "local_preview" && (
        <div className="mt-4 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-500 dark:border-slate-800 dark:bg-slate-900/70 dark:text-slate-400">
          Running in local session mode until Supabase Auth credentials are configured. Sessions remain verified via signed tokens and server-side RBAC.
        </div>
      )}
    </AuthLayout>
  );
}
