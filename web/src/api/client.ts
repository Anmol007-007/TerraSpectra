import { env } from "../utils/env";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export interface ApiClientOptions extends RequestInit {
  timeoutMs?: number;
  retries?: number;
  retryDelayMs?: number;
}

export async function apiClient<T>(
  endpoint: string,
  options?: ApiClientOptions,
): Promise<T> {
  const url = `${env.apiBaseUrl}${endpoint}`;
  const timeoutMs = options?.timeoutMs ?? 10000;
  const method = (options?.method ?? "GET").toUpperCase();
  const isIdempotent = method === "GET" || method === "HEAD";
  const maxRetries = options?.retries ?? (isIdempotent ? 2 : 0);
  const retryDelay = options?.retryDelayMs ?? 300;
  const isFormData = typeof FormData !== "undefined" && options?.body instanceof FormData;

  let attempt = 0;

  while (attempt <= maxRetries) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const headers: Record<string, string> = {
        ...(isFormData ? {} : { "Content-Type": "application/json" }),
        ...(options?.headers as Record<string, string> | undefined),
      };

      const response = await fetch(url, {
        ...options,
        signal: controller.signal,
        headers,
      });

      clearTimeout(timer);

      if (!response.ok) {
        let errorData = { code: "UNKNOWN_ERROR", message: response.statusText };
        try {
          const parsed = (await response.json()) as {
            code?: string;
            message?: string;
            error?: { code?: string; message?: string };
          };
          if (parsed.error) {
            errorData = {
              code: parsed.error.code ?? "API_ERROR",
              message: parsed.error.message ?? response.statusText,
            };
          } else if (parsed.code || parsed.message) {
            errorData = {
              code: parsed.code ?? "API_ERROR",
              message: parsed.message ?? response.statusText,
            };
          }
        } catch {
          // Keep statusText fallback
        }
        throw new ApiError(response.status, errorData.code, errorData.message);
      }

      return (await response.json()) as T;
    } catch (err: unknown) {
      clearTimeout(timer);
      attempt++;

      if (attempt > maxRetries || (err instanceof ApiError && err.status >= 400 && err.status < 500 && err.status !== 429)) {
        if (err instanceof ApiError) {
          throw err;
        }
        if (err instanceof Error && err.name === "AbortError") {
          throw new ApiError(408, "TIMEOUT", `Request to ${endpoint} timed out after ${timeoutMs}ms`);
        }
        throw new ApiError(0, "NETWORK_ERROR", err instanceof Error ? err.message : String(err));
      }

      // Exponential backoff wait
      await new Promise((resolve) => setTimeout(resolve, retryDelay * Math.pow(2, attempt - 1)));
    }
  }

  throw new ApiError(0, "NETWORK_ERROR", "Request failed after all retries");
}
