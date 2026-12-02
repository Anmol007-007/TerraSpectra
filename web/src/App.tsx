import React, { Suspense, lazy } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { queryClient } from "./api/queryClient";
import { AppLayout } from "./components/AppLayout";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { ToastContainer } from "./components/Toast";

const MapContainer = lazy(() =>
  import("./components/MapContainer").then((m) => ({ default: m.MapContainer }))
);
const RightSidebar = lazy(() =>
  import("./components/layout/RightSidebar").then((m) => ({ default: m.RightSidebar }))
);
const TimelineSlider = lazy(() =>
  import("./components/timeline/TimelineSlider").then((m) => ({ default: m.TimelineSlider }))
);

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <ErrorBoundary sectionName="Application">
        <AppLayout
          rightPanel={
            <ErrorBoundary sectionName="Analytics Panel">
              <Suspense
                fallback={
                  <div className="w-80 h-full bg-[#141d36] animate-pulse" aria-busy="true" />
                }
              >
                <RightSidebar />
              </Suspense>
            </ErrorBoundary>
          }
          bottomBar={
            <ErrorBoundary sectionName="Timeline">
              <Suspense
                fallback={
                  <div className="w-full h-20 bg-[#141d36] animate-pulse" aria-busy="true" />
                }
              >
                <TimelineSlider />
              </Suspense>
            </ErrorBoundary>
          }
        >
          <ErrorBoundary sectionName="3D Map">
            <Suspense
              fallback={
                <div className="w-full h-full bg-[#0b132b] animate-pulse" aria-busy="true" />
              }
            >
              <MapContainer />
            </Suspense>
          </ErrorBoundary>
          <ToastContainer />
        </AppLayout>
      </ErrorBoundary>
    </QueryClientProvider>
  );
};

export default App;
