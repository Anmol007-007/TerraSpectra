import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { CompareMode } from "../types/timeline";

export interface ToastMessage {
  id: string;
  type: "info" | "success" | "warning" | "error";
  message: string;
}

interface UiState {
  theme: "dark" | "light";
  heatmapOpacity: number;
  riskThreshold: number;
  selectedZoneId: string | null;
  selectedAnomalyId: string | null;
  selectedSceneId: string;
  selectedModelId: string;
  selectedDate: string | null;
  compareMode: CompareMode;
  compareDate: string | null;
  swipePosition: number;
  sidebarOpen: boolean;
  analyticsOpen: boolean;
  activeTab: string;
  showUncertainty: boolean;
  toasts: ToastMessage[];
  setTheme: (theme: "dark" | "light") => void;
  toggleTheme: () => void;
  setHeatmapOpacity: (opacity: number) => void;
  setRiskThreshold: (threshold: number) => void;
  setSelectedZoneId: (id: string | null) => void;
  setSelectedAnomalyId: (id: string | null) => void;
  setSelectedSceneId: (id: string) => void;
  setSelectedModelId: (id: string) => void;
  setSelectedDate: (date: string | null) => void;
  setCompareMode: (mode: CompareMode) => void;
  setCompareDate: (date: string | null) => void;
  setSwipePosition: (pos: number) => void;
  toggleSidebar: () => void;
  toggleAnalytics: () => void;
  setAnalyticsOpen: (open: boolean) => void;
  setActiveTab: (tab: string) => void;
  toggleUncertainty: () => void;
  setShowUncertainty: (show: boolean) => void;
  addToast: (message: string, type?: ToastMessage["type"]) => void;
  removeToast: (id: string) => void;
}

export const useUiStore = create<UiState>()(
  persist(
    (set) => ({
      theme: "dark",
      heatmapOpacity: 0.85,
      riskThreshold: 0.5,
      selectedZoneId: null,
      selectedAnomalyId: null,
      selectedSceneId: "farm_001",
      selectedModelId: "hybrid_cnn_vit_v1",
      selectedDate: null,
      compareMode: "off",
      compareDate: null,
      swipePosition: 50,
      sidebarOpen: true,
      analyticsOpen: true,
      activeTab: "overview",
      showUncertainty: false,
      toasts: [],
      setTheme: (theme) => {
        set({ theme });
        if (typeof document !== "undefined") {
          document.documentElement.setAttribute("data-theme", theme);
          if (theme === "dark") {
            document.documentElement.classList.add("dark");
            document.documentElement.classList.remove("light");
          } else {
            document.documentElement.classList.add("light");
            document.documentElement.classList.remove("dark");
          }
        }
      },
      toggleTheme: () =>
        set((state) => {
          const next = state.theme === "dark" ? "light" : "dark";
          if (typeof document !== "undefined") {
            document.documentElement.setAttribute("data-theme", next);
            if (next === "dark") {
              document.documentElement.classList.add("dark");
              document.documentElement.classList.remove("light");
            } else {
              document.documentElement.classList.add("light");
              document.documentElement.classList.remove("dark");
            }
          }
          return { theme: next };
        }),
      setHeatmapOpacity: (opacity) => set({ heatmapOpacity: opacity }),
      setRiskThreshold: (threshold) => set({ riskThreshold: threshold }),
      setSelectedZoneId: (id) => set({ selectedZoneId: id }),
      setSelectedAnomalyId: (id) => set({ selectedAnomalyId: id }),
      setSelectedSceneId: (id) => set({ selectedSceneId: id }),
      setSelectedModelId: (id) => set({ selectedModelId: id }),
      setSelectedDate: (date) => set({ selectedDate: date }),
      setCompareMode: (mode) => set({ compareMode: mode }),
      setCompareDate: (date) => set({ compareDate: date }),
      setSwipePosition: (pos) => set({ swipePosition: Math.max(0, Math.min(100, pos)) }),
      toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
      toggleAnalytics: () => set((state) => ({ analyticsOpen: !state.analyticsOpen })),
      setAnalyticsOpen: (open) => set({ analyticsOpen: open }),
      setActiveTab: (tab) => set({ activeTab: tab }),
      toggleUncertainty: () => set((state) => ({ showUncertainty: !state.showUncertainty })),
      setShowUncertainty: (show) => set({ showUncertainty: show }),
      addToast: (message, type = "info") => {
        const id = Math.random().toString(36).substring(2, 9);
        set((state) => ({
          toasts: [...state.toasts, { id, message, type }],
        }));
        setTimeout(() => {
          set((state) => ({
            toasts: state.toasts.filter((t) => t.id !== id),
          }));
        }, 4000);
      },
      removeToast: (id) =>
        set((state) => ({
          toasts: state.toasts.filter((t) => t.id !== id),
        })),
    }),
    {
      name: "terraspectra-ui-storage",
      partialize: (state) => ({
        theme: state.theme,
        sidebarOpen: state.sidebarOpen,
        analyticsOpen: state.analyticsOpen,
        activeTab: state.activeTab,
        showUncertainty: state.showUncertainty,
      }),
    }
  )
);
