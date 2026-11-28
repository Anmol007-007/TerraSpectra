import React from "react";

export const TimelineSkeleton: React.FC = () => {
  return (
    <div
      className="h-full w-full px-4 flex items-center gap-4 animate-pulse"
      data-testid="timeline-skeleton"
      aria-busy="true"
      aria-label="Loading timeline"
    >
      <div className="h-8 w-8 rounded-full bg-[#3a506b]/60" />
      <div className="h-7 w-14 rounded bg-[#3a506b]/60" />
      <div className="flex-1 flex flex-col gap-2">
        <div className="h-2 w-full rounded bg-[#3a506b]/60" />
        <div className="flex justify-between">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-3 w-12 rounded bg-[#3a506b]/40" />
          ))}
        </div>
      </div>
      <div className="h-8 w-36 rounded bg-[#3a506b]/60" />
    </div>
  );
};
