"""Uvicorn launch script for the TerraSpectra FastAPI server."""

from __future__ import annotations

import argparse

import uvicorn


def main() -> None:
    """Run the TerraSpectra API server via uvicorn."""
    parser = argparse.ArgumentParser(description="Start TerraSpectra FastAPI server")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Bind host")
    parser.add_argument("--port", type=int, default=8000, help="Bind port")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload")
    args = parser.parse_args()

    uvicorn.run(
        "terraspectra.api.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
