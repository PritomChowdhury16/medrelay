export type UserRole = "Admin" | "Facility Manager" | "Viewer";

export interface AuthUser {
  id: string;
  email: string | null;
  fullName: string;
  role: UserRole;
  assignedFacilityId: string | null;
  assignedFacilityName: string | null;
  authProvider: string;
  emailVerified: boolean;
  isActive: boolean;
  createdAt: string;
  lastSignInAt: string | null;
}

export interface AuthConfig {
  authMode: "supabase" | "local_preview";
  supabaseUrl: string | null;
  supabaseAnonKey: string | null;
  googleOAuthEnabled: boolean;
  emailVerificationRequired: boolean;
  passwordMinLength: number;
}

export interface AuthSessionResult {
  accessToken: string;
  expiresIn: number;
  user: AuthUser;
}

export interface RegisterResult {
  user: AuthUser;
  verificationRequired: boolean;
  previewVerificationToken?: string | null;
}
