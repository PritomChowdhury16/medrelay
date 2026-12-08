import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, Loader2, Mail } from "lucide-react";
import { AuthLayout } from "@/src/components/auth/AuthLayout";
import { Button } from "@/src/components/ui/button";
import { Input } from "@/src/components/ui/input";
import { useAuth } from "@/src/hooks/useAuth";

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { authConfig, verifyEmailToken, resendVerificationEmail } = useAuth();

  const token = searchParams.get("token")?.trim() ?? "";
  const attemptedTokenRef = useRef<string | null>(null);

  const [status, setStatus] = useState<"idle" | "verifying" | "verified" | "error">(
    token ? "verifying" : "idle"
  );
  const [verifiedEmail, setVerifiedEmail] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [resendEmail, setResendEmail] = useState("");
  const [resending, setResending] = useState(false);
  const [previewToken, setPreviewToken] = useState<string | null>(null);
  const [resendNotice, setResendNotice] = useState("");

  useEffect(() => {
    if (!token || attemptedTokenRef.current === token) return;
    attemptedTokenRef.current = token;
    setStatus("verifying");
    setError("");

    verifyEmailToken(token)
      .then((user) => {
        setVerifiedEmail(user.email);
        setStatus("verified");
      })
      .catch((err) => {
        setStatus("error");
        setError(
          err instanceof Error
            ? err.message
            : "Verification token is invalid or has already been used."
        );
      });
  }, [token, verifyEmailToken]);

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resendEmail.trim()) return;
    setResending(true);
    setError("");
    setResendNotice("");
    setPreviewToken(null);
    try {
      const res = await resendVerificationEmail(resendEmail);
      setPreviewToken(res.previewToken);
      setResendNotice("If an unverified account matches that email, a fresh link is ready.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to resend verification link.");
    } finally {
      setResending(false);
    }
  };

  return (
    <AuthLayout
      title="Email verification"
      subtitle="Confirm your email ownership before accessing operational inventory workflows."
    >
      {status === "verifying" && (
        <div className="flex flex-col items-center justify-center gap-3 py-8 text-center">
          <Loader2 className="h-7 w-7 animate-spin text-teal-600" />
          <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
            Verifying your email confirmation link...
          </p>
        </div>
      )}

      {status === "verified" && (
        <div className="space-y-4">
          <div className="flex items-start gap-2.5 rounded-md border border-teal-200 bg-teal-50 p-4 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-600 dark:text-teal-400" />
            <div>
              <div className="font-semibold">Email verified</div>
              <p className="mt-1">
                {verifiedEmail ? `${verifiedEmail} is now verified.` : "Your email is verified."} You
                can now sign in with your credentials.
              </p>
            </div>
          </div>
          <Button type="button" className="h-10 w-full" onClick={() => navigate("/login")}>
            Continue to Sign In
          </Button>
        </div>
      )}

      {(status === "idle" || status === "error") && (
        <div className="space-y-4">
          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {resendNotice && (
            <div
              role="status"
              className="space-y-2 rounded-md border border-teal-200 bg-teal-50 p-3 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200"
            >
              <p>{resendNotice}</p>
              {previewToken && (
                <Link
                  to={`/verify-email?token=${encodeURIComponent(previewToken)}`}
                  className="inline-block font-semibold text-teal-800 underline hover:no-underline dark:text-teal-300"
                >
                  Verify Email Now (Local Preview)
                </Link>
              )}
            </div>
          )}

          {authConfig?.authMode === "supabase" ? (
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Open the verification link delivered to your inbox, or enter your email below to resend it.
            </p>
          ) : (
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Need a new verification link? Enter the email address used during registration.
            </p>
          )}

          <form onSubmit={handleResend} className="space-y-3">
            <div>
              <label
                htmlFor="verify-resend-email"
                className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
              >
                Account Email
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <Input
                  id="verify-resend-email"
                  type="email"
                  value={resendEmail}
                  onChange={(e) => setResendEmail(e.target.value)}
                  placeholder="name@hospital.org"
                  className="h-10 pl-9"
                  required
                />
              </div>
            </div>
            <Button type="submit" className="h-10 w-full" disabled={resending}>
              {resending ? "Preparing verification link..." : "Resend Verification Link"}
            </Button>
          </form>

          <div className="border-t border-slate-100 pt-4 text-center text-xs dark:border-slate-800">
            <Link
              to="/login"
              className="font-semibold text-teal-700 hover:underline dark:text-teal-400"
            >
              Back to Sign In
            </Link>
          </div>
        </div>
      )}
    </AuthLayout>
  );
}
