import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
  sectionName?: string;
  onReset?: () => void;
}

interface State {
  hasError: boolean;
  error: Error | null;
  showDetails: boolean;
}

export class ErrorBoundary extends Component<Props, State> {
  public override state: State = {
    hasError: false,
    error: null,
    showDetails: false,
  };

  public static getDerivedStateFromError(error: Error): Partial<State> {
    return { hasError: true, error };
  }

  public override componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error(
      `ErrorBoundary(${this.props.sectionName ?? "root"}) caught an error:`,
      error,
      errorInfo
    );
  }

  private handleReset = () => {
    this.setState({ hasError: false, error: null, showDetails: false });
    this.props.onReset?.();
  };

  private toggleDetails = () => {
    this.setState((prev) => ({ showDetails: !prev.showDetails }));
  };

  public override render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }
      return (
        <div
          role="alert"
          aria-live="assertive"
          data-testid="error-boundary-fallback"
          className="p-6 bg-red-950/80 border border-red-700/60 rounded-xl text-red-200 m-4 space-y-3"
        >
          <div className="flex items-center space-x-2">
            <span aria-hidden="true" className="text-xl">⚠️</span>
            <h3 className="font-bold text-sm text-red-100 uppercase tracking-wider">
              {this.props.sectionName
                ? `${this.props.sectionName} Error`
                : "Visualization Component Error"}
            </h3>
          </div>
          <p className="text-xs text-red-300 font-mono">
            {this.state.error?.message || "An unexpected error occurred in GIS rendering."}
          </p>
          {this.state.showDetails && this.state.error?.stack && (
            <pre
              data-testid="error-boundary-stack"
              className="text-[10px] text-red-200/80 bg-black/30 p-2 rounded overflow-x-auto max-h-32"
            >
              {this.state.error.stack}
            </pre>
          )}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={this.handleReset}
              className="px-3 py-1.5 bg-red-800 hover:bg-red-700 text-white rounded text-xs font-semibold uppercase tracking-wider transition-colors focus:outline-none focus:ring-2 focus:ring-red-400"
            >
              Retry Render
            </button>
            {this.state.error?.stack && (
              <button
                type="button"
                onClick={this.toggleDetails}
                className="px-2.5 py-1.5 bg-red-950 hover:bg-red-900 border border-red-700/60 text-red-200 rounded text-xs transition-colors"
              >
                {this.state.showDetails ? "Hide Details" : "Show Details"}
              </button>
            )}
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
