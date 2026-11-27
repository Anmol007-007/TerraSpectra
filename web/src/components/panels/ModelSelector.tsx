import React from "react";
import type { ModelInfo } from "../../api/endpoints";

interface ModelSelectorProps {
  models: ModelInfo[];
  selectedModelId: string;
  onChange: (modelId: string) => void;
  disabled?: boolean;
}

export const ModelSelector: React.FC<ModelSelectorProps> = ({
  models,
  selectedModelId,
  onChange,
  disabled = false,
}) => {
  return (
    <div className="flex flex-col space-y-1">
      <label
        htmlFor="model-selector"
        className="text-[10px] font-semibold uppercase tracking-wider text-slate-400"
      >
        Forecast Model
      </label>
      <select
        id="model-selector"
        data-testid="model-selector"
        value={selectedModelId}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        className="bg-slate-900 border border-[#3a506b]/70 text-slate-100 text-xs rounded-md px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-[#5bc0be]"
      >
        {models.length === 0 ? (
          <option value={selectedModelId}>{selectedModelId}</option>
        ) : (
          models.map((m) => (
            <option key={m.model_id} value={m.model_id}>
              {m.model_id} ({m.arch} · {m.device})
            </option>
          ))
        )}
      </select>
    </div>
  );
};
