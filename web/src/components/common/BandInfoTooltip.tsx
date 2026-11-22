import React, { useState } from "react";

interface BandInfoTooltipProps {
  wavelengthNm: number;
  indicator: string;
  description: string;
  children: React.ReactNode;
}

export const BandInfoTooltip: React.FC<BandInfoTooltipProps> = ({
  wavelengthNm,
  indicator,
  description,
  children,
}) => {
  const [visible, setVisible] = useState(false);

  return (
    <div
      className="relative inline-block cursor-help"
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      data-testid="band-info-tooltip-trigger"
    >
      {children}
      {visible && (
        <div
          data-testid="band-info-tooltip-content"
          className="absolute z-50 bottom-full left-1/2 -translate-x-1/2 mb-2 w-56 p-2.5 bg-[#0b132b] border border-[#3a506b] rounded-lg shadow-xl text-left pointer-events-none"
        >
          <div className="flex items-center justify-between border-b border-slate-700 pb-1 mb-1.5">
            <span className="text-[11px] font-bold text-[#5bc0be]">{wavelengthNm} nm</span>
            <span className="text-[9px] uppercase tracking-wider text-slate-400">{indicator}</span>
          </div>
          <p className="text-[10px] text-slate-300 leading-relaxed">{description}</p>
          <div className="absolute top-full left-1/2 -translate-x-1/2 -mt-px border-4 border-transparent border-t-[#0b132b]" />
        </div>
      )}
    </div>
  );
};
