import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Play, RotateCcw } from "lucide-react";
import { ChartDataToggle } from "@/src/components/shared/ChartDataToggle";
import { DemoNoticeBanner } from "@/src/components/shared/DemoNoticeBanner";
import { StatusIndicator } from "@/src/components/shared/StatusIndicator";
import { Button } from "@/src/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/src/components/ui/card";
import { Input, Select } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import { medrelayApi } from "@/src/lib/apiClient";
import {
  getDaysUntilExpiry,
  runWhatIfSimulation,
  type SimulationInput,
  type SimulationResult,
} from "@/src/utils/calculations";
import { cn } from "@/src/utils/cn";

type ScenarioKey = "A" | "B" | "C" | "D" | "E";

export function WhatIfSimulatorPage() {
  const {
    batches,
    facilities,
    medicines,
    backendConnected,
    refreshFromBackend,
    getFacility,
    getMedicine,
  } = useMedRelayStore();

  const [selectedMedicineId, setSelectedMedicineId] = useState("MED-X01");
  const [selectedFacilityId, setSelectedFacilityId] = useState("FAC-A");
  const [demandIncreasePct, setDemandIncreasePct] = useState(25);
  const [supplierDelayDays, setSupplierDelayDays] = useState(4);
  const [consumptionMultiplier, setConsumptionMultiplier] = useState(1.0);
  const [inventoryOverride, setInventoryOverride] = useState(5);
  const [redistributionEnabled, setRedistributionEnabled] = useState(true);
  const [activePreset, setActivePreset] = useState<ScenarioKey | null>(null);
  const [chartMode, setChartMode] = useState<"chart" | "table">("chart");
  const [runVersion, setRunVersion] = useState(1);
  const [backendSimResult, setBackendSimResult] = useState<SimulationResult | null>(null);
  const [simLoading, setSimLoading] = useState(false);

  const matchingBatch = useMemo(() => {
    return (
      batches.find(
        (b) =>
          b.medicineId === selectedMedicineId && b.facilityId === selectedFacilityId
      ) ??
      batches.find((b) => b.medicineId === selectedMedicineId) ??
      batches[0]
    );
  }, [batches, selectedFacilityId, selectedMedicineId]);

  const availableNetworkSurplus = useMemo(() => {
    return batches
      .filter(
        (b) =>
          b.medicineId === selectedMedicineId &&
          b.facilityId !== selectedFacilityId &&
          getDaysUntilExpiry(b.expiryDate) >= 3
      )
      .reduce(
        (acc, b) => acc + Math.max(0, b.quantity - b.safetyStockUnits),
        0
      );
  }, [batches, selectedFacilityId, selectedMedicineId]);

  const handleSelectBatchDefaults = (medId: string, facId: string) => {
    const b =
      batches.find((x) => x.medicineId === medId && x.facilityId === facId) ??
      batches.find((x) => x.medicineId === medId);
    if (b) {
      setInventoryOverride(b.quantity);
    }
  };

  const applyPreset = (key: ScenarioKey) => {
    setActivePreset(key);
    switch (key) {
      case "A":
        setDemandIncreasePct(65);
        setSupplierDelayDays(2);
        setConsumptionMultiplier(1.2);
        setRedistributionEnabled(true);
        break;
      case "B":
        setDemandIncreasePct(10);
        setSupplierDelayDays(10);
        setConsumptionMultiplier(1.0);
        setRedistributionEnabled(true);
        break;
      case "C":
        setInventoryOverride(4);
        setDemandIncreasePct(40);
        setSupplierDelayDays(5);
        setConsumptionMultiplier(1.3);
        setRedistributionEnabled(true);
        break;
      case "D":
        setDemandIncreasePct(30);
        setSupplierDelayDays(4);
        setConsumptionMultiplier(1.1);
        setRedistributionEnabled(false);
        break;
      case "E":
        setDemandIncreasePct(30);
        setSupplierDelayDays(4);
        setConsumptionMultiplier(1.1);
        setRedistributionEnabled(true);
        break;
    }
    setRunVersion((v) => v + 1);
  };

  // Snapshot inputs used when user clicks "Run Simulation" (and initially on load/preset)
  const [committedInput, setCommittedInput] = useState<SimulationInput>(() => ({
    medicineId: "MED-X01",
    facilityId: "FAC-A",
    demandIncreasePct: 25,
    supplierDelayDays: 4,
    consumptionMultiplier: 1.0,
    startingInventoryOverride: 5,
    redistributionEnabled: true,
    availableNetworkSurplus: 180,
    leadTimeDays: 9,
    baseDailyConsumption: 2.5,
    safetyStockUnits: 25,
  }));

  const currentLiveInput: SimulationInput = {
    medicineId: selectedMedicineId,
    facilityId: selectedFacilityId,
    demandIncreasePct,
    supplierDelayDays,
    consumptionMultiplier,
    startingInventoryOverride: inventoryOverride,
    redistributionEnabled,
    availableNetworkSurplus,
    leadTimeDays: matchingBatch?.leadTimeDays ?? 8,
    baseDailyConsumption: matchingBatch?.averageDailyConsumption ?? 2.5,
    safetyStockUnits: matchingBatch?.safetyStockUnits ?? 25,
  };

  const triggerBackendSimulation = (input: SimulationInput) => {
    if (!backendConnected) {
      setBackendSimResult(null);
      return;
    }
    setSimLoading(true);
    void medrelayApi
      .runSimulation(input)
      .then((res) => {
        setBackendSimResult(res);
        void refreshFromBackend();
      })
      .catch(() => {
        setBackendSimResult(null);
      })
      .finally(() => setSimLoading(false));
  };

  useEffect(() => {
    setBackendSimResult(null);
  }, [
    selectedMedicineId,
    selectedFacilityId,
    demandIncreasePct,
    supplierDelayDays,
    consumptionMultiplier,
    inventoryOverride,
    redistributionEnabled,
  ]);

  // Re-run cleanly when presets or Run Simulation are triggered
  const activeSimInput = runVersion > 0 ? { ...currentLiveInput } : committedInput;
  const localResult = useMemo(
    () => runWhatIfSimulation(activeSimInput),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [
      runVersion,
      demandIncreasePct,
      supplierDelayDays,
      consumptionMultiplier,
      inventoryOverride,
      redistributionEnabled,
      selectedMedicineId,
      selectedFacilityId,
      availableNetworkSurplus,
    ]
  );
  const result = backendConnected && backendSimResult ? backendSimResult : localResult;

  const selectedMed = getMedicine(selectedMedicineId);
  const selectedFac = getFacility(selectedFacilityId);

  return (
    <div className="space-y-6">
      <DemoNoticeBanner
        contextNote={
          backendConnected
            ? "Simulated Output — Computed in an isolated backend simulation engine (POST /api/v1/simulator/run). Live repository inventory is never mutated."
            : "Simulated Output — Results below are computed locally via deterministic scenario rules until the backend forecasting engine is connected."
        }
      />

      {/* Scenario Presets */}
      <Card>
        <CardHeader>
          <CardTitle>Interactive Supply-Chain Scenario Presets</CardTitle>
          <CardDescription>
            Load a standard stress-test scenario or customize parameters below
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {[
            { key: "A" as const, label: "A. Demand Suddenly Increases (+65%)" },
            { key: "B" as const, label: "B. Supplier Delivery Delayed (+10d)" },
            { key: "C" as const, label: "C. Sudden Facility Shortage" },
            { key: "D" as const, label: "D. Redistribution Disabled" },
            { key: "E" as const, label: "E. Redistribution Enabled" },
          ].map((sc) => (
            <button
              key={sc.key}
              type="button"
              onClick={() => applyPreset(sc.key)}
              className={cn(
                "rounded-md border px-3 py-2 text-xs font-medium whitespace-nowrap transition-colors",
                activePreset === sc.key
                  ? "border-[#0B1F3A] bg-[#0B1F3A] text-white dark:border-teal-500 dark:bg-teal-600"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
              )}
            >
              {sc.label}
            </button>
          ))}
        </CardContent>
      </Card>

      {/* Controls + Simulation Outputs */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Controls */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle>Simulation Parameters</CardTitle>
            <CardDescription>
              Adjust demand, lead time delay, consumption rate, and transfer policy
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div>
              <label htmlFor="sim-med" className="mb-1 block font-medium text-slate-700 dark:text-slate-300">
                Medicine
              </label>
              <Select
                id="sim-med"
                value={selectedMedicineId}
                onChange={(e) => {
                  const m = e.target.value;
                  setSelectedMedicineId(m);
                  handleSelectBatchDefaults(m, selectedFacilityId);
                }}
              >
                {medicines.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label htmlFor="sim-fac" className="mb-1 block font-medium text-slate-700 dark:text-slate-300">
                Target Facility
              </label>
              <Select
                id="sim-fac"
                value={selectedFacilityId}
                onChange={(e) => {
                  const f = e.target.value;
                  setSelectedFacilityId(f);
                  handleSelectBatchDefaults(selectedMedicineId, f);
                }}
              >
                {facilities.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.shortName}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <div className="mb-1 flex justify-between font-medium">
                <label htmlFor="sim-demand">Demand Increase (%)</label>
                <span className="font-mono text-teal-700 dark:text-teal-400">
                  {demandIncreasePct >= 0 ? `+${demandIncreasePct}%` : `${demandIncreasePct}%`}
                </span>
              </div>
              <input
                id="sim-demand"
                type="range"
                min={-30}
                max={150}
                step={5}
                value={demandIncreasePct}
                onChange={(e) => {
                  setActivePreset(null);
                  setDemandIncreasePct(Number(e.target.value));
                }}
                className="w-full accent-teal-600"
              />
            </div>

            <div>
              <div className="mb-1 flex justify-between font-medium">
                <label htmlFor="sim-delay">Supplier Delivery Delay (Days)</label>
                <span className="font-mono text-amber-700 dark:text-amber-400">
                  +{supplierDelayDays} days
                </span>
              </div>
              <input
                id="sim-delay"
                type="range"
                min={0}
                max={21}
                step={1}
                value={supplierDelayDays}
                onChange={(e) => {
                  setActivePreset(null);
                  setSupplierDelayDays(Number(e.target.value));
                }}
                className="w-full accent-teal-600"
              />
            </div>

            <div>
              <div className="mb-1 flex justify-between font-medium">
                <label htmlFor="sim-rate">Consumption Rate Multiplier</label>
                <span className="font-mono">{consumptionMultiplier.toFixed(1)}x</span>
              </div>
              <input
                id="sim-rate"
                type="range"
                min={0.5}
                max={2.5}
                step={0.1}
                value={consumptionMultiplier}
                onChange={(e) => {
                  setActivePreset(null);
                  setConsumptionMultiplier(Number(e.target.value));
                }}
                className="w-full accent-teal-600"
              />
            </div>

            <div>
              <label htmlFor="sim-inv" className="mb-1 block font-medium text-slate-700 dark:text-slate-300">
                Available Starting Inventory ({selectedMed?.unit})
              </label>
              <Input
                id="sim-inv"
                type="number"
                min={0}
                value={inventoryOverride}
                onChange={(e) => {
                  setActivePreset(null);
                  setInventoryOverride(Math.max(0, Number(e.target.value) || 0));
                }}
              />
            </div>

            <div className="flex items-center justify-between rounded-md border border-slate-200 p-3 dark:border-slate-800">
              <div>
                <div className="font-medium text-slate-900 dark:text-slate-100">
                  Network Redistribution
                </div>
                <div className="text-[11px] text-slate-500">
                  Network surplus pool: {availableNetworkSurplus} {selectedMed?.unit}
                </div>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={redistributionEnabled}
                onClick={() => {
                  setActivePreset(null);
                  setRedistributionEnabled((v) => !v);
                }}
                className={cn(
                  "rounded-md px-3 py-1.5 text-xs font-semibold transition-colors",
                  redistributionEnabled
                    ? "bg-teal-600 text-white"
                    : "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                )}
              >
                {redistributionEnabled ? "Enabled" : "Disabled"}
              </button>
            </div>

            <div className="flex gap-2 pt-2">
              <Button
                className="flex-1"
                disabled={simLoading}
                onClick={() => {
                  setCommittedInput(currentLiveInput);
                  setRunVersion((v) => v + 1);
                  triggerBackendSimulation(currentLiveInput);
                }}
              >
                <Play className="h-3.5 w-3.5" />
                {simLoading ? "Simulating..." : "Run Simulation"}
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setDemandIncreasePct(0);
                  setSupplierDelayDays(0);
                  setConsumptionMultiplier(1.0);
                  handleSelectBatchDefaults(selectedMedicineId, selectedFacilityId);
                  setRedistributionEnabled(true);
                  setActivePreset(null);
                }}
                aria-label="Reset simulation inputs"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Right: Simulated Outputs & Comparison */}
        <div className="space-y-6 lg:col-span-8">
          {/* Comparison Summary Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-sm">Without Intervention (Simulated)</CardTitle>
                  <StatusIndicator status={result.shortageRiskWithout} />
                </div>
                <CardDescription>
                  Baseline depletion with no network transfer
                </CardDescription>
              </CardHeader>
              <CardContent className="grid grid-cols-2 gap-3 text-xs tabular-nums">
                <div>
                  <div className="text-slate-500">Est. Days of Stock</div>
                  <div className="mt-0.5 font-display text-xl font-bold text-red-700 dark:text-red-400">
                    {result.simulatedDaysWithoutIntervention}d
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Projected Stock (Day 14)</div>
                  <div className="mt-0.5 font-mono text-xl font-bold">
                    {result.projectedStockDay14Without} {selectedMed?.unit}
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-sm">With Proposed Intervention (Simulated)</CardTitle>
                  <StatusIndicator status={result.shortageRiskWith} />
                </div>
                <CardDescription>
                  {redistributionEnabled
                    ? `Includes ${result.recommendedTransferUnits} transferred units arriving Day 2`
                    : "Redistribution disabled in scenario"}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid grid-cols-2 gap-3 text-xs tabular-nums">
                <div>
                  <div className="text-slate-500">Est. Days of Stock</div>
                  <div className="mt-0.5 font-display text-xl font-bold text-teal-700 dark:text-teal-400">
                    {result.simulatedDaysWithIntervention}d
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Projected Stock (Day 14)</div>
                  <div className="mt-0.5 font-mono text-xl font-bold">
                    {result.projectedStockDay14With} {selectedMed?.unit}
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* 30-Day Comparison Chart */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-4">
              <div>
                <CardTitle>
                  30-Day Simulated Stock Position — {selectedMed?.name} ({selectedFac?.shortName})
                </CardTitle>
                <CardDescription>
                  Simulated comparison until live calculation engine is connected · Run #{runVersion}
                </CardDescription>
              </div>
              <ChartDataToggle mode={chartMode} onChange={setChartMode} />
            </CardHeader>
            <CardContent>
              {chartMode === "chart" ? (
                <div className="h-[280px] w-full" aria-label="Simulation comparison line chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={result.timeline} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#64748B" }} interval={4} />
                      <YAxis tick={{ fontSize: 11, fill: "#64748B" }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                      <ReferenceLine
                        y={activeSimInput.safetyStockUnits}
                        stroke="#D97706"
                        strokeDasharray="4 4"
                      />
                      <Line
                        type="monotone"
                        dataKey="withoutIntervention"
                        name="Without Intervention (Simulated)"
                        stroke="#DC2626"
                        strokeWidth={2}
                        dot={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="withIntervention"
                        name="With Intervention (Simulated)"
                        stroke="#0D9488"
                        strokeWidth={2.5}
                        dot={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="max-h-[280px] overflow-auto">
                  <table className="w-full text-left text-xs tabular-nums">
                    <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                      <tr>
                        <th className="py-2 pr-3 font-medium">Day</th>
                        <th className="py-2 pr-3 text-right font-medium">Without Intervention</th>
                        <th className="py-2 pr-3 text-right font-medium">With Intervention</th>
                        <th className="py-2 text-right font-medium">Safety Threshold</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {result.timeline.map((row) => (
                        <tr key={row.day}>
                          <td className="py-1.5 pr-3 font-medium">{row.day}</td>
                          <td className="py-1.5 pr-3 text-right font-mono text-red-700 dark:text-red-400">
                            {row.withoutIntervention}
                          </td>
                          <td className="py-1.5 pr-3 text-right font-mono text-teal-700 dark:text-teal-400">
                            {row.withIntervention}
                          </td>
                          <td className="py-1.5 text-right font-mono">{row.safetyStock}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Feasibility & Procurement Implications */}
          <Card>
            <CardContent className="grid grid-cols-1 gap-4 p-5 text-xs md:grid-cols-2">
              <div className="space-y-1">
                <div className="font-semibold text-slate-900 dark:text-slate-100">
                  Redistribution Feasibility (Simulated)
                </div>
                <p className="text-slate-600 dark:text-slate-300">
                  {result.redistributionFeasibility}
                </p>
              </div>
              <div className="space-y-1">
                <div className="font-semibold text-slate-900 dark:text-slate-100">
                  Procurement Implications (Simulated)
                </div>
                <p className="text-slate-600 dark:text-slate-300">
                  {result.procurementImplication}
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
