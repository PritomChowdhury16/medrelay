import type {
  AppNotification,
  AuditLogEntry,
  DecisionRecommendation,
  Facility,
  InventoryBatch,
  Medicine,
  ProcurementPlanItem,
  ProposalStatus,
  RedistributionProposal,
  SupplierOption,
} from "@/src/types";
import type {
  AuthConfig,
  AuthSessionResult,
  AuthUser,
  RegisterResult,
  UserRole,
} from "@/src/types/auth";
import type { SimulationInput, SimulationResult } from "@/src/utils/calculations";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

interface ApiEnvelope<T> {
  success: boolean;
  data: T;
  message?: string;
}

interface PaginatedEnvelope<T> {
  success: boolean;
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface BackendDashboardSummary {
  total_facilities: number;
  total_medicines: number;
  total_batches: number;
  total_available_stock: number;
  medicines_at_high_stockout_risk: number;
  medicines_nearing_expiry: number;
  available_surplus_units: number;
  pending_redistribution_proposals: number;
  pending_procurement_recommendations: number;
}

export class ApiHttpError extends Error {
  status: number;
  errorCode?: string;

  constructor(message: string, status: number, errorCode?: string) {
    super(message);
    this.name = "ApiHttpError";
    this.status = status;
    this.errorCode = errorCode;
  }
}

// In-memory access token provider (never reads/writes tokens in localStorage/sessionStorage)
let accessTokenGetter: () => string | null = () => null;
let unauthorizedHandler: (() => void) | null = null;

export function setAccessTokenProvider(getter: () => string | null) {
  accessTokenGetter = getter;
}

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler;
}

async function requestJson<T>(
  path: string,
  init?: RequestInit,
  options?: { skipAuth?: boolean; overrideToken?: string }
): Promise<T> {
  const token = options?.skipAuth ? null : options?.overrideToken ?? accessTokenGetter();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    credentials: init?.credentials ?? "include",
    headers,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    let errorCode: string | undefined;
    try {
      const errBody = await res.json();
      detail = errBody.message || errBody.detail || detail;
      errorCode = errBody.error_code;
    } catch {
      // ignore parse failure
    }
    if (res.status === 401 && !options?.skipAuth && unauthorizedHandler) {
      unauthorizedHandler();
    }
    throw new ApiHttpError(detail, res.status, errorCode);
  }
  return (await res.json()) as T;
}

/* eslint-disable @typescript-eslint/no-explicit-any */
function mapUserProfile(raw: any): AuthUser {
  return {
    id: raw.id,
    email: raw.email ?? null,
    fullName: raw.full_name,
    role: raw.role as UserRole,
    assignedFacilityId: raw.assigned_facility_id ?? null,
    assignedFacilityName: raw.assigned_facility_name ?? null,
    authProvider: raw.auth_provider ?? "email",
    emailVerified: Boolean(raw.email_verified),
    isActive: Boolean(raw.is_active ?? true),
    createdAt: raw.created_at,
    lastSignInAt: raw.last_sign_in_at ?? null,
  };
}

function mapFacility(raw: any): Facility {
  return {
    id: raw.id,
    name: raw.name,
    shortName: raw.short_name,
    type: raw.type,
    region: raw.region,
    address: raw.address,
    latitude: raw.latitude,
    longitude: raw.longitude,
    bedCapacity: raw.bed_capacity,
    coldChainCapable: raw.cold_chain_capable,
    contactRole: raw.contact_role,
  };
}

function mapMedicine(raw: any): Medicine {
  return {
    id: raw.id,
    name: raw.name,
    genericCode: raw.generic_code,
    category: raw.category,
    unit: raw.unit,
    storageRequirement: raw.storage_requirement,
    defaultLeadTimeDays: raw.default_lead_time_days,
    safetyStockDays: raw.safety_stock_days,
    unitReferenceCost: raw.unit_reference_cost,
    criticality: raw.criticality,
  };
}

function mapBatch(raw: any): InventoryBatch {
  return {
    id: raw.id,
    medicineId: raw.medicine_id,
    facilityId: raw.facility_id,
    batchNumber: raw.batch_number,
    quantity: raw.available_quantity,
    averageDailyConsumption: raw.average_daily_consumption,
    safetyStockUnits: raw.minimum_safety_stock,
    leadTimeDays: raw.lead_time_days,
    expiryDate: raw.expiry_date,
    receivedDate: raw.received_date,
    recentConsumptionHistory: raw.recent_consumption_history ?? [],
    movements: (raw.movements ?? []).map((m: any) => ({
      id: m.id,
      date: m.date,
      type: m.type,
      quantityDelta: m.quantity_delta,
      note: m.note,
    })),
  };
}

function mapProposalStatus(status: string): ProposalStatus {
  if (status === "Pending Approval") return "Pending";
  if (status === "Completed") return "Completed";
  if (status === "Approved" || status === "Rejected" || status === "Review Requested") {
    return status;
  }
  return "Pending";
}

function mapProposal(raw: any): RedistributionProposal {
  return {
    id: raw.id,
    medicineId: raw.medicine_id,
    batchId: raw.batch_id,
    batchNumber: raw.batch_number,
    batchExpiryDate: raw.expiry_date,
    sourceFacilityId: raw.source_facility_id,
    destinationFacilityId: raw.destination_facility_id,
    proposedQuantity: raw.proposed_quantity,
    sourceAvailableQty: raw.source_stock_before,
    sourceSafetyStock: raw.source_safety_stock,
    destinationCurrentQty: raw.destination_stock_before,
    destinationDailyDemand: raw.destination_daily_demand,
    estimatedTravelHours: raw.estimated_travel_hours,
    distanceKm: raw.distance_km,
    status: mapProposalStatus(raw.status),
    priority: raw.priority,
    selectionReason: raw.reason_for_recommendation,
    feasibilityReason: raw.expected_benefit,
    constraintsChecked: raw.safety_validation?.checks ?? [],
    verificationConditions: raw.safety_validation?.verification_conditions ?? [],
    createdAt: raw.created_at,
    alternatives: (raw.alternatives ?? []).map((a: any) => ({
      facilityId: a.facility_id,
      availableQty: a.available_quantity,
      distanceKm: a.distance_km,
      travelHours: a.travel_hours,
      note: a.note,
    })),
  };
}

function mapSupplier(raw: any): SupplierOption {
  return {
    id: raw.id,
    name: raw.name,
    region: raw.region,
    leadTimeDays: raw.lead_time_days,
    reliabilityScorePct: raw.reliability_score_pct,
    minOrderUnits: raw.min_order_units,
    coldChainCertified: raw.cold_chain_certified,
    contractTier: raw.contract_tier,
  };
}

function mapProcurement(raw: any): ProcurementPlanItem {
  return {
    id: raw.id,
    medicineId: raw.medicine_id,
    facilityId: raw.facility_id,
    currentStock: raw.current_usable_stock,
    safetyStock: raw.safety_stock,
    forecasted30DayDemand: raw.forecasted_30d_demand,
    leadTimeDays: raw.lead_time_days,
    suggestedQuantity: raw.required_quantity,
    priority: raw.urgency === "Medium" ? "Moderate" : raw.urgency,
    selectedSupplierId: raw.selected_supplier_id,
    status: raw.status,
    rationale: raw.reason,
  };
}

function mapDecision(raw: any): DecisionRecommendation {
  return {
    id: raw.id,
    title: raw.title,
    category: raw.category,
    medicineId: raw.medicine_id,
    sourceFacilityId: raw.source_facility_id ?? undefined,
    destinationFacilityId: raw.destination_facility_id,
    proposedAction: raw.proposed_action,
    riskLevel: raw.risk_level === "Medium" ? "Moderate" : raw.risk_level,
    evidenceStatus: "High Confidence (Demo)",
    evidencePoints: raw.evidence_points ?? [],
    constraintsChecked: raw.constraints_checked ?? [],
    expectedOperationalImpact: raw.expected_operational_impact,
    requiredApprovalRole: raw.required_approval_role,
    calculationSummary: raw.calculation_summary,
    status: mapProposalStatus(raw.status),
    createdAt: raw.created_at,
  };
}

function mapAuditLog(raw: any): AuditLogEntry {
  return {
    id: raw.id,
    timestamp: raw.timestamp,
    userRole: raw.user_role,
    actorName: raw.actor_name,
    action: raw.action,
    affectedFacility: raw.affected_facility,
    relatedMedicine: raw.related_medicine,
    previousState: raw.previous_state,
    newState: raw.new_state,
    decisionReason: raw.decision_reason,
  };
}

function mapNotification(raw: any): AppNotification {
  return {
    id: raw.id,
    title: raw.title,
    description: raw.description,
    severity: raw.severity === "Medium" ? "Moderate" : raw.severity,
    timestamp: raw.timestamp,
    read: raw.read,
    targetRoute: raw.target_route,
  };
}
/* eslint-enable @typescript-eslint/no-explicit-any */

export const medrelayApi = {
  async healthCheck(): Promise<boolean> {
    try {
      await requestJson("/api/v1/health", undefined, { skipAuth: true });
      return true;
    } catch {
      return false;
    }
  },

  async fetchAuthConfig(): Promise<AuthConfig> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const res = await requestJson<ApiEnvelope<any>>("/api/v1/auth/config", undefined, { skipAuth: true });
    const d = res.data;
    return {
      authMode: d.auth_mode,
      supabaseUrl: d.supabase_url ?? null,
      supabaseAnonKey: d.supabase_anon_key ?? null,
      googleOAuthEnabled: Boolean(d.google_oauth_enabled),
      emailVerificationRequired: Boolean(d.email_verification_required ?? true),
      passwordMinLength: Number(d.password_min_length ?? 8),
    };
  },

  async registerLocal(input: {
    email: string;
    password: string;
    fullName: string;
  }): Promise<RegisterResult> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const res = await requestJson<ApiEnvelope<any>>(
      "/api/v1/auth/register",
      {
        method: "POST",
        body: JSON.stringify({
          email: input.email,
          password: input.password,
          full_name: input.fullName,
        }),
      },
      { skipAuth: true }
    );
    return {
      user: mapUserProfile(res.data.user),
      verificationRequired: Boolean(res.data.verification_required),
      previewVerificationToken: res.data.preview_verification_token ?? null,
    };
  },

  async verifyLocalEmail(token: string): Promise<AuthUser> {
    const res = await requestJson<ApiEnvelope<unknown>>(
      "/api/v1/auth/verify-email",
      {
        method: "POST",
        body: JSON.stringify({ token }),
      },
      { skipAuth: true }
    );
    return mapUserProfile(res.data);
  },

  async resendLocalVerification(email: string): Promise<{ previewToken: string | null }> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const res = await requestJson<ApiEnvelope<any>>(
      "/api/v1/auth/resend-verification",
      {
        method: "POST",
        body: JSON.stringify({ email }),
      },
      { skipAuth: true }
    );
    return { previewToken: res.data.preview_token ?? null };
  },

  async loginLocal(input: { email: string; password: string }): Promise<AuthSessionResult> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const res = await requestJson<ApiEnvelope<any>>(
      "/api/v1/auth/login",
      {
        method: "POST",
        body: JSON.stringify(input),
      },
      { skipAuth: true }
    );
    return {
      accessToken: res.data.access_token,
      expiresIn: res.data.expires_in,
      user: mapUserProfile(res.data.user),
    };
  },

  async refreshLocalSession(): Promise<AuthSessionResult> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const res = await requestJson<ApiEnvelope<any>>(
      "/api/v1/auth/refresh",
      { method: "POST" },
      { skipAuth: true }
    );
    return {
      accessToken: res.data.access_token,
      expiresIn: res.data.expires_in,
      user: mapUserProfile(res.data.user),
    };
  },

  async forgotLocalPassword(email: string): Promise<{ previewToken: string | null }> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const res = await requestJson<ApiEnvelope<any>>(
      "/api/v1/auth/forgot-password",
      {
        method: "POST",
        body: JSON.stringify({ email }),
      },
      { skipAuth: true }
    );
    return { previewToken: res.data.preview_token ?? null };
  },

  async resetLocalPassword(token: string, newPassword: string): Promise<AuthUser> {
    const res = await requestJson<ApiEnvelope<unknown>>(
      "/api/v1/auth/reset-password",
      {
        method: "POST",
        body: JSON.stringify({ token, new_password: newPassword }),
      },
      { skipAuth: true }
    );
    return mapUserProfile(res.data);
  },

  async logoutBackend(): Promise<void> {
    await requestJson("/api/v1/auth/logout", { method: "POST" }, { skipAuth: true }).catch(() => undefined);
  },

  async fetchMe(overrideToken?: string): Promise<AuthUser> {
    const res = await requestJson<ApiEnvelope<unknown>>("/api/v1/auth/me", undefined, {
      overrideToken,
    });
    return mapUserProfile(res.data);
  },

  async updateOwnProfile(fullName: string): Promise<AuthUser> {
    const res = await requestJson<ApiEnvelope<unknown>>("/api/v1/auth/profile", {
      method: "PATCH",
      body: JSON.stringify({ full_name: fullName }),
    });
    return mapUserProfile(res.data);
  },

  async adminListUsers(): Promise<AuthUser[]> {
    const res = await requestJson<ApiEnvelope<unknown[]>>("/api/v1/admin/users");
    return res.data.map(mapUserProfile);
  },

  async adminUpdateUserRole(
    userId: string,
    payload: {
      role: UserRole;
      assignedFacilityId?: string | null;
      isActive?: boolean;
      reason?: string;
    }
  ): Promise<AuthUser> {
    const res = await requestJson<ApiEnvelope<unknown>>(`/api/v1/admin/users/${userId}/role`, {
      method: "PATCH",
      body: JSON.stringify({
        role: payload.role,
        assigned_facility_id: payload.assignedFacilityId ?? null,
        is_active: payload.isActive,
        reason: payload.reason,
      }),
    });
    return mapUserProfile(res.data);
  },

  async fetchBootstrapState() {
    const [
      summaryRes,
      facRes,
      medRes,
      invFirstPage,
      propRes,
      procRes,
      supRes,
      decRes,
      auditRes,
      notifRes,
    ] = await Promise.all([
      requestJson<ApiEnvelope<BackendDashboardSummary>>("/api/v1/dashboard/summary"),
      requestJson<ApiEnvelope<unknown[]>>("/api/v1/facilities"),
      requestJson<ApiEnvelope<unknown[]>>("/api/v1/medicines"),
      requestJson<PaginatedEnvelope<unknown>>("/api/v1/inventory?page=1&page_size=1000&sort_by=days_of_stock&sort_asc=true"),
      requestJson<ApiEnvelope<unknown[]>>("/api/v1/redistribution/recommendations"),
      requestJson<ApiEnvelope<unknown[]>>("/api/v1/procurement/recommendations"),
      requestJson<ApiEnvelope<unknown[]>>("/api/v1/procurement/suppliers"),
      requestJson<ApiEnvelope<unknown[]>>("/api/v1/decisions"),
      requestJson<ApiEnvelope<unknown[]>>("/api/v1/audit/logs?limit=150"),
      requestJson<ApiEnvelope<unknown[]>>("/api/v1/notifications"),
    ]);

    const allInventoryItems = [...invFirstPage.items];
    if (invFirstPage.total_pages > 1) {
      const remainingPages = await Promise.all(
        Array.from({ length: invFirstPage.total_pages - 1 }, (_, idx) =>
          requestJson<PaginatedEnvelope<unknown>>(
            `/api/v1/inventory?page=${idx + 2}&page_size=1000&sort_by=days_of_stock&sort_asc=true`
          )
        )
      );
      for (const pageRes of remainingPages) {
        allInventoryItems.push(...pageRes.items);
      }
    }

    return {
      summary: summaryRes.data,
      facilities: facRes.data.map(mapFacility),
      medicines: medRes.data.map(mapMedicine),
      batches: allInventoryItems.map(mapBatch),
      proposals: propRes.data.map(mapProposal),
      procurementPlans: procRes.data.map(mapProcurement),
      suppliers: supRes.data.map(mapSupplier),
      decisions: decRes.data.map(mapDecision),
      auditLogs: auditRes.data.map(mapAuditLog),
      notifications: notifRes.data.map(mapNotification),
    };
  },

  async createBatch(input: {
    medicineId: string;
    facilityId: string;
    batchNumber: string;
    quantity: number;
    averageDailyConsumption: number;
    safetyStockUnits: number;
    leadTimeDays: number;
    expiryDate: string;
  }): Promise<InventoryBatch> {
    const res = await requestJson<ApiEnvelope<unknown>>("/api/v1/inventory", {
      method: "POST",
      body: JSON.stringify({
        medicine_id: input.medicineId,
        facility_id: input.facilityId,
        batch_number: input.batchNumber,
        available_quantity: input.quantity,
        expiry_date: input.expiryDate,
        minimum_safety_stock: input.safetyStockUnits,
        average_daily_consumption: input.averageDailyConsumption,
        lead_time_days: input.leadTimeDays,
      }),
    });
    return mapBatch(res.data);
  },

  async updateBatch(
    batchId: string,
    updates: Partial<{
      quantity: number;
      averageDailyConsumption: number;
      safetyStockUnits: number;
      leadTimeDays: number;
      expiryDate: string;
    }>
  ): Promise<InventoryBatch> {
    const res = await requestJson<ApiEnvelope<unknown>>(`/api/v1/inventory/${batchId}`, {
      method: "PATCH",
      body: JSON.stringify({
        available_quantity: updates.quantity,
        average_daily_consumption: updates.averageDailyConsumption,
        minimum_safety_stock: updates.safetyStockUnits,
        lead_time_days: updates.leadTimeDays,
        expiry_date: updates.expiryDate,
      }),
    });
    return mapBatch(res.data);
  },

  async deleteBatch(batchId: string): Promise<void> {
    await requestJson(`/api/v1/inventory/${batchId}`, { method: "DELETE" });
  },

  async createProposal(params: {
    medicineId: string;
    batchId: string;
    sourceFacilityId: string;
    destinationFacilityId: string;
    quantity: number;
  }): Promise<RedistributionProposal> {
    const res = await requestJson<ApiEnvelope<unknown>>("/api/v1/redistribution/recommendations", {
      method: "POST",
      body: JSON.stringify({
        medicine_id: params.medicineId,
        batch_id: params.batchId,
        source_facility_id: params.sourceFacilityId,
        destination_facility_id: params.destinationFacilityId,
        proposed_quantity: params.quantity,
      }),
    });
    return mapProposal(res.data);
  },

  async approveProposal(proposalId: string, reason?: string): Promise<RedistributionProposal> {
    const res = await requestJson<ApiEnvelope<unknown>>(
      `/api/v1/redistribution/${proposalId}/approve`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      }
    );
    return mapProposal(res.data);
  },

  async completeProposal(proposalId: string, reason?: string): Promise<RedistributionProposal> {
    const res = await requestJson<ApiEnvelope<unknown>>(
      `/api/v1/redistribution/${proposalId}/complete`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      }
    );
    return mapProposal(res.data);
  },

  async rejectProposal(proposalId: string, reason?: string): Promise<RedistributionProposal> {
    const res = await requestJson<ApiEnvelope<unknown>>(
      `/api/v1/redistribution/${proposalId}/reject`,
      {
        method: "POST",
        body: JSON.stringify({ reason }),
      }
    );
    return mapProposal(res.data);
  },

  async actOnDecision(decisionId: string, status: ProposalStatus, reason?: string): Promise<DecisionRecommendation> {
    const res = await requestJson<ApiEnvelope<unknown>>(`/api/v1/decisions/${decisionId}/action`, {
      method: "POST",
      body: JSON.stringify({ status, reason }),
    });
    return mapDecision(res.data);
  },

  async updateProcurement(
    planId: string,
    updates: { selectedSupplierId?: string; requiredQuantity?: number; status?: string }
  ): Promise<ProcurementPlanItem> {
    const res = await requestJson<ApiEnvelope<unknown>>(
      `/api/v1/procurement/recommendations/${planId}`,
      {
        method: "PATCH",
        body: JSON.stringify({
          selected_supplier_id: updates.selectedSupplierId,
          required_quantity: updates.requiredQuantity,
          status: updates.status,
        }),
      }
    );
    return mapProcurement(res.data);
  },

  async runSimulation(input: SimulationInput): Promise<SimulationResult> {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const res = await requestJson<ApiEnvelope<any>>("/api/v1/simulator/run", {
      method: "POST",
      body: JSON.stringify({
        medicine_id: input.medicineId,
        facility_id: input.facilityId,
        demand_increase_pct: input.demandIncreasePct,
        supplier_delay_days: input.supplierDelayDays,
        consumption_multiplier: input.consumptionMultiplier,
        starting_inventory_override: input.startingInventoryOverride,
        redistribution_enabled: input.redistributionEnabled,
      }),
    });
    const d = res.data;
    return {
      baselineDaysOfStock: d.baseline_days_of_stock,
      simulatedDaysWithoutIntervention: d.simulated_days_without_intervention,
      simulatedDaysWithIntervention: d.simulated_days_with_intervention,
      projectedStockDay14Without: d.projected_stock_day14_without,
      projectedStockDay14With: d.projected_stock_day14_with,
      shortageRiskWithout: d.shortage_risk_without === "Medium" ? "Moderate" : d.shortage_risk_without,
      shortageRiskWith: d.shortage_risk_with === "Medium" ? "Moderate" : d.shortage_risk_with,
      recommendedTransferUnits: d.recommended_transfer_units,
      recommendedProcurementUnits: d.recommended_procurement_units,
      redistributionFeasibility: d.redistribution_feasibility,
      procurementImplication: d.procurement_implication,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      timeline: (d.timeline ?? []).map((pt: any) => ({
        day: pt.day,
        withoutIntervention: pt.without_intervention,
        withIntervention: pt.with_intervention,
        safetyStock: pt.safety_stock,
      })),
    };
  },

  async markNotificationRead(id: string): Promise<void> {
    await requestJson(`/api/v1/notifications/${id}/read`, { method: "POST" });
  },

  async markAllNotificationsRead(): Promise<void> {
    await requestJson("/api/v1/notifications/read-all", { method: "POST" });
  },

  async resetDemo(): Promise<void> {
    await requestJson("/api/v1/demo/reset", { method: "POST" });
  },
};
