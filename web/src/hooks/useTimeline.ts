import { useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchSceneAnalytics, fetchSceneTimeline } from "../api/endpoints";
import type { SceneTimeline } from "../types/timeline";

export function useTimeline(sceneId: string = "farm_001", activeDate?: string | null) {
  const queryClient = useQueryClient();

  const query = useQuery<SceneTimeline>({
    queryKey: ["timeline", sceneId],
    queryFn: () => fetchSceneTimeline(sceneId),
    staleTime: 60_000,
  });

  // Prefetch adjacent dates' analytics/snapshot data when activeDate changes
  useEffect(() => {
    const points = query.data?.points;
    if (!points || points.length === 0) return;

    const currentIdx = activeDate
      ? points.findIndex((p) => p.date === activeDate)
      : points.length - 1;
    const idx = currentIdx >= 0 ? currentIdx : points.length - 1;

    const adjacentIndices = [idx - 1, idx + 1].filter(
      (i) => i >= 0 && i < points.length
    );

    for (const adjIdx of adjacentIndices) {
      const adjDate = points[adjIdx].date;
      void queryClient.prefetchQuery({
        queryKey: ["scene-date-snapshot", sceneId, adjDate],
        queryFn: () => fetchSceneAnalytics(sceneId),
        staleTime: 60_000,
      });
    }
  }, [query.data, sceneId, activeDate, queryClient]);

  return query;
}
