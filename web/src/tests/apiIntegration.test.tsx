import React from "react";
import { describe, it, expect, beforeAll, afterAll, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { setupServer } from "msw/node";
import { http, HttpResponse } from "msw";
import { handlers, resetMswState } from "./mocks/handlers";
import { InferenceControls } from "../components/panels/InferenceControls";
import { useUiStore } from "../store/uiStore";

const server = setupServer(...handlers);

beforeAll(() => server.listen({ onUnhandledRequest: "bypass" }));
afterEach(() => {
  server.resetHandlers();
  resetMswState();
});
afterAll(() => server.close());

function renderWithQuery(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

describe("API Integration (MSW + InferenceControls)", () => {
  it("loads scenes and models, runs 21-day prediction, and polls job to completion", async () => {
    useUiStore.setState({ selectedSceneId: "farm_001", selectedModelId: "hybrid_cnn_vit_v1" });
    let completedScene: string | null = null;

    renderWithQuery(
      <InferenceControls
        onPredictionComplete={(res) => {
          completedScene = res.scene_id;
        }}
      />
    );

    // Wait for SceneSelector and ModelSelector options from MSW
    const sceneSelect = (await screen.findByTestId("scene-selector")) as HTMLSelectElement;
    await waitFor(() => {
      expect(sceneSelect.options.length).toBeGreaterThanOrEqual(2);
    });

    const modelSelect = (await screen.findByTestId("model-selector")) as HTMLSelectElement;
    await waitFor(() => {
      expect(modelSelect.options.length).toBeGreaterThanOrEqual(2);
    });

    // Trigger prediction
    const runBtn = screen.getByTestId("run-prediction-btn");
    fireEvent.click(runBtn);

    // Progress UI appears and completes
    expect(await screen.findByTestId("prediction-progress")).toBeInTheDocument();
    await waitFor(
      () => {
        expect(screen.getByTestId("prediction-progress").textContent).toContain("succeeded");
        expect(completedScene).toBe("farm_001");
      },
      { timeout: 4000 }
    );
  });

  it("displays API error banner when POST /v1/predict returns an error", async () => {
    server.use(
      http.post("http://localhost:8000/v1/predict", () => {
        return HttpResponse.json(
          { error: { code: "SCENE_NOT_FOUND", message: "Scene farm_999 not found" } },
          { status: 404 }
        );
      })
    );

    renderWithQuery(<InferenceControls />);
    const runBtn = await screen.findByTestId("run-prediction-btn");
    fireEvent.click(runBtn);

    const errBanner = await screen.findByTestId("api-error-banner");
    expect(errBanner).toBeInTheDocument();
    expect(errBanner.textContent).toContain("Scene farm_999 not found");
  });
});
