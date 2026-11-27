/**
 * React Query polling hook for asynchronous prediction jobs.
 */

import { useQuery } from "@tanstack/react-query";
import {
  fetchJobResult,
  fetchJobStatus,
  type JobStatusResponse,
  type PredictResultResponse,
} from "../api/endpoints";

export function useJobPolling(jobId: string | null, pollIntervalMs: number = 400) {
  const statusQuery = useQuery<JobStatusResponse>({
    queryKey: ["job-status", jobId],
    queryFn: () => fetchJobStatus(jobId as string),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      if (query.state.status === "error") {
        return false;
      }
      const st = query.state.data?.status;
      if (st === "succeeded" || st === "failed" || st === "cancelled") {
        return false;
      }
      return pollIntervalMs;
    },
  });

  const isSucceeded = statusQuery.data?.status === "succeeded";

  const resultQuery = useQuery<PredictResultResponse>({
    queryKey: ["job-result", jobId],
    queryFn: () => fetchJobResult(jobId as string),
    enabled: Boolean(jobId) && isSucceeded,
  });

  return {
    jobStatus: statusQuery.data,
    isPolling:
      Boolean(jobId) &&
      (!statusQuery.data ||
        statusQuery.data.status === "queued" ||
        statusQuery.data.status === "running"),
    isSucceeded,
    isFailed: statusQuery.data?.status === "failed" || statusQuery.isError || resultQuery.isError,
    error: statusQuery.data?.error || statusQuery.error || resultQuery.error,
    result: resultQuery.data,
    refetchStatus: statusQuery.refetch,
  };
}
