import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import type { SupabaseClient } from "@supabase/supabase-js";
import {
  medrelayApi,
  setAccessTokenProvider,
  setUnauthorizedHandler,
} from "@/src/lib/apiClient";
import { getSupabaseClient } from "@/src/lib/supabaseClient";
import type { AuthConfig, AuthUser, RegisterResult } from "@/src/types/auth";

interface AuthContextValue {
  user: AuthUser | null;
  accessToken: string | null;
  authConfig: AuthConfig | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  passwordRecoveryMode: boolean;
  loginWithEmail: (email: string, password: string) => Promise<AuthUser>;
  registerWithEmail: (input: {
    email: string;
    password: string;
    fullName: string;
  }) => Promise<RegisterResult>;
  verifyEmailToken: (token: string) => Promise<AuthUser>;
  resendVerificationEmail: (email: string) => Promise<{ previewToken: string | null }>;
  loginWithGoogle: () => Promise<void>;
  requestPasswordReset: (email: string) => Promise<{ previewToken: string | null }>;
  completePasswordReset: (newPassword: string, token?: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  updateOwnProfile: (fullName: string) => Promise<AuthUser>;
  setSupabaseSessionTokens: (accessToken: string, refreshToken: string) => Promise<AuthUser | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [authConfig, setAuthConfig] = useState<AuthConfig | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [passwordRecoveryMode, setPasswordRecoveryMode] = useState(false);

  const tokenRef = useRef<string | null>(null);
  const supabaseRef = useRef<SupabaseClient | null>(null);

  const applySession = useCallback((token: string | null, nextUser: AuthUser | null) => {
    tokenRef.current = token;
    setAccessToken(token);
    setUser(nextUser);
  }, []);

  useEffect(() => {
    setAccessTokenProvider(() => tokenRef.current);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      tokenRef.current = null;
      setAccessToken(null);
      setUser(null);
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  const syncUserFromToken = useCallback(
    async (token: string): Promise<AuthUser | null> => {
      try {
        const profile = await medrelayApi.fetchMe(token);
        applySession(token, profile);
        return profile;
      } catch {
        applySession(null, null);
        return null;
      }
    },
    [applySession]
  );

  // Bootstrap authentication config and restore any persisted session
  useEffect(() => {
    let active = true;
    let subscription: { unsubscribe: () => void } | null = null;

    async function bootstrapAuth() {
      setIsLoading(true);
      try {
        let cfg: AuthConfig | null = null;
        for (let attempt = 0; attempt < 3; attempt += 1) {
          try {
            cfg = await medrelayApi.fetchAuthConfig();
            break;
          } catch (err) {
            if (attempt === 2 || !active) {
              throw err;
            }
            await new Promise((resolve) => window.setTimeout(resolve, 600));
          }
        }
        if (!active || !cfg) return;
        setAuthConfig(cfg);

        if (cfg.authMode === "supabase" && cfg.supabaseUrl && cfg.supabaseAnonKey) {
          const client = getSupabaseClient(cfg.supabaseUrl, cfg.supabaseAnonKey);
          supabaseRef.current = client;
          if (client) {
            const { data } = await client.auth.getSession();
            if (!active) return;
            if (data.session?.access_token) {
              await syncUserFromToken(data.session.access_token);
            }

            const { data: listenerData } = client.auth.onAuthStateChange(
              async (event, session) => {
                if (!active) return;
                if (event === "PASSWORD_RECOVERY") {
                  setPasswordRecoveryMode(true);
                }
                if (session?.access_token) {
                  await syncUserFromToken(session.access_token);
                } else if (event === "SIGNED_OUT") {
                  setPasswordRecoveryMode(false);
                  applySession(null, null);
                }
              }
            );
            subscription = listenerData.subscription;
          }
        } else {
          // Local preview mode: restore session via HttpOnly refresh cookie (never localStorage)
          try {
            const refreshed = await medrelayApi.refreshLocalSession();
            if (active) {
              applySession(refreshed.accessToken, refreshed.user);
            }
          } catch {
            if (active) {
              applySession(null, null);
            }
          }
        }
      } catch {
        if (active) {
          setAuthConfig({
            authMode: "local_preview",
            supabaseUrl: null,
            supabaseAnonKey: null,
            googleOAuthEnabled: false,
            emailVerificationRequired: true,
            passwordMinLength: 8,
          });
          applySession(null, null);
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }

    void bootstrapAuth();

    return () => {
      active = false;
      subscription?.unsubscribe();
    };
  }, [applySession, syncUserFromToken]);

  const setSupabaseSessionTokens = useCallback(
    async (nextAccessToken: string, nextRefreshToken: string): Promise<AuthUser | null> => {
      const client = supabaseRef.current;
      if (!client) return null;
      const { data, error } = await client.auth.setSession({
        access_token: nextAccessToken,
        refresh_token: nextRefreshToken,
      });
      if (error || !data.session?.access_token) {
        return null;
      }
      return syncUserFromToken(data.session.access_token);
    },
    [syncUserFromToken]
  );

  // Listen for iframe OAuth popup completion messages from /auth/callback
  useEffect(() => {
    const onMessage = async (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return;
      if (event.data?.type === "MEDRELAY_OAUTH_SESSION" && event.data.accessToken && event.data.refreshToken) {
        await setSupabaseSessionTokens(event.data.accessToken, event.data.refreshToken);
      } else if (event.data?.type === "MEDRELAY_OAUTH_SUCCESS" && supabaseRef.current) {
        const { data } = await supabaseRef.current.auth.getSession();
        if (data.session?.access_token) {
          await syncUserFromToken(data.session.access_token);
        }
      }
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, [setSupabaseSessionTokens, syncUserFromToken]);

  const loginWithEmail = async (email: string, password: string): Promise<AuthUser> => {
    if (authConfig?.authMode === "supabase" && supabaseRef.current) {
      const { data, error } = await supabaseRef.current.auth.signInWithPassword({
        email: email.trim(),
        password,
      });
      if (error) {
        throw new Error(error.message);
      }
      if (!data.session?.access_token) {
        throw new Error("Please verify your email address before signing in.");
      }
      const profile = await syncUserFromToken(data.session.access_token);
      if (!profile) {
        throw new Error("Unable to load user profile from server.");
      }
      return profile;
    }

    const session = await medrelayApi.loginLocal({ email: email.trim(), password });
    applySession(session.accessToken, session.user);
    return session.user;
  };

  const registerWithEmail = async (input: {
    email: string;
    password: string;
    fullName: string;
  }): Promise<RegisterResult> => {
    if (authConfig?.authMode === "supabase" && supabaseRef.current) {
      const { data, error } = await supabaseRef.current.auth.signUp({
        email: input.email.trim(),
        password: input.password,
        options: {
          data: {
            full_name: input.fullName.trim(),
          },
          emailRedirectTo: `${window.location.origin}/auth/callback`,
        },
      });
      if (error) {
        throw new Error(error.message);
      }
      if (data.session?.access_token) {
        const synced = await syncUserFromToken(data.session.access_token);
        if (synced) {
          return { user: synced, verificationRequired: false };
        }
      }
      const nowIso = new Date().toISOString();
      return {
        user: {
          id: data.user?.id ?? "pending",
          email: input.email.trim().toLowerCase(),
          fullName: input.fullName.trim(),
          role: "Viewer",
          assignedFacilityId: null,
          assignedFacilityName: null,
          authProvider: "email",
          emailVerified: false,
          isActive: true,
          createdAt: nowIso,
          lastSignInAt: null,
        },
        verificationRequired: true,
      };
    }

    return medrelayApi.registerLocal({
      email: input.email.trim(),
      password: input.password,
      fullName: input.fullName.trim(),
    });
  };

  const verifyEmailToken = async (token: string): Promise<AuthUser> => {
    return medrelayApi.verifyLocalEmail(token);
  };

  const resendVerificationEmail = async (email: string) => {
    if (authConfig?.authMode === "supabase" && supabaseRef.current) {
      const { error } = await supabaseRef.current.auth.resend({
        type: "signup",
        email: email.trim(),
        options: {
          emailRedirectTo: `${window.location.origin}/auth/callback`,
        },
      });
      if (error) throw new Error(error.message);
      return { previewToken: null };
    }
    return medrelayApi.resendLocalVerification(email.trim());
  };

  const loginWithGoogle = async () => {
    if (authConfig?.authMode !== "supabase" || !supabaseRef.current) {
      throw new Error(
        "Google OAuth requires Supabase Auth configuration (SUPABASE_URL, SUPABASE_ANON_KEY, and an enabled Google provider in Supabase Authentication)."
      );
    }

    const inIframe = window.self !== window.top;
    const redirectTo = `${window.location.origin}/auth/callback`;

    if (inIframe) {
      // AI Studio preview runs inside an iframe; open Google OAuth via popup so accounts.google.com is not blocked by X-Frame-Options
      const { data, error } = await supabaseRef.current.auth.signInWithOAuth({
        provider: "google",
        options: {
          redirectTo,
          skipBrowserRedirect: true,
        },
      });
      if (error || !data?.url) {
        throw new Error(error?.message || "Unable to initiate Google OAuth.");
      }
      const popup = window.open(data.url, "medrelay_google_oauth", "width=520,height=680");
      if (!popup) {
        throw new Error("Popup blocked by browser. Allow popups for this site and try again.");
      }
      return;
    }

    const { error } = await supabaseRef.current.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo },
    });
    if (error) {
      throw new Error(error.message);
    }
  };

  const requestPasswordReset = async (email: string) => {
    if (authConfig?.authMode === "supabase" && supabaseRef.current) {
      const { error } = await supabaseRef.current.auth.resetPasswordForEmail(email.trim(), {
        redirectTo: `${window.location.origin}/reset-password`,
      });
      if (error) throw new Error(error.message);
      return { previewToken: null };
    }
    return medrelayApi.forgotLocalPassword(email.trim());
  };

  const completePasswordReset = async (newPassword: string, token?: string) => {
    if (authConfig?.authMode === "supabase" && supabaseRef.current) {
      const { error } = await supabaseRef.current.auth.updateUser({
        password: newPassword,
      });
      if (error) throw new Error(error.message);
      setPasswordRecoveryMode(false);
      return;
    }
    if (!token) {
      throw new Error("Missing password reset token.");
    }
    await medrelayApi.resetLocalPassword(token, newPassword);
  };

  const logout = async () => {
    if (supabaseRef.current) {
      await supabaseRef.current.auth.signOut().catch(() => undefined);
    }
    await medrelayApi.logoutBackend();
    setPasswordRecoveryMode(false);
    applySession(null, null);
  };

  const refreshUser = async () => {
    if (tokenRef.current) {
      await syncUserFromToken(tokenRef.current);
    }
  };

  const updateOwnProfile = async (fullName: string): Promise<AuthUser> => {
    const updated = await medrelayApi.updateOwnProfile(fullName);
    setUser(updated);
    return updated;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        authConfig,
        isAuthenticated: Boolean(user && accessToken),
        isLoading,
        passwordRecoveryMode,
        loginWithEmail,
        registerWithEmail,
        verifyEmailToken,
        resendVerificationEmail,
        loginWithGoogle,
        requestPasswordReset,
        completePasswordReset,
        logout,
        refreshUser,
        updateOwnProfile,
        setSupabaseSessionTokens,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
