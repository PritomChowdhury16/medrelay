import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import L from "leaflet";
import { ArrowRight, Building2, Search } from "lucide-react";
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
import { Input } from "@/src/components/ui/input";
import { useMedRelayStore } from "@/src/hooks/useMedRelayStore";
import type { RiskLevel } from "@/src/types";
import { getDaysOfStock, getDaysUntilExpiry, getStockStatus } from "@/src/utils/calculations";
import { cn } from "@/src/utils/cn";

type FacilityMapStatus = "Critical Shortage" | "High-Risk Shortage" | "Surplus Available" | "Normal Inventory";

const MARKER_COLORS: Record<FacilityMapStatus, string> = {
  "Critical Shortage": "#DC2626",
  "High-Risk Shortage": "#D97706",
  "Surplus Available": "#0D9488",
  "Normal Inventory": "#0B1F3A",
};

export function FacilityMapPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { facilities, batches, settings, getMedicine } = useMedRelayStore();

  const [search, setSearch] = useState("");
  const [selectedFacilityId, setSelectedFacilityId] = useState<string>(
    searchParams.get("facility") ?? "FAC-A"
  );

  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);

  const facilitySummaries = useMemo(() => {
    return facilities.map((fac) => {
      const facBatches = batches.filter((b) => b.facilityId === fac.id);
      const shortages = facBatches
        .map((b) => ({
          batch: b,
          med: getMedicine(b.medicineId),
          days: getDaysOfStock(b.quantity, b.averageDailyConsumption),
          status: getStockStatus(b, settings.criticalThresholdDays, settings.lowStockThresholdDays),
        }))
        .filter((x) => x.status === "Critical" || x.status === "Low Stock");

      const surplus = facBatches
        .map((b) => ({
          batch: b,
          med: getMedicine(b.medicineId),
          excess: Math.max(0, b.quantity - Math.round(b.safetyStockUnits * 1.5)),
          daysToExp: getDaysUntilExpiry(b.expiryDate),
        }))
        .filter((x) => x.excess > 0 && x.daysToExp >= 0);

      const hasCritical = shortages.some((s) => s.status === "Critical");
      const hasHighRisk = shortages.length > 0;

      let mapStatus: FacilityMapStatus = "Normal Inventory";
      let riskLevel: RiskLevel = "Low";
      if (hasCritical) {
        mapStatus = "Critical Shortage";
        riskLevel = "Critical";
      } else if (hasHighRisk) {
        mapStatus = "High-Risk Shortage";
        riskLevel = "High";
      } else if (surplus.length > 0) {
        mapStatus = "Surplus Available";
        riskLevel = "Low";
      }

      return {
        facility: fac,
        totalBatches: facBatches.length,
        shortages,
        surplus,
        mapStatus,
        riskLevel,
      };
    });
  }, [
    batches,
    facilities,
    getMedicine,
    settings.criticalThresholdDays,
    settings.lowStockThresholdDays,
  ]);

  const filteredSummaries = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return facilitySummaries;
    return facilitySummaries.filter(
      (s) =>
        s.facility.name.toLowerCase().includes(q) ||
        s.facility.id.toLowerCase().includes(q) ||
        s.facility.region.toLowerCase().includes(q)
    );
  }, [facilitySummaries, search]);

  const selectedSummary =
    facilitySummaries.find((s) => s.facility.id === selectedFacilityId) ??
    facilitySummaries[0];

  // Initialize Leaflet Map once
  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;

    const map = L.map(mapContainerRef.current, {
      center: [42.358, -71.095],
      zoom: 12,
      scrollWheelZoom: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    const layerGroup = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;
    markersLayerRef.current = layerGroup;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      markersLayerRef.current = null;
    };
  }, []);

  // Render markers whenever filtered facilities or selection updates
  useEffect(() => {
    const map = mapInstanceRef.current;
    const layer = markersLayerRef.current;
    if (!map || !layer) return;

    layer.clearLayers();

    filteredSummaries.forEach((summary) => {
      const { facility, mapStatus } = summary;
      const color = MARKER_COLORS[mapStatus];
      const isSelected = facility.id === selectedFacilityId;

      const marker = L.circleMarker([facility.latitude, facility.longitude], {
        radius: isSelected ? 12 : 9,
        color: isSelected ? "#06B6D4" : "#FFFFFF",
        weight: isSelected ? 3 : 2,
        fillColor: color,
        fillOpacity: 0.92,
      });

      marker.bindTooltip(`${facility.shortName} · ${mapStatus}`, {
        direction: "top",
        offset: [0, -8],
      });

      marker.on("click", () => {
        setSelectedFacilityId(facility.id);
      });

      marker.addTo(layer);
    });
  }, [filteredSummaries, selectedFacilityId]);

  // Pan smoothly to selected facility
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map || !selectedSummary) return;
    map.panTo([
      selectedSummary.facility.latitude,
      selectedSummary.facility.longitude,
    ]);
  }, [selectedSummary]);

  return (
    <div className="space-y-6">
      <DemoNoticeBanner contextNote="Facility coordinates and inventory statuses represent fictional demonstration sites only. No real hospital or patient locations are depicted." />

      {/* Search & Legend Bar */}
      <Card>
        <CardContent className="flex flex-col gap-4 p-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative w-full lg:max-w-sm">
            <label htmlFor="map-fac-search" className="sr-only">
              Search fictional healthcare facilities
            </label>
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <Input
              id="map-fac-search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search facility name, ID, or sector..."
              className="pl-9"
            />
          </div>

          {/* Map Legend */}
          <div
            aria-label="Facility map marker legend"
            className="flex flex-wrap items-center gap-4 text-xs text-slate-700 dark:text-slate-300"
          >
            {(Object.keys(MARKER_COLORS) as FacilityMapStatus[]).map((label) => (
              <div key={label} className="flex items-center gap-1.5">
                <span
                  className="inline-block h-3 w-3 rounded-full border border-white shadow-xs"
                  style={{ backgroundColor: MARKER_COLORS[label] }}
                  aria-hidden="true"
                />
                <span>{label}</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Map + Selected Facility Inspector */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <Card className="overflow-hidden lg:col-span-8">
          <div
            ref={mapContainerRef}
            className="h-[460px] w-full bg-slate-100 dark:bg-slate-900"
            aria-label="Interactive OpenStreetMap of fictional healthcare facilities"
          />
        </Card>

        <Card className="flex flex-col lg:col-span-4">
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-xs text-slate-500">
                {selectedSummary.facility.id}
              </span>
              <StatusIndicator status={selectedSummary.riskLevel} />
            </div>
            <CardTitle className="mt-1">{selectedSummary.facility.name}</CardTitle>
            <CardDescription>
              {selectedSummary.facility.type} · {selectedSummary.facility.region}
            </CardDescription>
          </CardHeader>

          <CardContent className="flex-1 space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-md border border-slate-200 p-3 dark:border-slate-800">
              <div>
                <div className="text-slate-500">Map Classification</div>
                <div className="mt-0.5 font-semibold text-slate-900 dark:text-slate-100">
                  {selectedSummary.mapStatus}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Cold-Chain Status</div>
                <div className="mt-0.5 font-semibold text-slate-900 dark:text-slate-100">
                  {selectedSummary.facility.coldChainCapable
                    ? "2–8°C Equipped"
                    : "Ambient Only"}
                </div>
              </div>
            </div>

            {/* Medicine Shortage Summary */}
            <div className="space-y-1.5">
              <div className="font-semibold text-slate-900 dark:text-slate-100">
                Medicine Shortage Summary ({selectedSummary.shortages.length})
              </div>
              {selectedSummary.shortages.length === 0 ? (
                <p className="text-slate-500">
                  No critical or low-stock alerts currently active at this facility.
                </p>
              ) : (
                <ul className="divide-y divide-slate-100 rounded-md border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
                  {selectedSummary.shortages.map((s) => (
                    <li
                      key={s.batch.id}
                      className="flex items-center justify-between gap-2 px-3 py-2"
                    >
                      <span className="truncate font-medium">
                        {s.med?.name ?? s.batch.medicineId}
                      </span>
                      <span className="shrink-0 font-mono text-red-700 dark:text-red-400">
                        {s.batch.quantity} ({s.days}d)
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Available Surplus Summary */}
            <div className="space-y-1.5">
              <div className="font-semibold text-slate-900 dark:text-slate-100">
                Available Surplus Summary ({selectedSummary.surplus.length})
              </div>
              {selectedSummary.surplus.length === 0 ? (
                <p className="text-slate-500">
                  No transferable surplus above safety stock currently logged.
                </p>
              ) : (
                <ul className="divide-y divide-slate-100 rounded-md border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
                  {selectedSummary.surplus.map((s) => (
                    <li
                      key={s.batch.id}
                      className="flex items-center justify-between gap-2 px-3 py-2"
                    >
                      <span className="truncate font-medium">
                        {s.med?.name ?? s.batch.medicineId}
                      </span>
                      <span className="shrink-0 font-mono text-teal-700 dark:text-teal-400">
                        +{s.excess} {s.med?.unit}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="flex gap-2 pt-2">
              <Button
                size="sm"
                variant="outline"
                className="flex-1"
                onClick={() =>
                  navigate(`/inventory?q=${encodeURIComponent(selectedSummary.facility.shortName)}`)
                }
              >
                Inspect Inventory
              </Button>
              <Button
                size="sm"
                className="flex-1"
                onClick={() => navigate("/redistribution")}
              >
                Redistribution
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Accessible Facility Directory Table */}
      <Card>
        <CardHeader>
          <CardTitle>Network Facility Directory</CardTitle>
          <CardDescription>
            Click any facility row to center the map and inspect its stock profile
          </CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50/70 text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-300">
                <tr>
                  <th className="px-4 py-3 font-medium">Facility</th>
                  <th className="px-4 py-3 font-medium">Type & Sector</th>
                  <th className="px-4 py-3 text-right font-medium">Tracked Batches</th>
                  <th className="px-4 py-3 text-right font-medium">Shortage Alerts</th>
                  <th className="px-4 py-3 text-right font-medium">Surplus Pools</th>
                  <th className="px-4 py-3 font-medium">Network Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800">
                {filteredSummaries.map((s) => (
                  <tr
                    key={s.facility.id}
                    onClick={() => setSelectedFacilityId(s.facility.id)}
                    className={cn(
                      "cursor-pointer transition-colors",
                      s.facility.id === selectedSummary.facility.id
                        ? "bg-cyan-50/70 dark:bg-cyan-950/30"
                        : "hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                    )}
                  >
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2 font-medium text-slate-900 dark:text-slate-100">
                        <Building2 className="h-3.5 w-3.5 text-slate-400" />
                        {s.facility.name}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-400">
                      {s.facility.type} · {s.facility.region}
                    </td>
                    <td className="px-4 py-3 text-right font-mono">{s.totalBatches}</td>
                    <td className="px-4 py-3 text-right font-mono font-semibold">
                      {s.shortages.length}
                    </td>
                    <td className="px-4 py-3 text-right font-mono font-semibold text-teal-700 dark:text-teal-400">
                      {s.surplus.length}
                    </td>
                    <td className="px-4 py-3">
                      <StatusIndicator status={s.riskLevel} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
