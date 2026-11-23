/**
 * TypeScript interface definitions for geospatial risk zones (21-day forecast).
 */

export type ZoneSeverity = "critical" | "high" | "medium" | "low";

export interface RiskZoneProperties {
  id: string;
  label: string;
  pixel_count: number;
  area_acres: number;
  mean_risk: number;
  max_risk: number;
  min_risk: number;
  centroid: [number, number]; // [lon, lat]
  lead_time_days: number;
  severity: ZoneSeverity;
  recommended_action: string;
  bbox: [number, number, number, number]; // [minLon, minLat, maxLon, maxLat]
}

export interface RiskZoneFeature {
  type: "Feature";
  id: string;
  properties: RiskZoneProperties;
  geometry: {
    type: "Polygon" | "MultiPolygon";
    coordinates: number[][][] | number[][][][];
  };
}

export interface RiskZoneCollection {
  type: "FeatureCollection";
  features: RiskZoneFeature[];
  crs?: {
    type: string;
    properties: {
      name: string;
    };
  };
}
