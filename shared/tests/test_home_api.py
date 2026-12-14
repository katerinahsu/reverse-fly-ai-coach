
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import backend.main as main
import database.user_auth as user_auth
import database.user_progress as user_progress

from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user


def test_home_api_requires_login():
    """未登入不能查看個人首頁統計。"""

    with TestClient(main.app) as client:
        response = client.get("/api/home")

    assert response.status_code == 401


def test_home_api_returns_user_stats():
    """登入後應取得目前使用者的統計資料。"""

    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        init_database(test_db)
        migrate_user_auth(test_db)

        register_user(
            "student_a",
            "PasswordForStudentA123!",
            test_db
        )

        with (
            patch.object(user_auth, "DB_PATH", test_db),
            patch.object(user_progress, "DB_PATH", test_db)
        ):
            with TestClient(main.app) as client:

                # 登入測試帳號
                response = client.post("/login", json={
                    "username": "student_a",
                    "password": "PasswordForStudentA123!"
                })
                assert response.status_code == 200

                # 查詢個人首頁
                response = client.get("/api/home")
                assert response.status_code == 200

                data = response.json()
                assert "stats" in data

                stats = data["stats"]

                assert stats["current_streak"] == 0
                assert stats["longest_streak"] == 0
                assert stats["total_training_days"] == 0
                assert stats["total_sessions"] == 0
                assert stats["total_reps"] == 0
