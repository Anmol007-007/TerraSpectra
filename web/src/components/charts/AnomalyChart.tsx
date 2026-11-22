import React from "react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  ReferenceArea,
} from "recharts";
import type { ChemicalAnomaly } from "../../types/anomalies";

interface AnomalyChartProps {
  anomaly: ChemicalAnomaly | null;
}

export const AnomalyChart: React.FC<AnomalyChartProps> = ({ anomaly }) => {
  // Generate synthetic continuous spectral reflectance curve (400 - 2400 nm)
  const wavelengths = [
    450, 500, 531, 550, 600, 650, 680, 705, 750, 800, 850, 900, 970, 1050,
    1150, 1200, 1300, 1450, 1600, 1800, 2000, 2200,
  ];

  const chartData = wavelengths.map((wl) => {
    // Typical healthy green vegetation signature:
    // Green peak ~550nm, chlorophyll absorption ~670nm, red edge 700-750nm, NIR plateau 800-1100nm, water dips at 970/1450nm
    let baseline = 0.08;
    if (wl >= 500 && wl <= 580) baseline = 0.18; // green peak
    else if (wl > 580 && wl < 680) baseline = 0.09; // red absorption
    else if (wl >= 680 && wl <= 780) baseline = 0.10 + (wl - 680) * 0.005; // red edge rise
    else if (wl > 780 && wl <= 1300) baseline = 0.58; // NIR plateau
    else if (wl > 1300 && wl <= 1800) baseline = 0.38;
    else if (wl > 1800) baseline = 0.22;

    if (wl === 970) baseline -= 0.08; // water dip
    if (wl === 1450) baseline -= 0.15; // deeper water dip

    let observed = baseline;
    // If anomaly is selected, apply localized depression or shift
    if (anomaly) {
      const dist = Math.abs(wl - anomaly.wavelengthNm);
      if (dist <= anomaly.bandwidthNm) {
        const factor = 1.0 - (dist / anomaly.bandwidthNm) * 0.6;
        observed = baseline * (1.0 + (anomaly.deltaPercent / 100.0) * factor);
      }
    } else {
      // Default global stress profile (red-edge depression and water dip)
      if (wl >= 680 && wl <= 750) observed *= 0.75;
      if (wl === 970 || wl === 1200) observed *= 0.82;
    }

    return {
      wavelength: wl,
      baseline: Number(baseline.toFixed(3)),
      observed: Number(observed.toFixed(3)),
    };
  });

  const activeRange = anomaly
    ? {
        x1: anomaly.wavelengthNm - anomaly.bandwidthNm / 2,
        x2: anomaly.wavelengthNm + anomaly.bandwidthNm / 2,
      }
    : { x1: 680, x2: 750 };

  return (
    <div
      data-testid="anomaly-chart"
      className="p-3 bg-[#0b132b]/80 border border-[#3a506b]/40 rounded-lg space-y-2"
    >
      <div className="flex items-center justify-between text-xs">
        <span className="font-semibold text-slate-200">
          Reflectance Continuum: Baseline vs Observed
        </span>
        {anomaly && (
          <span className="text-[10px] text-amber-400 font-medium">
            Highlighting {anomaly.wavelengthNm} nm (±{anomaly.bandwidthNm / 2} nm)
          </span>
        )}
      </div>

      <div className="h-44 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="baselineGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#10b981" stopOpacity={0.4} />
                <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
              </linearGradient>
              <linearGradient id="observedGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#ef4444" stopOpacity={0.4} />
                <stop offset="95%" stopColor="#ef4444" stopOpacity={0.0} />
              </linearGradient>
            </defs>
            <XAxis
              dataKey="wavelength"
              stroke="#64748b"
              fontSize={10}
              tickLine={false}
              unit="nm"
            />
            <YAxis
              stroke="#64748b"
              fontSize={10}
              tickLine={false}
              domain={[0, 0.7]}
            />
            <Tooltip
              content={({ active, payload }) => {
                if (active && payload && payload.length) {
                  const d = payload[0].payload as (typeof chartData)[0];
                  return (
                    <div className="bg-[#0b132b] border border-[#3a506b] p-2 rounded shadow-lg text-[11px] space-y-1">
                      <p className="font-bold text-[#5bc0be]">{d.wavelength} nm</p>
                      <p className="text-emerald-400">Baseline: {(d.baseline * 100).toFixed(1)}%</p>
                      <p className="text-red-400">Observed: {(d.observed * 100).toFixed(1)}%</p>
                      <p className="text-slate-300">
                        Δ: {(((d.observed - d.baseline) / d.baseline) * 100).toFixed(1)}%
                      </p>
                    </div>
                  );
                }
                return null;
              }}
            />
            <ReferenceArea
              x1={activeRange.x1}
              x2={activeRange.x2}
              strokeOpacity={0.3}
              fill="#ef4444"
              fillOpacity={0.15}
            />
            <Area
              type="monotone"
              dataKey="baseline"
              stroke="#10b981"
              strokeWidth={1.5}
              fillOpacity={1}
              fill="url(#baselineGrad)"
              name="Healthy Baseline"
            />
            <Area
              type="monotone"
              dataKey="observed"
              stroke="#ef4444"
              strokeWidth={2}
              fillOpacity={1}
              fill="url(#observedGrad)"
              name="Observed Canopy"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-slate-800">
        <div className="flex items-center space-x-3">
          <span className="flex items-center space-x-1">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            <span>Baseline</span>
          </span>
          <span className="flex items-center space-x-1">
            <span className="w-2 h-2 rounded-full bg-red-500" />
            <span>Observed (Pre-Symptomatic)</span>
          </span>
        </div>
        <span>Shaded: Diagnostic Absorption Zone</span>
      </div>
    </div>
  );
};
