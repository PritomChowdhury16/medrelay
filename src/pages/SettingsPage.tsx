import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Moon, RotateCcw, Shield, Sun, Users } from "lucide-react";
import { DemoNoticeBanner } from "@/src/components/shared/DemoNoticeBanner";
import { Button } from "@/src/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/src/components/ui/card";
import { Input, Select } from "@/src/components/ui/input";
import { useAuth } from "@/src/hooks/useAuth";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import { medrelayApi } from "@/src/lib/apiClient";
import type { AuthUser, UserRole } from "@/src/types/auth";
import { cn } from "@/src/utils/cn";

interface RowDraft {
  role: UserRole;
  assignedFacilityId: string;
  isActive: boolean;
}

export function SettingsPage() {
  const { user, updateOwnProfile } = useAuth();
  const { settings, updateSettings, resetDemoData, facilities, refreshFromBackend } =
    useMedRelayStore();

  const [fullNameInput, setFullNameInput] = useState(user?.fullName ?? settings.profileName);
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileMessage, setProfileMessage] = useState("");
  const [profileError, setProfileError] = useState("");

  const [managedUsers, setManagedUsers] = useState<AuthUser[]>([]);
  const [drafts, setDrafts] = useState<Record<string, RowDraft>>({});
  const [loadingUsers, setLoadingUsers] = useState(false);
  const [savingUserId, setSavingUserId] = useState<string | null>(null);
  const [adminError, setAdminError] = useState("");
  const [adminMessage, setAdminMessage] = useState("");

  useEffect(() => {
    if (user?.fullName) {
      setFullNameInput(user.fullName);
    }
  }, [user?.fullName]);

  const loadAdminUsers = useCallback(async () => {
    if (user?.role !== "Admin") return;
    setLoadingUsers(true);
    setAdminError("");
    try {
      const list = await medrelayApi.adminListUsers();
      setManagedUsers(list);
      const nextDrafts: Record<string, RowDraft> = {};
      for (const u of list) {
        nextDrafts[u.id] = {
          role: u.role,
          assignedFacilityId: u.assignedFacilityId ?? "",
          isActive: u.isActive,
        };
      }
      setDrafts(nextDrafts);
    } catch (err) {
      setAdminError(err instanceof Error ? err.message : "Unable to load users.");
    } finally {
      setLoadingUsers(false);
    }
  }, [user?.role]);

  useEffect(() => {
    void loadAdminUsers();
  }, [loadAdminUsers]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setProfileError("");
    setProfileMessage("");
    if (fullNameInput.trim().length < 2) {
      setProfileError("Display name must be at least 2 characters.");
      return;
    }
    setSavingProfile(true);
    try {
      const updated = await updateOwnProfile(fullNameInput.trim());
      updateSettings({ profileName: updated.fullName });
      setProfileMessage("Account profile updated.");
    } catch (err) {
      setProfileError(err instanceof Error ? err.message : "Unable to update profile.");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSaveUserRole = async (target: AuthUser) => {
    const draft = drafts[target.id];
    if (!draft) return;
    setAdminError("");
    setAdminMessage("");
    setSavingUserId(target.id);
    try {
      const updated = await medrelayApi.adminUpdateUserRole(target.id, {
        role: draft.role,
        assignedFacilityId:
          draft.role === "Facility Manager" && draft.assignedFacilityId
            ? draft.assignedFacilityId
            : null,
        isActive: draft.isActive,
        reason: `Role configured via Settings Admin table (${draft.role}).`,
      });
      setManagedUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      setDrafts((prev) => ({
        ...prev,
        [updated.id]: {
          role: updated.role,
          assignedFacilityId: updated.assignedFacilityId ?? "",
          isActive: updated.isActive,
        },
      }));
      setAdminMessage(`Updated ${updated.email || updated.fullName} to ${updated.role}.`);
      await refreshFromBackend();
    } catch (err) {
      setAdminError(err instanceof Error ? err.message : "Unable to update user role.");
    } finally {
      setSavingUserId(null);
    }
  };

  const ToggleRow = ({
    label,
    description,
    checked,
    onToggle,
  }: {
    label: string;
    description: string;
    checked: boolean;
    onToggle: () => void;
  }) => (
    <div className="flex items-center justify-between gap-4 py-2.5">
      <div>
        <div className="text-sm font-medium text-slate-900 dark:text-slate-100">
          {label}
        </div>
        <div className="text-xs text-slate-500 dark:text-slate-400">
          {description}
        </div>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={onToggle}
        className={cn(
          "rounded-md px-3 py-1.5 text-xs font-semibold transition-colors",
          checked
            ? "bg-teal-600 text-white"
            : "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
        )}
      >
        {checked ? "On" : "Off"}
      </button>
    </div>
  );

  return (
    <div className="space-y-6">
      <DemoNoticeBanner contextNote="Role permissions are enforced server-side via JWT verification and database policies. Only authorized Admins can modify user roles or reset synthetic demo inventory." />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Authenticated Account Profile */}
        <Card>
          <CardHeader>
            <CardTitle>Account Profile &amp; Permissions</CardTitle>
            <CardDescription>
              Authenticated identity and server-assigned access level
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <form onSubmit={handleSaveProfile} className="space-y-4">
              {profileError && (
                <div
                  role="alert"
                  className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-2.5 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
                >
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>{profileError}</span>
                </div>
              )}
              {profileMessage && (
                <div
                  role="status"
                  className="flex items-start gap-2 rounded-md border border-teal-200 bg-teal-50 p-2.5 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200"
                >
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-teal-600 dark:text-teal-400" />
                  <span>{profileMessage}</span>
                </div>
              )}

              <div>
                <label
                  htmlFor="set-name"
                  className="mb-1 block font-medium text-slate-700 dark:text-slate-300"
                >
                  Full Name
                </label>
                <div className="flex gap-2">
                  <Input
                    id="set-name"
                    value={fullNameInput}
                    onChange={(e) => setFullNameInput(e.target.value)}
                  />
                  <Button type="submit" size="sm" disabled={savingProfile}>
                    {savingProfile ? "Saving..." : "Save"}
                  </Button>
                </div>
              </div>
            </form>

            <div className="grid grid-cols-1 gap-3 rounded-md border border-slate-200 bg-slate-50 p-3.5 sm:grid-cols-2 dark:border-slate-800 dark:bg-slate-900">
              <div>
                <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  Signed-In Email
                </div>
                <div className="mt-0.5 font-medium text-slate-900 dark:text-slate-100">
                  {user?.email ?? "Unavailable"}
                </div>
              </div>
              <div>
                <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  Server-Assigned Role
                </div>
                <div className="mt-0.5 flex items-center gap-1.5 font-semibold text-teal-700 dark:text-teal-400">
                  <Shield className="h-3.5 w-3.5" />
                  <span>{user?.role ?? "Viewer"}</span>
                </div>
              </div>
              <div>
                <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  Assigned Facility Scope
                </div>
                <div className="mt-0.5 text-slate-800 dark:text-slate-200">
                  {user?.assignedFacilityName ??
                    (user?.role === "Admin" ? "All Facilities (Network)" : "Read-Only Network View")}
                </div>
              </div>
              <div>
                <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  Verification &amp; Provider
                </div>
                <div className="mt-0.5 text-slate-800 dark:text-slate-200">
                  {user?.emailVerified ? "Verified" : "Pending"} · {user?.authProvider ?? "email"}
                </div>
              </div>
            </div>

            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Your operational role cannot be self-elevated. Only an authorized Admin can promote or reassign roles.
            </p>
          </CardContent>
        </Card>

        {/* Risk Threshold Display Settings */}
        <Card>
          <CardHeader>
            <CardTitle>Risk Threshold Display Settings</CardTitle>
            <CardDescription>
              Dynamically adjusts Critical, Low Stock, and Expiry badges across all pages
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div>
              <label htmlFor="set-crit" className="mb-1 block font-medium text-slate-700 dark:text-slate-300">
                Critical Stockout Threshold (Days of Stock &le;)
              </label>
              <Input
                id="set-crit"
                type="number"
                min={1}
                max={30}
                value={settings.criticalThresholdDays}
                onChange={(e) =>
                  updateSettings({
                    criticalThresholdDays: Math.max(1, Number(e.target.value) || 7),
                  })
                }
              />
            </div>
            <div>
              <label htmlFor="set-low" className="mb-1 block font-medium text-slate-700 dark:text-slate-300">
                Low Stock Threshold (Days of Stock &le;)
              </label>
              <Input
                id="set-low"
                type="number"
                min={2}
                max={60}
                value={settings.lowStockThresholdDays}
                onChange={(e) =>
                  updateSettings({
                    lowStockThresholdDays: Math.max(2, Number(e.target.value) || 14),
                  })
                }
              />
            </div>
            <div>
              <label htmlFor="set-exp" className="mb-1 block font-medium text-slate-700 dark:text-slate-300">
                Expiring Soon Alert Window (Days &le;)
              </label>
              <Input
                id="set-exp"
                type="number"
                min={7}
                max={90}
                value={settings.expiryAlertDays}
                onChange={(e) =>
                  updateSettings({
                    expiryAlertDays: Math.max(7, Number(e.target.value) || 30),
                  })
                }
              />
            </div>
          </CardContent>
        </Card>

        {/* Notification & Dashboard Preferences */}
        <Card>
          <CardHeader>
            <CardTitle>Notification &amp; Dashboard Preferences</CardTitle>
            <CardDescription>
              Control alert visibility and table density
            </CardDescription>
          </CardHeader>
          <CardContent className="divide-y divide-slate-100 dark:divide-slate-800">
            <ToggleRow
              label="Critical Stockout Alerts"
              description="Highlight facilities falling below critical coverage days"
              checked={settings.notifyStockoutAlerts}
              onToggle={() =>
                updateSettings({
                  notifyStockoutAlerts: !settings.notifyStockoutAlerts,
                })
              }
            />
            <ToggleRow
              label="FEFO Expiry Alerts"
              description="Notify when active batches approach expiry threshold"
              checked={settings.notifyExpiryAlerts}
              onToggle={() =>
                updateSettings({
                  notifyExpiryAlerts: !settings.notifyExpiryAlerts,
                })
              }
            />
            <ToggleRow
              label="Redistribution Proposal Alerts"
              description="Notify when new surplus-shortage matches require review"
              checked={settings.notifyProposals}
              onToggle={() =>
                updateSettings({ notifyProposals: !settings.notifyProposals })
              }
            />
            <ToggleRow
              label="Compact Inventory Table Density"
              description="Reduce vertical padding inside Inventory Explorer rows"
              checked={settings.compactTables}
              onToggle={() =>
                updateSettings({ compactTables: !settings.compactTables })
              }
            />
            <ToggleRow
              label="Show Synthetic Data Disclosures"
              description="Display top-of-page synthetic dataset reminder banners"
              checked={settings.showSyntheticBadges}
              onToggle={() =>
                updateSettings({
                  showSyntheticBadges: !settings.showSyntheticBadges,
                })
              }
            />
          </CardContent>
        </Card>

        {/* Theme & Application Information */}
        <Card>
          <CardHeader>
            <CardTitle>Theme &amp; Application Information</CardTitle>
            <CardDescription>
              Interface appearance and prototype reset controls
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5 text-xs">
            <div className="flex items-center justify-between">
              <div>
                <div className="text-sm font-medium text-slate-900 dark:text-slate-100">
                  Theme Preference
                </div>
                <div className="text-slate-500">
                  Switch between light operations canvas and dark command view
                </div>
              </div>
              <div className="inline-flex rounded-md border border-slate-200 bg-slate-100 p-0.5 dark:border-slate-700 dark:bg-slate-800">
                <button
                  type="button"
                  onClick={() => updateSettings({ theme: "light" })}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded px-3 py-1.5 font-medium",
                    settings.theme === "light"
                      ? "bg-white text-[#0B1F3A] shadow-xs"
                      : "text-slate-500"
                  )}
                >
                  <Sun className="h-3.5 w-3.5" />
                  Light
                </button>
                <button
                  type="button"
                  onClick={() => updateSettings({ theme: "dark" })}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded px-3 py-1.5 font-medium",
                    settings.theme === "dark"
                      ? "bg-slate-900 text-white shadow-xs"
                      : "text-slate-500"
                  )}
                >
                  <Moon className="h-3.5 w-3.5" />
                  Dark
                </button>
              </div>
            </div>

            <div className="space-y-1.5 rounded-md border border-slate-200 bg-slate-50 p-3.5 dark:border-slate-800 dark:bg-slate-900">
              <div className="font-semibold text-slate-900 dark:text-slate-100">
                MedRelay AI — Predictive Supply Intelligence
              </div>
              <div className="text-slate-600 dark:text-slate-400">
                Tagline: Predict Shortages. Prevent Waste. Save Lives.
              </div>
              <div className="text-slate-600 dark:text-slate-400">
                Scope: Simulated healthcare supply-chain decision intelligence using synthetic operational data. Not clinically validated.
              </div>
            </div>

            <div className="flex items-center justify-between border-t border-slate-100 pt-4 dark:border-slate-800">
              <span className="text-slate-500">
                {user?.role === "Admin"
                  ? "Restore initial Medicine X & 10-facility dataset"
                  : "Dataset reset restricted to Admin role"}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={user?.role !== "Admin"}
                onClick={resetDemoData}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset Demo Data
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Admin-Only Role & Access Management */}
      {user?.role === "Admin" && (
        <Card>
          <CardHeader className="flex flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Users className="h-4 w-4 text-teal-600" />
                Admin User &amp; Role Management
              </CardTitle>
              <CardDescription>
                Promote Viewer accounts, assign Facility Manager facility scope, or deactivate accounts
              </CardDescription>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={loadingUsers}
              onClick={() => void loadAdminUsers()}
            >
              {loadingUsers ? "Refreshing..." : "Refresh Users"}
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            {adminError && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-xs text-red-800 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{adminError}</span>
              </div>
            )}
            {adminMessage && (
              <div
                role="status"
                className="flex items-start gap-2 rounded-md border border-teal-200 bg-teal-50 p-3 text-xs text-teal-900 dark:border-teal-900/60 dark:bg-teal-950/30 dark:text-teal-200"
              >
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-600 dark:text-teal-400" />
                <span>{adminMessage}</span>
              </div>
            )}

            <div className="overflow-x-auto rounded-md border border-slate-200 dark:border-slate-800">
              <table className="w-full min-w-[780px] border-collapse text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 dark:bg-slate-900 dark:text-slate-400">
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="px-3 py-2.5 font-semibold">User</th>
                    <th className="px-3 py-2.5 font-semibold">Auth</th>
                    <th className="px-3 py-2.5 font-semibold">Role</th>
                    <th className="px-3 py-2.5 font-semibold">Facility Scope</th>
                    <th className="px-3 py-2.5 font-semibold">Status</th>
                    <th className="px-3 py-2.5 text-right font-semibold">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {managedUsers.map((u) => {
                    const draft = drafts[u.id] ?? {
                      role: u.role,
                      assignedFacilityId: u.assignedFacilityId ?? "",
                      isActive: u.isActive,
                    };
                    const isSelf = u.id === user.id;
                    return (
                      <tr key={u.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                        <td className="px-3 py-2.5">
                          <div className="font-medium text-slate-900 dark:text-slate-100">
                            {u.fullName}
                            {isSelf && (
                              <span className="ml-1.5 text-[11px] font-normal text-teal-700 dark:text-teal-400">
                                (You)
                              </span>
                            )}
                          </div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400">
                            {u.email || "No email"}
                          </div>
                        </td>
                        <td className="px-3 py-2.5 text-[11px] text-slate-600 dark:text-slate-400">
                          <div>{u.authProvider}</div>
                          <div>{u.emailVerified ? "Verified" : "Unverified"}</div>
                        </td>
                        <td className="px-3 py-2.5">
                          <Select
                            aria-label={`Role for ${u.email || u.fullName}`}
                            value={draft.role}
                            onChange={(e) => {
                              const nextRole = e.target.value as UserRole;
                              setDrafts((prev) => ({
                                ...prev,
                                [u.id]: {
                                  ...draft,
                                  role: nextRole,
                                  assignedFacilityId:
                                    nextRole === "Facility Manager"
                                      ? draft.assignedFacilityId || (facilities[0]?.id ?? "")
                                      : "",
                                },
                              }));
                            }}
                            className="h-8 min-w-[140px] text-xs"
                          >
                            <option value="Viewer">Viewer</option>
                            <option value="Facility Manager">Facility Manager</option>
                            <option value="Admin">Admin</option>
                          </Select>
                        </td>
                        <td className="px-3 py-2.5">
                          <Select
                            aria-label={`Facility for ${u.email || u.fullName}`}
                            disabled={draft.role !== "Facility Manager"}
                            value={draft.role === "Facility Manager" ? draft.assignedFacilityId : ""}
                            onChange={(e) =>
                              setDrafts((prev) => ({
                                ...prev,
                                [u.id]: {
                                  ...draft,
                                  assignedFacilityId: e.target.value,
                                },
                              }))
                            }
                            className="h-8 min-w-[165px] text-xs"
                          >
                            <option value="">All / Unscoped</option>
                            {facilities.map((fac) => (
                              <option key={fac.id} value={fac.id}>
                                {fac.shortName} ({fac.id})
                              </option>
                            ))}
                          </Select>
                        </td>
                        <td className="px-3 py-2.5">
                          <button
                            type="button"
                            disabled={isSelf}
                            onClick={() =>
                              setDrafts((prev) => ({
                                ...prev,
                                [u.id]: { ...draft, isActive: !draft.isActive },
                              }))
                            }
                            className={cn(
                              "rounded px-2.5 py-1 text-[11px] font-semibold",
                              draft.isActive
                                ? "bg-teal-50 text-teal-800 dark:bg-teal-950/40 dark:text-teal-300"
                                : "bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400",
                              isSelf && "cursor-not-allowed opacity-60"
                            )}
                          >
                            {draft.isActive ? "Active" : "Disabled"}
                          </button>
                        </td>
                        <td className="px-3 py-2.5 text-right">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={savingUserId === u.id}
                            onClick={() => void handleSaveUserRole(u)}
                          >
                            {savingUserId === u.id ? "Saving..." : "Apply"}
                          </Button>
                        </td>
                      </tr>
                    );
                  })}
                  {managedUsers.length === 0 && !loadingUsers && (
                    <tr>
                      <td colSpan={6} className="px-3 py-6 text-center text-slate-500">
                        No user profiles found.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
