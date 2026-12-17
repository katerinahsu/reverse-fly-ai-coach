"""Resolve once per process. Never depend on cwd or a checkout location."""
import os
import sys
from pathlib import Path


def database_path():
    configured = os.environ.get("DATABASE_PATH")
    if configured is not None:
        path = Path(configured).expanduser()
        if not path.is_absolute():
            raise ValueError("DATABASE_PATH 必須是 SQLite 檔案的絕對路徑")
        return path.resolve()

    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return root / "ReverseFlyAI" / "data" / "workout.db"
    root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "ReverseFlyAI" / "data" / "workout.db"


# Legacy test scripts can write at import time. Run them via pytest's conftest.
if Path(sys.argv[0]).stem.startswith("test_") and Path(sys.argv[0]).suffix == ".py":
    raise RuntimeError("請用 python -m pytest 執行測試以隔離 SQLite")

DB_PATH = database_path()
