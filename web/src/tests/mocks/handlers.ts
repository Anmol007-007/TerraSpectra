import { http, HttpResponse } from "msw";

const BASE = "http://localhost:8000";

let pollCount = 0;

export function resetMswState(): void {
  pollCount = 0;
}

export const handlers = [
  http.get(`${BASE}/health`, () => {
    return HttpResponse.json({
      status: "ok",
      version: "0.2.0",
      device: "cpu",
      models_loaded: 2,
    });
  }),

  http.get(`${BASE}/v1/models`, () => {
    return HttpResponse.json({
      models: [
        {
          model_id: "hybrid_cnn_vit_v1",
          arch: "HybridCNNViT",
          version: "0.2.0",
          device: "cpu",
          loaded: true,
          fp16: false,
          input_shape: [1, 1, 32, 11, 11],
        },
        {
          model_id: "cnn3d_v1",
          arch: "CNN3DClassifier",
          version: "0.2.0",
          device: "cpu",
          loaded: true,
          fp16: false,
          input_shape: [1, 1, 32, 11, 11],
        },
      ],
    });
  }),

  http.get(`${BASE}/v1/scenes`, () => {
    return HttpResponse.json({
      items: [
        {
          scene_id: "farm_001",
          farm_id: "farm_001",
          acquired_date: "2026-06-01",
          sensor: "Hyperion-Synth",
          bands: 224,
          rows: 67,
          cols: 67,
          gsd_m: 30,
          crs: "EPSG:4326",
          bounds: [77.09, 28.61, 77.1105, 28.6285],
          total_acres: 998.31,
        },
        {
          scene_id: "farm_002",
          farm_id: "farm_002",
          acquired_date: "2026-06-08",
          sensor: "Hyperion-Synth",
          bands: 224,
          rows: 67,
          cols: 67,
          gsd_m: 30,
          crs: "EPSG:4326",
          bounds: [77.09, 28.61, 77.1105, 28.6285],
          total_acres: 998.31,
        },
      ],
      total: 2,
      limit: 20,
      offset: 0,
    });
  }),

  http.get(`${BASE}/v1/scenes/:sceneId/timeline`, ({ params }) => {
    const sceneId = String(params.sceneId ?? "farm_001");
    return HttpResponse.json({
      scene_id: sceneId,
      farm_id: "farm_001",
      points: [
        {
          date: "2026-04-27",
          scene_id: sceneId,
          mean_health: 0.94,
          mean_ndvi: 0.78,
          mean_risk: 0.08,
          acres_at_risk: 0.4,
          cloud_cover: 0.02,
          chlorophyll_index: 0.89,
          pri: 0.04,
          water_stress: 0.11,
        },
        {
          date: "2026-05-04",
          scene_id: sceneId,
          mean_health: 0.91,
          mean_ndvi: 0.75,
          mean_risk: 0.12,
          acres_at_risk: 0.9,
          cloud_cover: 0.05,
          chlorophyll_index: 0.85,
          pri: 0.02,
          water_stress: 0.15,
        },
        {
          date: "2026-05-11",
          scene_id: sceneId,
          mean_health: 0.86,
          mean_ndvi: 0.7,
          mean_risk: 0.24,
          acres_at_risk: 1.8,
          cloud_cover: 0.01,
          chlorophyll_index: 0.79,
          pri: -0.01,
          water_stress: 0.22,
        },
        {
          date: "2026-05-18",
          scene_id: sceneId,
          mean_health: 0.78,
          mean_ndvi: 0.63,
          mean_risk: 0.42,
          acres_at_risk: 3.1,
          cloud_cover: 0.08,
          chlorophyll_index: 0.71,
          pri: -0.04,
          water_stress: 0.31,
        },
        {
          date: "2026-05-25",
          scene_id: sceneId,
          mean_health: 0.71,
          mean_ndvi: 0.57,
          mean_risk: 0.65,
          acres_at_risk: 4.4,
          cloud_cover: 0.03,
          chlorophyll_index: 0.63,
          pri: -0.07,
          water_stress: 0.42,
        },
        {
          date: "2026-06-01",
          scene_id: sceneId,
          mean_health: 0.64,
          mean_ndvi: 0.51,
          mean_risk: 0.82,
          acres_at_risk: 5.1,
          cloud_cover: 0.01,
          chlorophyll_index: 0.55,
          pri: -0.1,
          water_stress: 0.53,
        },
      ],
    });
  }),

  http.post(`${BASE}/v1/predict`, async ({ request }) => {
    const body = (await request.json()) as { scene_id: string };
    pollCount = 0;
    return HttpResponse.json(
      {
        job_id: "job_msw_123",
        status: "queued",
        scene_id: body.scene_id,
        submitted_at: "2026-06-01T10:00:00Z",
      },
      { status: 202 }
    );
  }),

  http.get(`${BASE}/v1/jobs/:jobId`, ({ params }) => {
    pollCount += 1;
    const done = pollCount >= 2;
    return HttpResponse.json({
      job_id: params.jobId,
      scene_id: "farm_001",
      status: done ? "succeeded" : "running",
      progress: done ? 1.0 : 0.55,
      created_at: "2026-06-01T10:00:00Z",
      completed_at: done ? "2026-06-01T10:00:01Z" : null,
      error: null,
    });
  }),

  http.get(`${BASE}/v1/jobs/:jobId/result`, () => {
    return HttpResponse.json({
      scene_id: "farm_001",
      model_version: "0.2.0",
      acquired: "2026-06-01",
      horizon_days: 21,
      crs: "EPSG:4326",
      gsd_m: 30,
      origin: [77.09, 28.6285],
      cell_size_deg: [0.000285, 0.000285],
      grid: {
        rows: 2,
        cols: 2,
        risk: [[0.1, 0.9], [0.2, 0.85]],
        severity: [[0.0, 0.7], [0.1, 0.6]],
        uncertainty: [[0.04, 0.08], [0.05, 0.07]],
        state: [[0, 2], [0, 1]],
      },
      zones: {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            geometry: {
              type: "Polygon",
              coordinates: [[[77.098, 28.618], [77.101, 28.618], [77.101, 28.621], [77.098, 28.618]]],
            },
            properties: {
              zone_id: "zone-1",
              area_acres: 4.67,
              mean_risk: 0.91,
              lead_time_days: 21,
              disease: "fungal_blight",
              recommended_action: "Targeted fungicide application",
            },
          },
        ],
      },
      analytics: {
        total_acres: 998.31,
        acres_at_risk: 4.67,
        acres_by_state: { healthy: 993.64, stressed: 2.0, diseased: 2.67 },
        anomalies: [
          {
            id: "chl_drop",
            label: "Chlorophyll red-edge shift",
            wavelength_nm: 705,
            delta: -0.14,
            severity: "high",
          },
        ],
        hotspot_5acre_detected: true,
        mean_uncertainty: 0.06,
        forecast_horizon_days: 21,
      },
    });
  }),
];
