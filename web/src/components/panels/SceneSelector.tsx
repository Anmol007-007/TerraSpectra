import React from "react";
import type { SceneSummary } from "../../api/endpoints";

interface SceneSelectorProps {
  scenes: SceneSummary[];
  selectedSceneId: string;
  onChange: (sceneId: string) => void;
  disabled?: boolean;
}

export const SceneSelector: React.FC<SceneSelectorProps> = ({
  scenes,
  selectedSceneId,
  onChange,
  disabled = false,
}) => {
  return (
    <div className="flex flex-col space-y-1">
      <label
        htmlFor="scene-selector"
        className="text-[10px] font-semibold uppercase tracking-wider text-slate-400"
      >
        Satellite Scene
      </label>
      <select
        id="scene-selector"
        data-testid="scene-selector"
        value={selectedSceneId}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        className="bg-slate-900 border border-[#3a506b]/70 text-slate-100 text-xs rounded-md px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-[#5bc0be]"
      >
        {scenes.length === 0 ? (
          <option value={selectedSceneId}>{selectedSceneId}</option>
        ) : (
          scenes.map((s) => (
            <option key={s.scene_id} value={s.scene_id}>
              {s.scene_id} ({s.acquired_date} · {s.bands}b)
            </option>
          ))
        )}
      </select>
    </div>
  );
};
