"""Launch the integrated UI from a checkout or standalone ZIP."""
import os
from pathlib import Path
import secrets
import sys


def main():
    project = Path(__file__).resolve().parents[1]
    shared = project / "shared"

    if not shared.is_dir():
        shared = project.parent / "shared"

    sys.path[:0] = [str(shared), str(shared / "frontend"), str(project)]

    is_render = os.getenv("RENDER") == "true"

    if is_render:
        if not os.getenv("SESSION_SECRET"):
            raise RuntimeError("SESSION_SECRET is required on Render")

        os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", "2073600")

    else:
        os.environ.setdefault("SESSION_SECRET", secrets.token_urlsafe(48))

    import uvicorn
    from database.init_db import init_database
    from database.migrate_add_user_auth import migrate_user_auth
    from integration_app import app

    init_database()
    migrate_user_auth()

    host = "0.0.0.0" if is_render else "127.0.0.1"
    port = int(os.getenv("PORT", "8003")) if is_render else 8003

    uvicorn.run(app, host=host, port=port, workers=1)


if __name__ == "__main__":
    main()