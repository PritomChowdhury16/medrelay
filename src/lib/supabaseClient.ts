import { createClient, type SupabaseClient } from "@supabase/supabase-js";

let cachedClient: SupabaseClient | null = null;
let cachedKey = "";

export function getSupabaseClient(
  supabaseUrl?: string | null,
  supabaseAnonKey?: string | null
): SupabaseClient | null {
  const envUrl = (import.meta.env.VITE_SUPABASE_URL as string | undefined)?.trim();
  const envAnon = (import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined)?.trim();

  const resolvedUrl = (supabaseUrl || envUrl || "").trim();
  const resolvedAnon = (supabaseAnonKey || envAnon || "").trim();

  if (!resolvedUrl || !resolvedAnon) {
    return null;
  }

  const cacheSignature = `${resolvedUrl}::${resolvedAnon}`;
  if (cachedClient && cachedKey === cacheSignature) {
    return cachedClient;
  }

  cachedClient = createClient(resolvedUrl, resolvedAnon, {
    auth: {
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: true,
      flowType: "pkce",
    },
  });
  cachedKey = cacheSignature;
  return cachedClient;
}
