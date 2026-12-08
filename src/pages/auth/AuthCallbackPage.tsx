import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { AuthLayout } from "@/src/components/auth/AuthLayout";
import { Button } from "@/src/components/ui/button";
import { useAuth } from "@/src/hooks/useAuth";
import { getSupabaseClient } from "@/src/lib/supabaseClient";

export function AuthCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { authConfig, isLoading, setSupabaseSessionTokens } = useAuth();

  const [error, setError] = useState("");
  const [popupCompleted, setPopupCompleted] = useState(false);

  useEffect(() => {
    if (isLoading) return;

    const urlError =
      searchParams.get("error_description") ||
      searchParams.get("error") ||
      "";
    if (urlError) {
      setError(urlError);
      return;
    }

    if (authConfig?.authMode !== "supabase") {
      setError(
        "Supabase Auth is not configured in this workspace yet. Returning to standard sign-in."
      );
      return;
    }

    const client = getSupabaseClient(authConfig.supabaseUrl, authConfig.supabaseAnonKey);
    if (!client) {
      setError("Unable to initialize Supabase authentication client.");
      return;
    }

    let cancelled = false;

    async function completeCallback() {
      if (!client) return;
      try {
        let { data, error: sessionErr } = await client.auth.getSession();
        const code = searchParams.get("code");

        if (!data.session && code) {
          const exchanged = await client.auth.exchangeCodeForSession(code);
          data = exchanged.data;
          sessionErr = exchanged.error;
        }

        if (sessionErr) {
          throw new Error(sessionErr.message);
        }

        const session = data.session;
        if (!session?.access_token) {
          throw new Error("No authentication session was returned from the provider.");
        }

        if (cancelled) return;

        if (window.opener && !window.opener.closed) {
          window.opener.postMessage(
            {
              type: "MEDRELAY_OAUTH_SESSION",
              accessToken: session.access_token,
              refreshToken: session.refresh_token,
            },
            window.location.origin
          );
          setPopupCompleted(true);
          window.close();
          return;
        }

        await setSupabaseSessionTokens(session.access_token, session.refresh_token);
        if (!cancelled) {
          navigate("/", { replace: true });
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Authentication callback failed.");
        }
      }
    }

    void completeCallback();

    return () => {
      cancelled = true;
    };
  }, [authConfig, isLoading, navigate, searchParams, setSupabaseSessionTokens]);

  return (
    <AuthLayout
      title="Completing sign-in"
      subtitle="Finalizing your verified session with MedRelay AI."
    >
      {error ? (
        <div className="space-y-4">
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3.5 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <Button type="button" className="h-10 w-full" onClick={() => navigate("/login")}>
            Return to Sign In
          </Button>
        </div>
      ) : popupCompleted ? (
        <div className="space-y-4">
          <div className="flex items-start gap-2.5 rounded-md border border-teal-200 bg-teal-50 p-4 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-600 dark:text-teal-400" />
            <span>
              Authentication complete. You may close this window and return to MedRelay AI.
            </span>
          </div>
          <Button type="button" variant="outline" className="w-full" onClick={() => window.close()}>
            Close Window
          </Button>
        </div>
      ) : (
        <div className="flex flex-col items-center justify-center gap-3 py-8 text-center">
          <Loader2 className="h-7 w-7 animate-spin text-teal-600" />
          <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
            Restoring your session and checking role permissions...
          </p>
        </div>
      )}
    </AuthLayout>
  );
}
