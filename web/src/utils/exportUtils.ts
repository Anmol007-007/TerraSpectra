/**
 * Export helpers: Analytics CSV download and Map viewport PNG export.
 */

import type { AnalyticsSummaryData } from "../types/analytics";
import type { RiskZoneFeature } from "../types/zones";

export function exportAnalyticsToCsv(
  analytics: AnalyticsSummaryData,
  zones: RiskZoneFeature[] = [],
  filename: string = `terraspectra_analytics_${new Date().toISOString().slice(0, 10)}.csv`
): void {
  const rows: string[] = [];

  // 1. Farm Summary
  rows.push("SECTION,FIELD,VALUE,UNIT,NOTE");
  rows.push(`SUMMARY,Farm ID,${analytics.farmId},,Demonstration Farm Parcel`);
  rows.push(`SUMMARY,Total Farm Area,${analytics.totalAcres},acres,1000-acre baseline`);
  rows.push(`SUMMARY,At-Risk Area,${analytics.acresAtRisk},acres,Pre-symptomatic + diseased`);
  rows.push(`SUMMARY,5-Acre Hotspot Detected,${analytics.hotspot5AcreDetected ? "YES" : "NO"},,Critical outbreak`);
  rows.push(`SUMMARY,Forecast Lead Time,${analytics.forecastHorizonDays},days,21-day advance warning`);
  rows.push(`SUMMARY,Model Uncertainty,${analytics.meanUncertainty},std,MC-Dropout variance`);
  rows.push("");

  // 2. Zone Breakdown
  rows.push("ZONE_ID,LABEL,SEVERITY,AREA_ACRES,PIXELS,PEAK_RISK,MEAN_RISK,LEAD_DAYS,RECOMMENDED_ACTION");
  zones.forEach((z) => {
    const p = z.properties;
    rows.push(
      `"${p.id}","${p.label}","${p.severity}",${p.area_acres.toFixed(2)},${p.pixel_count},${(p.max_risk * 100).toFixed(1)}%,${(p.mean_risk * 100).toFixed(1)}%,${p.lead_time_days},"${p.recommended_action.replace(/"/g, '""')}"`
    );
  });

  const csvContent = "data:text/csv;charset=utf-8," + encodeURIComponent(rows.join("\n"));
  const link = document.createElement("a");
  link.setAttribute("href", csvContent);
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  try {
    link.click();
  } catch {
    // JSDOM navigation fallback
  }
  document.body.removeChild(link);
}

export function exportMapToPng(
  canvasSelector: string = "canvas.mapboxgl-canvas, .deck-canvas, canvas",
  filename: string = `terraspectra_map_${new Date().toISOString().slice(0, 10)}.png`
): void {
  const canvas = document.querySelector(canvasSelector) as HTMLCanvasElement | null;
  if (!canvas) {
    console.warn("No WebGL map canvas found for PNG export.");
    return;
  }

  try {
    const dataUrl = canvas.toDataURL("image/png");
    const link = document.createElement("a");
    link.download = filename;
    link.href = dataUrl;
    document.body.appendChild(link);
    try {
      link.click();
    } catch {
      // JSDOM navigation fallback
    }
    document.body.removeChild(link);
  } catch (err) {
    console.error("Map canvas export failed:", err);
  }
}
