export type AnomalySeverity = "low" | "medium" | "high" | "critical";

export type IndicatorType =
  | "chlorophyll"
  | "water"
  | "pri"
  | "carotenoid"
  | "cellulose";

export interface ChemicalAnomaly {
  id: string;
  name: string;
  wavelengthNm: number;
  bandwidthNm: number;
  baselineReflectance: number;
  observedReflectance: number;
  deltaPercent: number;
  severity: AnomalySeverity;
  indicatorType: IndicatorType;
  affectedAcres: number;
  coordinates?: [number, number];
  description: string;
  leadTimeDays: number;
}

export interface SpectralPoint {
  wavelength: number;
  baseline: number;
  observed: number;
  anomaly?: ChemicalAnomaly;
}
