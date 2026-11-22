import React from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
  ReferenceLine,
} from "recharts";
import type { ChemicalAnomaly } from "../../types/anomalies";

interface WavelengthBarChartProps {
  anomalies: ChemicalAnomaly[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export const WavelengthBarChart: React.FC<WavelengthBarChartProps> = ({
  anomalies,
  selectedId,
  onSelect,
}) => {
  const chartData = anomalies.map((a) => ({
    id: a.id,
    name: `${a.wavelengthNm}nm`,
    wavelength: a.wavelengthNm,
    delta: a.deltaPercent,
    severity: a.severity,
    fullName: a.name,
  }));

  const getBarColor = (severity: string, isSelected: boolean) => {
    if (isSelected) return "#ffffff";
    switch (severity) {
      case "critical":
        return "#ef4444";
      case "high":
        return "#f97316";
      case "medium":
        return "#eab308";
      case "low":
        return "#10b981";
      default:
        return "#5bc0be";
    }
  };

  return (
    <div
      data-testid="wavelength-bar-chart"
      className="p-3 bg-[#0b132b]/80 border border-[#3a506b]/40 rounded-lg space-y-2"
    >
      <div className="flex items-center justify-between text-xs">
        <span className="font-semibold text-slate-200">Spectral Deviation By Wavelength (Δ%)</span>
        <span className="text-[10px] text-slate-400">Baseline vs Observed</span>
      </div>
      <div className="h-44 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <XAxis
              dataKey="name"
              stroke="#64748b"
              fontSize={10}
              tickLine={false}
            />
            <YAxis
              stroke="#64748b"
              fontSize={10}
              tickLine={false}
              unit="%"
            />
            <ReferenceLine y={0} stroke="#475569" strokeDasharray="3 3" />
            <Tooltip
              content={({ active, payload }) => {
                if (active && payload && payload.length) {
                  const data = payload[0].payload as (typeof chartData)[0];
                  return (
                    <div className="bg-[#0b132b] border border-[#3a506b] p-2 rounded shadow-lg text-[11px]">
                      <p className="font-bold text-[#5bc0be]">{data.fullName}</p>
                      <p className="text-slate-300">Wavelength: {data.wavelength} nm</p>
                      <p className={`font-mono font-semibold ${data.delta < 0 ? "text-red-400" : "text-emerald-400"}`}>
                        Deviation: {data.delta > 0 ? `+${data.delta}%` : `${data.delta}%`}
                      </p>
                    </div>
                  );
                }
                return null;
              }}
            />
            <Bar
              dataKey="delta"
              radius={[4, 4, 0, 0]}
              onClick={(entry: unknown) => {
                const item = entry as { id?: string };
                if (item?.id) onSelect(item.id);
              }}
            >
              {chartData.map((entry) => (
                <Cell
                  key={`cell-${entry.id}`}
                  fill={getBarColor(entry.severity, entry.id === selectedId)}
                  className="cursor-pointer transition-opacity hover:opacity-80"
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
