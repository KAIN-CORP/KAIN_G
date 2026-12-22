"""Launcher for the PROJECT EVOLIFE FastAPI backend & simulation service."""
from __future__ import annotations

import argparse
import uvicorn
from backend.api.app import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch PROJECT EVOLIFE Backend")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--paused", action="store_true", help="Start simulation paused")
    args = parser.parse_args()

    app = create_app(auto_start=not args.paused)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
