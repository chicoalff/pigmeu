from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.db.connection import connect_to_mongo, disconnect_from_mongo
from src.db.migrations import run_migrations


async def _main() -> None:
    await connect_to_mongo()
    result = await run_migrations()
    print(result)
    await disconnect_from_mongo()


if __name__ == "__main__":
    asyncio.run(_main())
