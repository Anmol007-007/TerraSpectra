import React from "react";
import { Header } from "./Header";
import { Sidebar } from "./Sidebar";

interface AppLayoutProps {
  children?: React.ReactNode;
  rightPanel?: React.ReactNode;
  bottomBar?: React.ReactNode;
}

export const AppLayout: React.FC<AppLayoutProps> = ({
  children,
  rightPanel,
  bottomBar,
}) => {
  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-[#0b132b] text-slate-100">
      <Header />
      <div className="flex flex-1 flex-col md:flex-row overflow-hidden relative">
        <Sidebar />
        <main
          aria-label="3D Hyperspectral Risk Map Viewport"
          className="flex-1 relative flex flex-col overflow-hidden min-h-0 min-w-0"
        >
          <div className="flex-1 relative min-h-0">{children}</div>
          {bottomBar && (
            <div className="min-h-[5rem] border-t border-[#3a506b] bg-[#141d36]">
              {bottomBar}
            </div>
          )}
        </main>
        {rightPanel}
      </div>
    </div>
  );
};
