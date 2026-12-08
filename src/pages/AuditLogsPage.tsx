import { useMemo, useState } from "react";
import { Download, Search } from "lucide-react";
import { DemoNoticeBanner } from "@/src/components/shared/DemoNoticeBanner";
import { EmptyState } from "@/src/components/shared/EmptyState";
import { Button } from "@/src/components/ui/button";
import { Card, CardContent } from "@/src/components/ui/card";
import { Input, Select } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import { formatTimestamp } from "@/src/utils/formatters";

export function AuditLogsPage() {
  const { auditLogs } = useMedRelayStore();
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("ALL");

  const roles = useMemo(() => {
    return Array.from(new Set(auditLogs.map((l) => l.userRole)));
  }, [auditLogs]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return auditLogs.filter((l) => {
      if (roleFilter !== "ALL" && l.userRole !== roleFilter) return false;
      if (!q) return true;
      return (
        l.action.toLowerCase().includes(q) ||
        l.affectedFacility.toLowerCase().includes(q) ||
        l.relatedMedicine.toLowerCase().includes(q) ||
        l.decisionReason.toLowerCase().includes(q) ||
        l.actorName.toLowerCase().includes(q)
      );
    });
  }, [auditLogs, roleFilter, search]);

  const handleExportCsv = () => {
    const header = [
      "ID",
      "Timestamp",
      "User Role",
      "Actor",
      "Action",
      "Affected Facility",
      "Related Medicine",
      "Previous State",
      "New State",
      "Decision Reason",
    ];
    const rows = filtered.map((l) =>
      [
        l.id,
        l.timestamp,
        l.userRole,
        l.actorName,
        l.action,
        l.affectedFacility,
        l.relatedMedicine,
        l.previousState,
        l.newState,
        l.decisionReason,
      ]
        .map((cell) => `"${String(cell).replace(/"/g, '""')}"`)
        .join(",")
    );
    const csv = [header.join(","), ...rows].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "medrelay-demo-audit-logs.csv";
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <DemoNoticeBanner contextNote="Audit logs record every local demo inventory edit, proposal approval, rejection, and decision review made during your session." />

      <Card>
        <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-2 lg:max-w-2xl">
            <div>
              <label htmlFor="audit-search" className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Search Logs
              </label>
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <Input
                  id="audit-search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search action, facility, medicine, or reason..."
                  className="pl-8"
                />
              </div>
            </div>
            <div>
              <label htmlFor="audit-role" className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
                Filter by User Role
              </label>
              <Select
                id="audit-role"
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value)}
              >
                <option value="ALL">All Roles</option>
                {roles.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <Button variant="outline" onClick={handleExportCsv}>
            <Download className="h-4 w-4" />
            Export Demo CSV
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-0">
          {filtered.length === 0 ? (
            <div className="p-6">
              <EmptyState
                title="No audit events match your search"
                description="Try clearing your search or role filter."
                actionLabel="Reset Filters"
                onAction={() => {
                  setSearch("");
                  setRoleFilter("ALL");
                }}
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50/70 text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-300">
                  <tr>
                    <th className="px-4 py-3 font-medium">Timestamp</th>
                    <th className="px-4 py-3 font-medium">User Role & Actor</th>
                    <th className="px-4 py-3 font-medium">Action</th>
                    <th className="px-4 py-3 font-medium">Affected Facility</th>
                    <th className="px-4 py-3 font-medium">Related Medicine</th>
                    <th className="px-4 py-3 font-medium">State Change</th>
                    <th className="px-4 py-3 font-medium">Decision Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                  {filtered.map((log) => (
                    <tr
                      key={log.id}
                      className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                    >
                      <td className="px-4 py-3 font-mono whitespace-nowrap text-slate-500">
                        {formatTimestamp(log.timestamp)}
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900 dark:text-slate-100">
                          {log.userRole}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {log.actorName}
                        </div>
                      </td>
                      <td className="px-4 py-3 font-semibold text-slate-900 dark:text-slate-100">
                        {log.action}
                      </td>
                      <td className="px-4 py-3 text-slate-700 dark:text-slate-300">
                        {log.affectedFacility}
                      </td>
                      <td className="px-4 py-3 text-slate-700 dark:text-slate-300">
                        {log.relatedMedicine}
                      </td>
                      <td className="px-4 py-3">
                        <span className="text-slate-500">{log.previousState}</span>
                        <span className="mx-1 text-slate-400">→</span>
                        <span className="font-medium text-teal-700 dark:text-teal-400">
                          {log.newState}
                        </span>
                      </td>
                      <td className="max-w-xs px-4 py-3 text-slate-600 dark:text-slate-300">
                        {log.decisionReason}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
