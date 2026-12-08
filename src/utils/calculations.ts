import type {
  ExpiryStatus,
  InventoryBatch,
  Medicine,
  RiskLevel,
  StockStatus,
} from "@/src/types";

// Fixed reference date aligned with synthetic dataset so relative day calculations remain consistent
export const DEMO_REFERENCE_DATE = "2026-12-06";

export function daysBetween(fromIso: string, toIso: string): number {
  const start = new Date(`${fromIso}T00:00:00Z`).getTime();
  const end = new Date(`${toIso}T00:00:00Z`).getTime();
  return Math.round((end - start) / (1000 * 60 * 60 * 24));
}

export function addDaysIso(fromIso: string, days: number): string {
  const date = new Date(`${fromIso}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + Math.max(0, Math.round(days)));
  return date.toISOString().slice(0, 10);
}

export function getDaysOfStock(quantity: number, averageDailyConsumption: number): number {
  if (quantity <= 0) return 0;
  if (averageDailyConsumption <= 0) return 999;
  return Number((quantity / averageDailyConsumption).toFixed(1));
}

export function getDaysUntilExpiry(expiryDate: string, refDate = DEMO_REFERENCE_DATE): number {
  return daysBetween(refDate, expiryDate);
}

export function getExpiryStatus(expiryDate: string, expiryAlertDays = 30, refDate = DEMO_REFERENCE_DATE): ExpiryStatus {
  const daysLeft = getDaysUntilExpiry(expiryDate, refDate);
  if (daysLeft < 0) return "Expired";
  if (daysLeft <= expiryAlertDays) return "Expiring Soon";
  if (daysLeft <= 60) return "Watch";
  return "Normal";
}

export function getStockStatus(
  batch: Pick<InventoryBatch, "quantity" | "averageDailyConsumption" | "safetyStockUnits">,
  criticalDays = 7,
  lowDays = 14
): StockStatus {
  const days = getDaysOfStock(batch.quantity, batch.averageDailyConsumption);
  if (batch.quantity === 0 || days <= criticalDays) return "Critical";
  if (days <= lowDays || batch.quantity <= batch.safetyStockUnits) return "Low Stock";
  if (days >= 45 && batch.quantity > batch.safetyStockUnits * 2.2) return "Surplus";
  return "Healthy";
}

export function getRiskLevelFromDays(daysOfStock: number, leadTimeDays: number): RiskLevel {
  if (daysOfStock <= Math.max(5, Math.floor(leadTimeDays * 0.7))) return "Critical";
  if (daysOfStock <= Math.max(10, leadTimeDays + 2)) return "High";
  if (daysOfStock <= 21) return "Moderate";
  return "Low";
}

export function getPredictedStockoutDate(
  quantity: number,
  averageDailyConsumption: number,
  refDate = DEMO_REFERENCE_DATE
): string {
  const days = getDaysOfStock(quantity, averageDailyConsumption);
  if (days >= 365) return "No stockout in 12 mo";
  return addDaysIso(refDate, Math.floor(days));
}

export interface ForecastPoint {
  dayLabel: string;
  dayOffset: number;
  historicalStock?: number;
  forecastedStock?: number;
  safetyStock: number;
  dailyDemand: number;
}

export function buildForecastSeries(
  batch: InventoryBatch,
  horizonDays: 7 | 14 | 30
): ForecastPoint[] {
  const points: ForecastPoint[] = [];
  const history = batch.recentConsumptionHistory;
  const histLen = Math.min(7, history.length);

  // Reconstruct historical stock trajectory leading up to today
  let runningHistorical = batch.quantity;
  const historicalStocks: number[] = [batch.quantity];
  for (let i = history.length - 1; i >= history.length - histLen; i--) {
    runningHistorical += history[i] ?? batch.averageDailyConsumption;
    historicalStocks.unshift(Math.round(runningHistorical));
  }

  for (let d = -histLen; d <= 0; d++) {
    const idx = d + histLen;
    const usage = d === 0 ? batch.averageDailyConsumption : (history[history.length - histLen + idx] ?? batch.averageDailyConsumption);
    points.push({
      dayLabel: d === 0 ? "Today" : `Day ${d}`,
      dayOffset: d,
      historicalStock: historicalStocks[idx],
      forecastedStock: d === 0 ? batch.quantity : undefined,
      safetyStock: batch.safetyStockUnits,
      dailyDemand: usage,
    });
  }

  // Forward projection with slight weekday/demand smoothing (deterministic demo math)
  let projected = batch.quantity;
  const recentAvg =
    history.slice(-5).reduce((acc, v) => acc + v, 0) / Math.max(1, Math.min(5, history.length));
  const trendFactor = recentAvg > batch.averageDailyConsumption * 1.1 ? 1.08 : 1.0;

  for (let d = 1; d <= horizonDays; d++) {
    const projectedDailyDemand = Number((batch.averageDailyConsumption * trendFactor).toFixed(1));
    projected = Math.max(0, Number((projected - projectedDailyDemand).toFixed(1)));
    points.push({
      dayLabel: `Day +${d}`,
      dayOffset: d,
      forecastedStock: projected,
      safetyStock: batch.safetyStockUnits,
      dailyDemand: projectedDailyDemand,
    });
  }

  return points;
}

export function getRiskEvidence(batch: InventoryBatch, medicine?: Medicine): string[] {
  const reasons: string[] = [];
  const days = getDaysOfStock(batch.quantity, batch.averageDailyConsumption);
  const recent3 = batch.recentConsumptionHistory.slice(-3);
  const prior3 = batch.recentConsumptionHistory.slice(-6, -3);
  const recentAvg = recent3.reduce((a, b) => a + b, 0) / Math.max(1, recent3.length);
  const priorAvg = prior3.reduce((a, b) => a + b, 0) / Math.max(1, prior3.length);

  if (recentAvg > priorAvg * 1.15 && recentAvg > 0) {
    const pct = Math.round(((recentAvg - priorAvg) / Math.max(1, priorAvg)) * 100);
    reasons.push(`Recent consumption increase (+${pct}% over last 3 days compared to prior baseline)`);
  }
  if (days <= 10 || batch.quantity <= batch.safetyStockUnits) {
    reasons.push(`Low available stock (${batch.quantity} ${medicine?.unit ?? "units"} on hand vs. ${batch.safetyStockUnits} safety threshold)`);
  }
  if (batch.leadTimeDays >= 7 || days < batch.leadTimeDays) {
    reasons.push(`Replenishment lead time (${batch.leadTimeDays} days) exceeds or approaches remaining days of stock (${days} days)`);
  }
  if (batch.safetyStockUnits < batch.averageDailyConsumption * (medicine?.safetyStockDays ?? 10)) {
    reasons.push("Safety stock buffer is below recommended coverage window for this facility");
  }
  if (reasons.length === 0) {
    reasons.push("Stock coverage currently tracks within normal operating buffer parameters");
  }
  return reasons;
}

export interface SimulationInput {
  medicineId: string;
  facilityId: string;
  demandIncreasePct: number; // -30 to +150
  supplierDelayDays: number; // 0 to 21
  consumptionMultiplier: number; // 0.5 to 2.5
  startingInventoryOverride: number;
  redistributionEnabled: boolean;
  availableNetworkSurplus: number;
  leadTimeDays: number;
  baseDailyConsumption: number;
  safetyStockUnits: number;
}

export interface SimulationResult {
  baselineDaysOfStock: number;
  simulatedDaysWithoutIntervention: number;
  simulatedDaysWithIntervention: number;
  projectedStockDay14Without: number;
  projectedStockDay14With: number;
  shortageRiskWithout: RiskLevel;
  shortageRiskWith: RiskLevel;
  recommendedTransferUnits: number;
  recommendedProcurementUnits: number;
  redistributionFeasibility: string;
  procurementImplication: string;
  timeline: {
    day: string;
    withoutIntervention: number;
    withIntervention: number;
    safetyStock: number;
  }[];
}

export function runWhatIfSimulation(input: SimulationInput): SimulationResult {
  const effectiveDailyDemand = Math.max(
    0.5,
    Number(
      (
        input.baseDailyConsumption *
        (1 + input.demandIncreasePct / 100) *
        input.consumptionMultiplier
      ).toFixed(2)
    )
  );

  const effectiveLeadTime = input.leadTimeDays + input.supplierDelayDays;
  const baselineDays = getDaysOfStock(input.startingInventoryOverride, input.baseDailyConsumption);
  const daysWithout = getDaysOfStock(input.startingInventoryOverride, effectiveDailyDemand);

  // If redistribution is enabled and network has surplus, simulate safe transfer arriving Day 2
  const target30DayNeed = Math.ceil(effectiveDailyDemand * 21 + input.safetyStockUnits);
  const shortfall = Math.max(0, target30DayNeed - input.startingInventoryOverride);
  const transferUnits = input.redistributionEnabled
    ? Math.min(shortfall, Math.floor(input.availableNetworkSurplus * 0.75))
    : 0;

  const totalEffectiveWith = input.startingInventoryOverride + transferUnits;
  const daysWith = getDaysOfStock(totalEffectiveWith, effectiveDailyDemand);

  const timeline: SimulationResult["timeline"] = [];
  let stockWithout = input.startingInventoryOverride;
  let stockWith = input.startingInventoryOverride;

  for (let d = 0; d <= 30; d++) {
    if (d > 0) {
      stockWithout = Math.max(0, Number((stockWithout - effectiveDailyDemand).toFixed(1)));
      if (d === 2 && transferUnits > 0) {
        stockWith = Number((stockWith + transferUnits - effectiveDailyDemand).toFixed(1));
      } else {
        stockWith = Math.max(0, Number((stockWith - effectiveDailyDemand).toFixed(1)));
      }
    }
    timeline.push({
      day: `D+${d}`,
      withoutIntervention: stockWithout,
      withIntervention: stockWith,
      safetyStock: input.safetyStockUnits,
    });
  }

  const day14Without = timeline[14]?.withoutIntervention ?? 0;
  const day14With = timeline[14]?.withIntervention ?? 0;

  const riskWithout = getRiskLevelFromDays(daysWithout, effectiveLeadTime);
  const riskWith = getRiskLevelFromDays(daysWith, effectiveLeadTime);

  const remainingGap = Math.max(0, Math.ceil(effectiveDailyDemand * effectiveLeadTime + input.safetyStockUnits - totalEffectiveWith));
  const recommendedProcurement = remainingGap > 0 ? Math.ceil(remainingGap + effectiveDailyDemand * 14) : 0;

  const redistributionFeasibility = !input.redistributionEnabled
    ? "Redistribution disabled in scenario controls — facility relies solely on incoming supplier deliveries."
    : transferUnits > 0
      ? `Feasible (Simulated): Up to ${transferUnits} units can be safely reallocated from network surplus facilities while preserving source safety stock.`
      : input.availableNetworkSurplus <= 0
        ? "Infeasible: No qualifying non-expired surplus available across partner facilities."
        : "Not required: Starting stock remains sufficient for the modeled demand window.";

  const procurementImplication =
    recommendedProcurement > 0
      ? `Expedited purchase order of ~${recommendedProcurement} units recommended to cover ${effectiveLeadTime}-day total lead time (including ${input.supplierDelayDays}d delay).`
      : `Standard replenishment cadence remains adequate under simulated ${effectiveLeadTime}-day lead time.`;

  return {
    baselineDaysOfStock: baselineDays,
    simulatedDaysWithoutIntervention: daysWithout,
    simulatedDaysWithIntervention: daysWith,
    projectedStockDay14Without: day14Without,
    projectedStockDay14With: day14With,
    shortageRiskWithout: riskWithout,
    shortageRiskWith: riskWith,
    recommendedTransferUnits: transferUnits,
    recommendedProcurementUnits: recommendedProcurement,
    redistributionFeasibility,
    procurementImplication,
    timeline,
  };
}
