import React, { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Lock, Mail, Shield, User } from "lucide-react";
import { AuthLayout } from "@/src/components/auth/AuthLayout";
import { GoogleOAuthButton } from "@/src/components/auth/GoogleOAuthButton";
import { Button } from "@/src/components/ui/button";
import { Input } from "@/src/components/ui/input";
import { useAuth } from "@/src/hooks/useAuth";

export function RegisterPage() {
  const { registerWithEmail, resendVerificationEmail } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [createdEmail, setCreatedEmail] = useState<string | null>(null);
  const [previewToken, setPreviewToken] = useState<string | null>(null);
  const [resending, setResending] = useState(false);
  const [resendMessage, setResendMessage] = useState("");

  const passwordChecks = useMemo(() => {
    const hasLength = password.length >= 8;
    const hasLetter = /[a-zA-Z]/.test(password);
    const hasNumberOrSymbol = /[0-9]|[^a-zA-Z0-9]/.test(password);
    return {
      hasLength,
      hasLetter,
      hasNumberOrSymbol,
      valid: hasLength && hasLetter && hasNumberOrSymbol,
    };
  }, [password]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    if (fullName.trim().length < 2) {
      setError("Enter your full name (at least 2 characters).");
      return;
    }
    if (!email.trim().includes("@")) {
      setError("Enter a valid email address.");
      return;
    }
    if (!passwordChecks.valid) {
      setError(
        "Password must be at least 8 characters and include letters plus at least one number or symbol."
      );
      return;
    }
    if (password !== confirmPassword) {
      setError("Password confirmation does not match.");
      return;
    }

    setSubmitting(true);
    try {
      const result = await registerWithEmail({
        fullName: fullName.trim(),
        email: email.trim(),
        password,
      });

      if (!result.verificationRequired) {
        navigate("/", { replace: true });
        return;
      }

      setCreatedEmail(result.user.email || email.trim().toLowerCase());
      setPreviewToken(result.previewVerificationToken ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create account.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async () => {
    if (!createdEmail) return;
    setResending(true);
    setResendMessage("");
    try {
      const res = await resendVerificationEmail(createdEmail);
      if (res.previewToken) {
        setPreviewToken(res.previewToken);
      }
      setResendMessage("Verification link refreshed.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to resend verification email.");
    } finally {
      setResending(false);
    }
  };

  if (createdEmail) {
    return (
      <AuthLayout
        title="Verify your email address"
        subtitle="Account registration is complete with read-only Viewer access."
      >
        <div className="space-y-4 text-sm text-slate-700 dark:text-slate-300">
          <div className="rounded-md border border-teal-200 bg-teal-50 p-4 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200">
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-600 dark:text-teal-400" />
              <div className="space-y-1">
                <p className="font-semibold">Account created for {createdEmail}</p>
                <p>
                  Confirm your email address before signing in. Your initial role is set to{" "}
                  <strong>Viewer</strong>; an Admin can grant operational permissions later.
                </p>
              </div>
            </div>
          </div>

          {resendMessage && (
            <div className="text-xs font-medium text-teal-700 dark:text-teal-400">
              {resendMessage}
            </div>
          )}

          {previewToken && (
            <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-700 dark:bg-slate-900">
              <div className="font-semibold text-slate-800 dark:text-slate-100">
                Local Preview Email Verification
              </div>
              <p className="text-slate-600 dark:text-slate-400">
                No SMTP mail server is configured in local preview mode. Use this single-use verification link directly:
              </p>
              <Button
                type="button"
                variant="secondary"
                className="w-full"
                onClick={() => navigate(`/verify-email?token=${encodeURIComponent(previewToken)}`)}
              >
                Verify Email Now
              </Button>
            </div>
          )}

          <div className="flex flex-col gap-2 pt-2">
            <Button type="button" onClick={() => navigate("/login")} className="w-full">
              Go to Sign In
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={resending}
              onClick={handleResend}
              className="w-full"
            >
              {resending ? "Sending..." : "Resend Verification Email"}
            </Button>
          </div>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Register for MedRelay AI access. New accounts are provisioned as Viewer."
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        <div>
          <label
            htmlFor="register-name"
            className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
          >
            Full Name
          </label>
          <div className="relative">
            <User
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <Input
              id="register-name"
              type="text"
              autoComplete="name"
              placeholder="Dr. Jordan Patel"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="h-10 pl-9"
              required
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="register-email"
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
              id="register-email"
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
          <label
            htmlFor="register-password"
            className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
          >
            Password
          </label>
          <div className="relative">
            <Lock
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <Input
              id="register-password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              placeholder="At least 8 characters"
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
            htmlFor="register-confirm"
            className="mb-1.5 block text-xs font-medium text-slate-700 dark:text-slate-300"
          >
            Confirm Password
          </label>
          <Input
            id="register-confirm"
            type={showPassword ? "text" : "password"}
            autoComplete="new-password"
            placeholder="Re-enter your password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            className="h-10"
            required
          />
        </div>

        <div className="flex items-start gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
          <Shield className="mt-0.5 h-3.5 w-3.5 shrink-0 text-teal-600 dark:text-teal-400" />
          <span>
            New accounts automatically start with the <strong>Viewer</strong> role. Only an authorized Admin can assign Facility Manager or Admin privileges.
          </span>
        </div>

        <Button type="submit" className="h-10 w-full" disabled={submitting}>
          {submitting ? "Creating account..." : "Create Account"}
        </Button>

        <div className="relative py-2">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t border-slate-200 dark:border-slate-700" />
          </div>
          <div className="relative flex justify-center text-xs uppercase">
            <span className="bg-white px-2.5 text-slate-400 dark:bg-[#111C2E]">or</span>
          </div>
        </div>

        <GoogleOAuthButton onError={setError} label="Sign up with Google" />
      </form>

      <div className="mt-6 border-t border-slate-100 pt-4 text-center text-xs text-slate-600 dark:border-slate-800 dark:text-slate-400">
        Already have an account?{" "}
        <Link
          to="/login"
          className="font-semibold text-teal-700 hover:underline dark:text-teal-400"
        >
          Sign In
        </Link>
      </div>
    </AuthLayout>
  );
}
