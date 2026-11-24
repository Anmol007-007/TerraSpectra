/**
 * Deck.gl layer for Calibrated Uncertainty / MC-Dropout Entropy Overlay.
 */

import { GeoJsonLayer } from "@deck.gl/layers";
import type { LayersList } from "@deck.gl/core";

export interface UncertaintyLayerOptions {
  visible?: boolean;
  opacity?: number;
}

export function createUncertaintyLayers(
  options: UncertaintyLayerOptions = {}
): LayersList {
  const { visible = false, opacity = 0.5 } = options;

  if (!visible) return [];

  // 1,000-acre farm demonstration bounding box
  // Synthetic uncertainty zone: halo around the 5-acre critical hotspot (center ~77.1002, 28.6192)
  const uncertaintyGeoJson: GeoJSON.FeatureCollection = {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: {
          level: "High Model Uncertainty (Entropy > 0.65)",
          description: "Transition zone between healthy crop and pre-symptomatic stress",
        },
        geometry: {
          type: "Polygon",
          coordinates: [
            [
              [77.0980, 28.6175],
              [77.1025, 28.6175],
              [77.1030, 28.6210],
              [77.0975, 28.6210],
              [77.0980, 28.6175],
            ],
          ],
        },
      },
    ],
  };

  const layer = new GeoJsonLayer({
    id: "uncertainty-overlay-layer",
    data: uncertaintyGeoJson,
    filled: true,
    stroked: true,
    getFillColor: [168, 85, 247, Math.min(255, Math.max(0, Math.round(opacity * 160)))], // Purple/Violet tint
    getLineColor: [192, 132, 252, 220],
    getLineWidth: 2,
    lineWidthUnits: "pixels",
    pickable: true,
    autoHighlight: true,
  });

  return [layer];
}
