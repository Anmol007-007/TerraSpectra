import { useEffect } from "react";
import { useUiStore } from "../store/uiStore";

/**
 * Global keyboard shortcuts hook for GIS dashboard navigation.
 * - '1', '2', '3': Switch tabs (Overview, Risk Zones, Spectral)
 * - 'u': Toggle Uncertainty Layer
 * - 't': Toggle Dark/Light Theme
 * - 'Escape': Clear active selection (Zone / Anomaly)
 */
export function useKeyboardShortcuts(): void {
  const {
    setActiveTab,
    toggleUncertainty,
    toggleTheme,
    setSelectedZoneId,
    setSelectedAnomalyId,
  } = useUiStore();

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Guard against modifier combinations (e.g. Ctrl+T, Ctrl+U, Cmd+1)
      if (e.ctrlKey || e.metaKey || e.altKey) {
        return;
      }

      // Ignore key events when typing inside inputs, textareas, or contentEditable
      if (
        e.target instanceof HTMLInputElement ||
        e.target instanceof HTMLTextAreaElement ||
        e.target instanceof HTMLSelectElement ||
        (e.target as HTMLElement)?.isContentEditable
      ) {
        return;
      }

      switch (e.key) {
        case "1":
          setActiveTab("overview");
          break;
        case "2":
          setActiveTab("zones");
          break;
        case "3":
          setActiveTab("anomalies");
          break;
        case "u":
        case "U":
          toggleUncertainty();
          break;
        case "t":
        case "T":
          toggleTheme();
          break;
        case "Escape":
          setSelectedZoneId(null);
          setSelectedAnomalyId(null);
          break;
        default:
          break;
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [setActiveTab, toggleUncertainty, toggleTheme, setSelectedZoneId, setSelectedAnomalyId]);
}
