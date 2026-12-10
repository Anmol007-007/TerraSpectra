import React, { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  fetchModels,
  fetchScenes,
  startPrediction,
  type PredictResultResponse,
} from "../../api/endpoints";
import { useJobPolling } from "../../hooks/useJobPolling";
import { useUiStore } from "../../store/uiStore";
import { SceneSelector } from "./SceneSelector";
import { ModelSelector } from "./ModelSelector";

interface InferenceControlsProps {
  onPredictionComplete?: (result: PredictResultResponse) => void;
}

export const InferenceControls: React.FC<InferenceControlsProps> = ({
  onPredictionComplete,
}) => {
  const {
    selectedSceneId,
    setSelectedSceneId,
    selectedModelId,
    setSelectedModelId,
    riskThreshold,
    addToast,
  } = useUiStore();

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  const scenesQuery = useQuery({
    queryKey: ["api-scenes"],
    queryFn: () => fetchScenes(),
    retry: 1,
  });

  const modelsQuery = useQuery({
    queryKey: ["api-models"],
    queryFn: () => fetchModels(),
    retry: 1,
  });

  const polling = useJobPolling(activeJobId);

  const predictMutation = useMutation({
    mutationFn: () =>
      startPrediction({
        scene_id: selectedSceneId,
        model_id: selectedModelId,
        horizon_days: 21,
        threshold: riskThreshold,
      }),
    onSuccess: (accepted) => {
      setApiError(null);
      setActiveJobId(accepted.job_id);
      addToast(`Prediction job ${accepted.job_id} queued`, "info");
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : "Failed to submit prediction job";
      setApiError(msg);
      addToast(msg, "error");
    },
  });

  React.useEffect(() => {
    if (polling.isSucceeded && polling.result) {
      onPredictionComplete?.(polling.result);
    }
  }, [polling.isSucceeded, polling.result, onPredictionComplete]);

  const pollingErrorMsg =
    typeof polling.error === "string"
      ? polling.error
      : polling.error instanceof Error
        ? polling.error.message
        : null;

  const combinedError =
    apiError ||
    (polling.isFailed ? pollingErrorMsg : null) ||
    (scenesQuery.isError && scenesQuery.error instanceof Error ? scenesQuery.error.message : null);

  const progressPct = Math.round((polling.jobStatus?.progress ?? 0) * 100);
  const isBusy = predictMutation.isPending || polling.isPolling;

  return (
    <div
      className="p-3 bg-[#141d36]/80 border border-[#3a506b]/50 rounded-lg space-y-2.5"
      data-testid="inference-controls"
    >
      <div className="grid grid-cols-2 gap-2">
        <SceneSelector
          scenes={scenesQuery.data?.items ?? []}
          selectedSceneId={selectedSceneId}
          onChange={setSelectedSceneId}
          disabled={isBusy}
        />
        <ModelSelector
          models={modelsQuery.data ?? []}
          selectedModelId={selectedModelId}
          onChange={setSelectedModelId}
          disabled={isBusy}
        />
      </div>

      <button
        type="button"
        data-testid="run-prediction-btn"
        onClick={() => predictMutation.mutate()}
        disabled={isBusy}
        className="w-full py-1.5 px-3 rounded-md text-xs font-semibold bg-[#5bc0be] hover:bg-[#4ea9a7] disabled:opacity-50 text-slate-950 transition flex items-center justify-center gap-1.5"
      >
        <span>{isBusy ? "⏳ Running Forecast..." : "▶ Run 21-Day Prediction"}</span>
      </button>

      {/* Progress Bar UI */}
      {activeJobId && (
        <div className="space-y-1" data-testid="prediction-progress">
          <div className="flex justify-between text-[10px] text-slate-300 font-mono">
            <span>
              Job: {activeJobId} ({polling.jobStatus?.status ?? "queued"})
            </span>
            <span>{progressPct}%</span>
          </div>
          <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all duration-300 ${
                polling.isFailed
                  ? "bg-red-500"
                  : polling.isSucceeded
                    ? "bg-emerald-500"
                    : "bg-[#5bc0be]"
              }`}
              style={{ width: `${Math.max(5, progressPct)}%` }}
            />
          </div>
        </div>
      )}

      {/* API Error Handling UX */}
      {combinedError && (
        <div
          role="alert"
          data-testid="api-error-banner"
          className="p-2 rounded bg-red-950/60 border border-red-500/50 text-[11px] text-red-200 flex items-center justify-between gap-2"
        >
          <span className="truncate">{combinedError}</span>
          <button
            type="button"
            onClick={() => {
              setApiError(null);
              void scenesQuery.refetch();
              void modelsQuery.refetch();
            }}
            className="px-1.5 py-0.5 rounded bg-red-800/70 hover:bg-red-700 text-[10px] font-semibold shrink-0"
          >
            Dismiss
          </button>
        </div>
      )}
    </div>
  );
};
