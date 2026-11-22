import React, { useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Cell,
  PieChart,
  Pie,
} from "recharts";
import { ResponsiveChartContainer } from "./ResponsiveChartContainer";
import { CHART_THEME } from "../../styles/chartTheme";
import type { AcreageBreakdown, StateAcreageItem } from "../../types/analytics";
import { exportAcreageCsv, triggerCsvDownload } from "../../utils/acres";

export interface AcreageAtRiskChartProps {
  data: StateAcreageItem[];
  breakdown: AcreageBreakdown;
  farmId?: string;
  height?: number;
  onExportCsv?: () => void;
}

export const AcreageAtRiskChart: React.FC<AcreageAtRiskChartProps> = ({
  data,
  breakdown,
  farmId = "farm_001",
  height = 210,
  onExportCsv,
}) => {
  const [chartType, setChartType] = useState<"bar" | "donut">("bar");

  const handleExport = () => {
    if (onExportCsv) {
      onExportCsv();
    } else {
      const csv = exportAcreageCsv(breakdown, farmId);
      triggerCsvDownload(`${farmId}_acreage_report.csv`, csv);
    }
  };

  return (
    <div
      className="w-full bg-[#1f2a4a]/40 p-3 rounded-lg border border-[#3a506b]/40 space-y-3"
      role="region"
      aria-label="Acreage at Risk Chart"
      data-testid="acreage-at-risk-chart"
    >
      {/* Chart Controls Header */}
      <div className="flex items-center justify-between border-b border-[#3a506b]/40 pb-2">
        <div>
          <h4 className="text-xs font-semibold text-slate-200">Acreage at Risk</h4>
          <p className="text-[10px] text-slate-400">Total: {breakdown.totalAcres} ac</p>
        </div>

        <div className="flex items-center space-x-2">
          {/* View mode toggle */}
          <div className="bg-[#0b132b] p-0.5 rounded border border-[#3a506b] flex text-[10px]">
            <button
              type="button"
              onClick={() => setChartType("bar")}
              className={`px-2 py-0.5 rounded transition-colors ${
                chartType === "bar"
                  ? "bg-[#5bc0be] text-[#0b132b] font-semibold"
                  : "text-slate-400 hover:text-white"
              }`}
              aria-label="Switch to bar chart view"
              data-testid="toggle-bar-view"
            >
              Bar
            </button>
            <button
              type="button"
              onClick={() => setChartType("donut")}
              className={`px-2 py-0.5 rounded transition-colors ${
                chartType === "donut"
                  ? "bg-[#5bc0be] text-[#0b132b] font-semibold"
                  : "text-slate-400 hover:text-white"
              }`}
              aria-label="Switch to donut chart view"
              data-testid="toggle-donut-view"
            >
              Donut
            </button>
          </div>

          {/* Export CSV button */}
          <button
            type="button"
            onClick={handleExport}
            className="text-[10px] bg-[#141d36] hover:bg-slate-700 text-slate-200 px-2 py-1 rounded border border-[#3a506b] flex items-center space-x-1 transition-colors"
            title="Download CSV breakdown"
            aria-label="Download acreage CSV report"
            data-testid="export-csv-btn"
          >
            <span>📥</span>
            <span>CSV</span>
          </button>
        </div>
      </div>

      {/* Chart Render */}
      <ResponsiveChartContainer height={height} minHeight={160}>
        {chartType === "bar" ? (
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 5, right: 20, left: 10, bottom: 5 }}
            accessibilityLayer
          >
            <XAxis
              type="number"
              tick={{ fill: CHART_THEME.colors.textMuted, fontSize: 10 }}
              stroke={CHART_THEME.colors.border}
              unit=" ac"
            />
            <YAxis
              dataKey="label"
              type="category"
              tick={{ fill: CHART_THEME.colors.textMuted, fontSize: 10 }}
              stroke={CHART_THEME.colors.border}
              width={105}
            />
            <Tooltip
              content={({ active, payload }) => {
                if (active && payload && payload.length) {
                  const item = payload[0].payload as StateAcreageItem;
                  return (
                    <div className="bg-[#0b132b] p-2 rounded border border-[#3a506b] shadow-lg text-xs">
                      <p className="font-semibold text-slate-200">{item.label}</p>
                      <p className="text-slate-300 font-mono mt-0.5">
                        Area: <span className="font-bold text-white">{item.acres}</span> ac
                      </p>
                      <p className="text-[#5bc0be] font-mono">
                        Share: <span className="font-bold">{item.percentage}%</span>
                      </p>
                    </div>
                  );
                }
                return null;
              }}
            />
            <Bar
              dataKey="acres"
              radius={[0, 4, 4, 0]}
              isAnimationActive={true}
              animationDuration={CHART_THEME.animationDuration}
            >
              {data.map((entry, index) => (
                <Cell key={`bar-cell-${index}`} fill={entry.color} />
              ))}
            </Bar>
          </BarChart>
        ) : (
          <PieChart accessibilityLayer>
            <Pie
              data={data}
              dataKey="acres"
              nameKey="label"
              cx="50%"
              cy="50%"
              innerRadius={45}
              outerRadius={70}
              paddingAngle={3}
              isAnimationActive={true}
              animationDuration={CHART_THEME.animationDuration}
            >
              {data.map((entry, index) => (
                <Cell key={`pie-cell-${index}`} fill={entry.color} />
              ))}
            </Pie>
            <Tooltip
              content={({ active, payload }) => {
                if (active && payload && payload.length) {
                  const item = payload[0].payload as StateAcreageItem;
                  return (
                    <div className="bg-[#0b132b] p-2 rounded border border-[#3a506b] shadow-lg text-xs">
                      <p className="font-semibold text-slate-200">{item.label}</p>
                      <p className="text-slate-300 font-mono mt-0.5">
                        Area: <span className="font-bold text-white">{item.acres}</span> ac
                      </p>
                      <p className="text-[#5bc0be] font-mono">
                        Share: <span className="font-bold">{item.percentage}%</span>
                      </p>
                    </div>
                  );
                }
                return null;
              }}
            />
          </PieChart>
        )}
      </ResponsiveChartContainer>

      {/* Interactive Legend with values */}
      <div className="grid grid-cols-3 gap-1 pt-1 border-t border-[#3a506b]/30 text-[11px]" data-testid="chart-legend">
        {data.map((item) => (
          <div key={item.state} className="flex flex-col items-start p-1.5 rounded bg-[#141d36]/60">
            <div className="flex items-center space-x-1.5">
              <span
                className="w-2 h-2 rounded-full shrink-0"
                style={{ backgroundColor: item.color }}
              />
              <span className="text-slate-300 truncate max-w-[80px]" title={item.label}>
                {item.label}
              </span>
            </div>
            <div className="flex items-baseline space-x-1 mt-0.5 pl-3 font-mono">
              <span className="font-bold text-white text-xs">{item.acres}</span>
              <span className="text-[10px] text-slate-400">ac ({item.percentage}%)</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
