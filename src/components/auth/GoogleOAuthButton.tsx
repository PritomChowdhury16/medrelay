import { useState } from "react";
import { Button } from "@/src/components/ui/button";
import { useAuth } from "@/src/hooks/useAuth";

export function GoogleOAuthButton({
  onError,
  label = "Continue with Google",
}: {
  onError: (msg: string) => void;
  label?: string;
}) {
  const { authConfig, loginWithGoogle } = useAuth();
  const [submitting, setSubmitting] = useState(false);

  const googleConfigured = Boolean(authConfig?.googleOAuthEnabled);

  const handleClick = async () => {
    onError("");
    setSubmitting(true);
    try {
      await loginWithGoogle();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Unable to start Google sign-in.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-1.5">
      <Button
        type="button"
        variant="outline"
        className="w-full h-10 justify-center font-medium"
        disabled={submitting}
        onClick={handleClick}
      >
        <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
          <path
            fill="#4285F4"
            d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
          />
          <path
            fill="#34A853"
            d="M12 24c3.3 0 6.08-1.09 8.11-2.96l-3.88-3.05c-1.09.73-2.48 1.16-4.23 1.16-3.25 0-6-2.19-6.98-5.14H1.01v3.14C3.05 21.2 7.24 24 12 24Z"
          />
          <path
            fill="#FBBC05"
            d="M5.02 14.01c-.25-.73-.39-1.51-.39-2.31s.14-1.58.39-2.31V6.25H1.01C.37 7.53 0 8.97 0 10.5s.37 2.97 1.01 4.25l4.01-3.14Z"
          />
          <path
            fill="#EA4335"
            d="M12 4.75c1.8 0 3.41.62 4.68 1.84l3.51-3.51C18.07 1.19 15.3 0 12 0 7.24 0 3.05 2.8 1.01 6.86l4.01 3.14C6 6.94 8.75 4.75 12 4.75Z"
          />
        </svg>
        <span>{submitting ? "Connecting to Google..." : label}</span>
      </Button>
      {!googleConfigured && authConfig !== null && (
        <p className="text-[11px] text-slate-500 dark:text-slate-400">
          Google OAuth requires active Supabase Auth &amp; Google provider configuration.
        </p>
      )}
    </div>
  );
}
