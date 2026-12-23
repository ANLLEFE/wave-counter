"""Run the local server with a shutdown signal usable from another Windows terminal."""

import asyncio
import sys
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
STOP_FILE = ROOT / ".tooling" / "dev-server" / "stop"


async def serve() -> None:
    sys.path.insert(0, str(ROOT))
    server = uvicorn.Server(
        uvicorn.Config(
            "wavecounter.app:create_app",
            factory=True,
            host="127.0.0.1",
            port=8000,
            access_log=False,
            timeout_graceful_shutdown=5,
        )
    )

    async def watch_for_stop() -> None:
        while not STOP_FILE.exists():
            await asyncio.sleep(0.25)
        server.should_exit = True

    async with asyncio.TaskGroup() as tasks:
        watcher = tasks.create_task(watch_for_stop())
        try:
            await server.serve()
        finally:
            watcher.cancel()


if __name__ == "__main__":
    asyncio.run(serve())
