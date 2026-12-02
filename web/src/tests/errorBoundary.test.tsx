import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { ErrorBoundary } from "../components/ErrorBoundary";

function Boom({ shouldThrow }: { shouldThrow: boolean }) {
  if (shouldThrow) {
    throw new Error("Simulated WebGL context lost");
  }
  return <div data-testid="healthy-child">Rendered OK</div>;
}

describe("ErrorBoundary", () => {
  it("renders fallback alert on error, toggles stack details, and resets", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    const onReset = vi.fn();
    let shouldThrow = true;

    const { rerender } = render(
      <ErrorBoundary sectionName="3D Map" onReset={onReset}>
        <Boom shouldThrow={shouldThrow} />
      </ErrorBoundary>
    );

    const alert = screen.getByRole("alert");
    expect(alert).toBeInTheDocument();
    expect(alert).toHaveTextContent("3D Map Error");
    expect(alert).toHaveTextContent("Simulated WebGL context lost");

    const detailsBtn = screen.getByRole("button", { name: /show details/i });
    fireEvent.click(detailsBtn);
    expect(screen.getByTestId("error-boundary-stack")).toBeInTheDocument();

    shouldThrow = false;
    rerender(
      <ErrorBoundary sectionName="3D Map" onReset={onReset}>
        <Boom shouldThrow={false} />
      </ErrorBoundary>
    );
    fireEvent.click(screen.getByRole("button", { name: /retry render/i }));
    expect(onReset).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("healthy-child")).toBeInTheDocument();

    spy.mockRestore();
  });
});
