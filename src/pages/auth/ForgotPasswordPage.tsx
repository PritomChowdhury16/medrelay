import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, CheckCircle2, Mail } from "lucide-react";
import { AuthLayout } from "@/src/components/auth/AuthLayout";
import { Button } from "@/src/components/ui/button";
import { Input } from "@/src/components/ui/input";
import { useAuth } from "@/src/hooks/useAuth";

export function ForgotPasswordPage() {
  const { requestPasswordReset } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const [previewToken, setPreviewToken] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    if (!email.trim().includes("@")) {
      setError("Enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await requestPasswordReset(email.trim());
      setPreviewToken(res.previewToken);
      setSent(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to request password reset.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title="Forgot your password?"
      subtitle="Enter your work email and we will prepare password recovery instructions."
    >
      {sent ? (
        <div className="space-y-4">
          <div
            role="status"
            className="flex items-start gap-2.5 rounded-md border border-teal-200 bg-teal-50 p-4 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-600 dark:text-teal-400" />
            <div className="space-y-1">
              <div className="font-semibold">Reset instructions prepared</div>
              <p>
                If an active account exists for <strong>{email.trim().toLowerCase()}</strong>, a
                password reset link has been generated.
              </p>
            </div>
          </div>

          {previewToken && (
            <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-700 dark:bg-slate-900">
              <div className="font-semibold text-slate-800 dark:text-slate-100">
                Local Preview Password Reset
              </div>
              <p className="text-slate-600 dark:text-slate-400">
                No SMTP mail server is configured in local preview mode. Open the single-use reset screen below:
              </p>
              <Button
                type="button"
                variant="secondary"
                className="w-full"
                onClick={() => navigate(`/reset-password?token=${encodeURIComponent(previewToken)}`)}
              >
                Reset Password Now
              </Button>
            </div>
          )}

          <Button type="button" variant="outline" className="h-10 w-full" onClick={() => navigate("/login")}>
            Return to Sign In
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
              htmlFor="forgot-email"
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
                id="forgot-email"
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

          <Button type="submit" className="h-10 w-full" disabled={submitting}>
            {submitting ? "Preparing recovery..." : "Send Reset Instructions"}
          </Button>

          <div className="border-t border-slate-100 pt-4 text-center text-xs text-slate-600 dark:border-slate-800 dark:text-slate-400">
            Remembered your password?{" "}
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
