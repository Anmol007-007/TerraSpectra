import React, { useCallback, useMemo, useState } from "react";
import { BaseMap } from "./BaseMap";
import { DeckGLOverlay } from "./DeckGLOverlay";
import { PixelInspector } from "./PixelInspector";
import { Crosshair } from "./Crosshair";
import { CoordinateReadout } from "./CoordinateReadout";
import { CompareOverlay } from "./timeline/CompareOverlay";
import { buildDeckLayers } from "../layers/layerRegistry";
import { useTimeline } from "../hooks/useTimeline";
import { useLayerStore } from "../store/layerStore";
import { useUiStore } from "../store/uiStore";
import { FARM_BOUNDS, fitBounds } from "../utils/geo";
import { MAP_DEFAULTS } from "../utils/tokens";
import type { PredictionCell } from "../types/heatmap";

export interface MapViewState {
  longitude: number;
  latitude: number;
  zoom: number;
  pitch: number;
  bearing: number;
}

export const MapContainer: React.FC = () => {
  const initial = fitBounds(FARM_BOUNDS);
  const [viewState, setViewState] = useState<MapViewState>({
    longitude: initial.longitude,
    latitude: initial.latitude,
    zoom: initial.zoom,
    pitch: MAP_DEFAULTS.PITCH_3D,
    bearing: MAP_DEFAULTS.BEARING,
  });

  const {
    visibility,
    heatmapOpacity,
    riskThreshold,
    hoveredCell,
    selectedCell,
    setHoveredCell,
    setSelectedCell,
  } = useLayerStore();
  const {
    selectedZoneId,
    setSelectedZoneId,
    showUncertainty,
    selectedSceneId,
    selectedDate,
    compareMode,
    setCompareMode,
    compareDate,
    swipePosition,
    setSwipePosition,
  } = useUiStore();
  const { data: timelineData } = useTimeline(selectedSceneId, selectedDate);

  const beforePoint = useMemo(() => {
    const pts = timelineData?.points;
    if (!pts || pts.length === 0) return null;
    return pts.find((p) => p.date === compareDate) ?? pts[0];
  }, [timelineData, compareDate]);

  const afterPoint = useMemo(() => {
    const pts = timelineData?.points;
    if (!pts || pts.length === 0) return null;
    return pts.find((p) => p.date === selectedDate) ?? pts[pts.length - 1];
  }, [timelineData, selectedDate]);

  const dateRiskScale = useMemo(() => {
    const points = timelineData?.points;
    if (!points || points.length === 0 || !selectedDate) return 1.0;
    const latest = points[points.length - 1];
    const current = points.find((p) => p.date === selectedDate);
    if (!current || !latest || latest.mean_risk <= 0) return 1.0;
    return Math.max(0.1, Math.min(1.0, current.mean_risk / latest.mean_risk));
  }, [timelineData, selectedDate]);

  const mergedVisibility = useMemo(
    () => ({
      ...visibility,
      uncertainty: Boolean(showUncertainty || visibility.uncertainty),
    }),
    [visibility, showUncertainty]
  );

  const handleHoverCell = useCallback(
    (info: { object?: PredictionCell }) => {
      setHoveredCell(info.object || null);
    },
    [setHoveredCell]
  );

  const handleClickCell = useCallback(
    (info: { object?: PredictionCell }) => {
      setSelectedCell(info.object || null);
    },
    [setSelectedCell]
  );

  const layers = useMemo(
    () =>
      buildDeckLayers({
        visibility: mergedVisibility,
        opacity: heatmapOpacity,
        riskThreshold,
        hoveredCell,
        selectedCell,
        selectedZoneId,
        selectedDate,
        dateRiskScale,
        onHoverCell: handleHoverCell,
        onClickCell: handleClickCell,
        onSelectZone: setSelectedZoneId,
      }),
    [
      mergedVisibility,
      heatmapOpacity,
      riskThreshold,
      hoveredCell,
      selectedCell,
      selectedZoneId,
      selectedDate,
      dateRiskScale,
      handleHoverCell,
      handleClickCell,
      setSelectedZoneId,
    ]
  );

  const handleFlyToFarm = () => {
    const target = fitBounds(FARM_BOUNDS);
    setViewState((prev) => ({
      ...prev,
      longitude: target.longitude,
      latitude: target.latitude,
      zoom: target.zoom,
    }));
  };

  const handleZoomToPixel = (lon: number, lat: number) => {
    setViewState((prev) => ({
      ...prev,
      longitude: lon,
      latitude: lat,
      zoom: 16.5,
    }));
  };

  return (
    <div className="relative w-full h-full overflow-hidden" data-testid="map-viewport">
      <BaseMap initialViewState={viewState}>
        <DeckGLOverlay
          viewState={viewState}
          onViewStateChange={(params) => {
            const vs = params.viewState as unknown as MapViewState;
            setViewState(vs);
          }}
          layers={layers}
        />
      </BaseMap>

      <CompareOverlay
        mode={compareMode}
        beforePoint={beforePoint}
        afterPoint={afterPoint}
        swipePosition={swipePosition}
        onSwipeChange={setSwipePosition}
        onClose={() => setCompareMode("off")}
      />

      {/* Interactive Pixel Inspector Overlay */}
      <div className="absolute top-4 right-4 z-10">
        <PixelInspector onZoomToPixel={handleZoomToPixel} />
      </div>

      {/* Crosshair Alignment Reticle (active when GCP layer or inspector is in use) */}
      <Crosshair visible={!!visibility.gcps} />

      {/* Real-time Coordinate Readout HUD */}
      <div className="absolute bottom-6 left-6 z-10">
        <CoordinateReadout cursorLonLat={[viewState.longitude, viewState.latitude]} />
      </div>

      {/* Fly-to-farm reset camera button */}
      <div className="absolute bottom-6 right-6 z-10">
        <button
          onClick={handleFlyToFarm}
          className="bg-[#1c2541]/95 hover:bg-[#3a506b] text-slate-100 border border-[#5bc0be]/60 px-3 py-2 rounded-lg text-xs font-semibold shadow-xl flex items-center space-x-2 transition-all"
        >
          <span>🎯</span>
          <span>Zoom to 1,000-Acre Farm</span>
        </button>
      </div>
    </div>
  );
};
