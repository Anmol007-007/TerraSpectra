/**
 * Deck.gl GeoJsonLayer and TextLayer for 21-day blight risk zones and 5-acre hotspots.
 */

import { GeoJsonLayer, TextLayer } from "@deck.gl/layers";
import type { Layer } from "@deck.gl/core";
import type { RiskZoneCollection, RiskZoneFeature } from "../types/zones";
import mockZonesData from "../api/mocks/risk_zones.json";

const MOCK_ZONES = mockZonesData as unknown as RiskZoneCollection;

export interface RiskZoneLayerOptions {
  id?: string;
  data?: RiskZoneCollection | RiskZoneFeature[];
  selectedZoneId?: string | null;
  minRiskThreshold?: number;
  onSelectZone?: (zoneId: string | null) => void;
  visible?: boolean;
}

export function createRiskZoneLayers(options: RiskZoneLayerOptions = {}): Layer[] {
  const {
    id = "layer-risk-zones",
    data = MOCK_ZONES,
    selectedZoneId = null,
    minRiskThreshold = 0.0,
    onSelectZone,
    visible = true,
  } = options;

  if (!visible) return [];

  // Filter features based on minimum risk threshold
  const rawFeatures: RiskZoneFeature[] =
    "features" in data ? (data.features as RiskZoneFeature[]) : (data as RiskZoneFeature[]);
  const filteredFeatures = rawFeatures.filter(
    (f) => f.properties.max_risk >= minRiskThreshold
  );

  const polygonLayer = new GeoJsonLayer({
    id: `${id}-polygons`,
    data: filteredFeatures as unknown as GeoJSON.FeatureCollection,
    pickable: true,
    stroked: true,
    filled: true,
    extruded: false,
    lineWidthUnits: "pixels",
    getLineWidth: (f: unknown) => {
      const feat = f as RiskZoneFeature;
      return feat?.properties?.id === selectedZoneId ? 4 : 2;
    },
    getLineColor: (f: unknown) => {
      const feat = f as RiskZoneFeature;
      const isSelected = feat?.properties?.id === selectedZoneId;
      if (isSelected) {
        return [255, 255, 255, 255];
      }
      switch (feat?.properties?.severity) {
        case "critical":
          return [239, 68, 68, 255];
        case "high":
          return [245, 158, 11, 255];
        case "medium":
          return [234, 179, 8, 255];
        default:
          return [148, 163, 184, 200];
      }
    },
    getFillColor: (f: unknown) => {
      const feat = f as RiskZoneFeature;
      const isSelected = feat?.properties?.id === selectedZoneId;
      switch (feat?.properties?.severity) {
        case "critical":
          return isSelected ? [239, 68, 68, 160] : [239, 68, 68, 110];
        case "high":
          return isSelected ? [245, 158, 11, 140] : [245, 158, 11, 90];
        case "medium":
          return isSelected ? [234, 179, 8, 120] : [234, 179, 8, 70];
        default:
          return [100, 116, 139, 60];
      }
    },
    onClick: (info) => {
      if (info.object && onSelectZone) {
        const feature = info.object as RiskZoneFeature;
        onSelectZone(feature.properties.id);
      }
    },
    updateTriggers: {
      getLineWidth: [selectedZoneId],
      getLineColor: [selectedZoneId],
      getFillColor: [selectedZoneId],
    },
  });

  // Centroid text labels
  const textLayer = new TextLayer<RiskZoneFeature>({
    id: `${id}-labels`,
    data: filteredFeatures,
    pickable: false,
    getPosition: (f: RiskZoneFeature) => [f.properties.centroid[0], f.properties.centroid[1], 10],
    getText: (f: RiskZoneFeature) => `${f.properties.area_acres} ac (${Math.round(f.properties.max_risk * 100)}%)`,
    getSize: 12,
    getColor: [255, 255, 255, 240],
    getTextAnchor: "middle",
    getAlignmentBaseline: "center",
    background: true,
    getBackgroundColor: () => [15, 23, 42, 190],
    backgroundPadding: [4, 2, 4, 2],
  });

  return [polygonLayer, textLayer];
}
