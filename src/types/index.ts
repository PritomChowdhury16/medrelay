export type StockStatus = "Critical" | "Low Stock" | "Healthy" | "Surplus";
export type ExpiryStatus = "Expired" | "Expiring Soon" | "Watch" | "Normal";
export type RiskLevel = "Critical" | "High" | "Moderate" | "Low";
export type ProposalStatus = "Pending" | "Approved" | "Rejected" | "Completed" | "Review Requested";
export type FacilityType = "Regional Medical Center" | "District Hospital" | "Community Clinic" | "Central Pharmacy Hub";

export interface Facility {
  id: string;
  name: string;
  shortName: string;
  type: FacilityType;
  region: string;
  address: string;
  latitude: number;
  longitude: number;
  bedCapacity: number;
  coldChainCapable: boolean;
  contactRole: string;
}

export interface Medicine {
  id: string;
  name: string;
  genericCode: string;
  category:
    | "Antibiotics"
    | "Cardiovascular"
    | "Endocrinology"
    | "Respiratory"
    | "Analgesics"
    | "Emergency & Critical Care"
    | "Vaccines & Biologics"
    | "IV Fluids & Electrolytes";
  unit: string;
  storageRequirement: "Ambient (15–25°C)" | "Cold Chain (2–8°C)" | "Controlled";
  defaultLeadTimeDays: number;
  safetyStockDays: number;
  unitReferenceCost: number;
  criticality: "Essential" | "High Priority" | "Standard";
}

export interface StockMovement {
  id: string;
  date: string;
  type: "Dispensed" | "Received" | "Adjusted" | "Transfer Out" | "Transfer In";
  quantityDelta: number;
  note: string;
}

export interface InventoryBatch {
  id: string;
  medicineId: string;
  facilityId: string;
  batchNumber: string;
  quantity: number;
  averageDailyConsumption: number;
  safetyStockUnits: number;
  leadTimeDays: number;
  expiryDate: string; // ISO date YYYY-MM-DD
  receivedDate: string;
  recentConsumptionHistory: number[]; // last 14 days daily usage
  movements: StockMovement[];
}

export interface RedistributionProposal {
  id: string;
  medicineId: string;
  batchId: string;
  batchNumber: string;
  batchExpiryDate: string;
  sourceFacilityId: string;
  destinationFacilityId: string;
  proposedQuantity: number;
  sourceAvailableQty: number;
  sourceSafetyStock: number;
  destinationCurrentQty: number;
  destinationDailyDemand: number;
  estimatedTravelHours: number;
  distanceKm: number;
  status: ProposalStatus;
  priority: RiskLevel;
  selectionReason: string;
  feasibilityReason: string;
  constraintsChecked: string[];
  verificationConditions: string[];
  createdAt: string;
  alternatives: {
    facilityId: string;
    availableQty: number;
    distanceKm: number;
    travelHours: number;
    note: string;
  }[];
}

export interface SupplierOption {
  id: string;
  name: string;
  region: string;
  leadTimeDays: number;
  reliabilityScorePct: number;
  minOrderUnits: number;
  coldChainCertified: boolean;
  contractTier: "Primary" | "Secondary" | "Emergency";
}

export interface ProcurementPlanItem {
  id: string;
  medicineId: string;
  facilityId: string;
  currentStock: number;
  safetyStock: number;
  forecasted30DayDemand: number;
  leadTimeDays: number;
  suggestedQuantity: number;
  priority: RiskLevel;
  selectedSupplierId: string;
  status: "Recommended" | "Draft Order" | "Approved";
  rationale: string;
}

export interface DecisionRecommendation {
  id: string;
  title: string;
  category: "Redistribution" | "Procurement" | "Expiry Mitigation" | "Safety Stock Adjustment";
  medicineId: string;
  sourceFacilityId?: string;
  destinationFacilityId: string;
  proposedAction: string;
  riskLevel: RiskLevel;
  evidenceStatus: "High Confidence (Demo)" | "Moderate Evidence (Demo)" | "Needs Review";
  evidencePoints: string[];
  constraintsChecked: string[];
  expectedOperationalImpact: string;
  requiredApprovalRole: string;
  calculationSummary: {
    formula: string;
    inputs: { label: string; value: string }[];
    output: string;
  };
  status: ProposalStatus;
  createdAt: string;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  userRole: string;
  actorName: string;
  action: string;
  affectedFacility: string;
  relatedMedicine: string;
  previousState: string;
  newState: string;
  decisionReason: string;
}

export interface AppNotification {
  id: string;
  title: string;
  description: string;
  severity: RiskLevel;
  timestamp: string;
  read: boolean;
  targetRoute: string;
}

export interface AppSettings {
  profileName: string;
  profileRole: string;
  profileOrganization: string;
  theme: "light" | "dark";
  criticalThresholdDays: number;
  lowStockThresholdDays: number;
  expiryAlertDays: number;
  notifyStockoutAlerts: boolean;
  notifyExpiryAlerts: boolean;
  notifyProposals: boolean;
  compactTables: boolean;
  showSyntheticBadges: boolean;
}
