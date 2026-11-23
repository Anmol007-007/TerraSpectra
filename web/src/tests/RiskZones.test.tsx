import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { createRiskZoneLayers } from "../layers/riskZoneLayer";
import { ZoneDetails } from "../components/panels/ZoneDetails";
import { ZoneList } from "../components/panels/ZoneList";
import type { RiskZoneFeature, RiskZoneProperties } from "../types/zones";

const mockZoneProps: RiskZoneProperties = {
  id: "zone-2",
  label: "Primary 5-Acre Blight Hotspot",
  pixel_count: 21,
  area_acres: 4.67,
  mean_risk: 0.919,
  max_risk: 0.95,
  min_risk: 0.887,
  centroid: [77.100556, 28.6189739],
  lead_time_days: 21,
  severity: "critical",
  recommended_action: "URGENT: Deploy targeted bio-fungicide treatment within 72h.",
  bbox: [77.099944, 28.618422, 77.101168, 28.619526],
};

const mockZoneFeatures: RiskZoneFeature[] = [
  {
    type: "Feature",
    id: "zone-2",
    properties: mockZoneProps,
    geometry: {
      type: "Polygon",
      coordinates: [
        [
          [77.099944, 28.61925],
          [77.10025, 28.619526],
          [77.101168, 28.61925],
          [77.099944, 28.61925],
        ],
      ],
    },
  },
  {
    type: "Feature",
    id: "zone-1",
    properties: {
      ...mockZoneProps,
      id: "zone-1",
      label: "Secondary Cluster",
      area_acres: 1.11,
      max_risk: 0.80,
      severity: "high",
    },
    geometry: {
      type: "Polygon",
      coordinates: [
        [
          [77.095, 28.615],
          [77.096, 28.616],
          [77.095, 28.616],
          [77.095, 28.615],
        ],
      ],
    },
  },
];

describe("Risk Zone Layers", () => {
  it("creates Deck.gl Polygon and Text layers for risk zones", () => {
    const layers = createRiskZoneLayers({
      data: mockZoneFeatures,
      selectedZoneId: "zone-2",
      visible: true,
    });
    expect(layers.length).toBe(2);
    expect(layers[0].id).toContain("polygons");
    expect(layers[1].id).toContain("labels");
  });

  it("filters features based on minRiskThreshold", () => {
    const layers = createRiskZoneLayers({
      data: mockZoneFeatures,
      minRiskThreshold: 0.90, // should only include zone-2 (max_risk 0.95)
      visible: true,
    });
    expect(layers.length).toBe(2);
  });
});

describe("ZoneDetails Component", () => {
  it("renders area in acres, lead time badge, and recommended action", () => {
    const onFit = vi.fn();
    const onDeselect = vi.fn();

    render(
      <ZoneDetails
        zone={mockZoneProps}
        onFitToZone={onFit}
        onDeselect={onDeselect}
      />
    );

    expect(screen.getByText(/Primary 5-Acre Blight Hotspot/i)).toBeInTheDocument();
    expect(screen.getByText(/4.67/i)).toBeInTheDocument();
    expect(screen.getAllByText(/21/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/days ahead/i)).toBeInTheDocument();
    expect(screen.getByText(/95.0%/i)).toBeInTheDocument();
    expect(screen.getByText(/URGENT: Deploy targeted bio-fungicide/i)).toBeInTheDocument();

    const fitBtn = screen.getByTestId("fit-to-zone-btn");
    fireEvent.click(fitBtn);
    expect(onFit).toHaveBeenCalledWith(mockZoneProps.bbox);
  });
});

describe("ZoneList Component", () => {
  it("renders zones list and filters by search text", () => {
    const onSelect = vi.fn();

    render(
      <ZoneList
        selectedZoneId={null}
        onSelectZone={onSelect}
        zones={mockZoneFeatures}
      />
    );

    expect(screen.getByText(/Detected Zones \(2\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Primary 5-Acre Blight Hotspot/i)).toBeInTheDocument();
    expect(screen.getByText(/Secondary Cluster/i)).toBeInTheDocument();

    // Search filter
    const searchInput = screen.getByTestId("zone-search-input");
    fireEvent.change(searchInput, { target: { value: "Primary" } });

    expect(screen.getByText(/Primary 5-Acre Blight Hotspot/i)).toBeInTheDocument();
    expect(screen.queryByText(/Secondary Cluster/i)).not.toBeInTheDocument();
  });

  it("triggers onSelectZone when clicking a zone card", () => {
    const onSelect = vi.fn();
    const onFit = vi.fn();

    render(
      <ZoneList
        selectedZoneId={null}
        onSelectZone={onSelect}
        onFitToZone={onFit}
        zones={mockZoneFeatures}
      />
    );

    const card = screen.getByTestId("zone-card-zone-2");
    fireEvent.click(card);
    expect(onSelect).toHaveBeenCalledWith("zone-2");
    expect(onFit).toHaveBeenCalledWith(mockZoneProps.bbox);
  });
});
