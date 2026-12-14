
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import backend.main as main
import database.user_auth as user_auth
import database.user_progress as user_progress
import database.workout_repository as repo

from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user


def test_home_stats_are_isolated():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        init_database(test_db)
        migrate_user_auth(test_db)

        register_user(
            "student_a",
            "PasswordForStudentA123!",
            test_db
        )
        register_user(
            "student_b",
            "PasswordForStudentB123!",
            test_db
        )

        with (
            patch.object(user_auth, "DB_PATH", test_db),
            patch.object(user_progress, "DB_PATH", test_db),
            patch.object(repo, "DB_PATH", test_db),
            patch.object(main, "DB_PATH", test_db)
        ):
            with TestClient(main.app) as client:

                # 使用者 A 登入
                response = client.post("/login", json={
                    "username": "student_a",
                    "password": "PasswordForStudentA123!"
                })
                assert response.status_code == 200

                # A 建立一筆有 10 下的訓練
                response = client.post("/my/workouts", json={
                    "completed_sets": 1,
                    "total_reps": 10,
                    "duration_seconds": 60,
                    "error_count": 0
                })
                assert response.status_code == 201

                # A 的首頁統計
                response = client.get("/api/home")
                assert response.status_code == 200

                stats_a = response.json()["stats"]

                assert stats_a["total_sessions"] == 1
                assert stats_a["total_reps"] == 10

                # A 登出
                response = client.post("/logout")
                assert response.status_code == 200

                # 使用者 B 登入
                response = client.post("/login", json={
                    "username": "student_b",
                    "password": "PasswordForStudentB123!"
                })
                assert response.status_code == 200

                # B 尚未訓練，不應看到 A 的資料
                response = client.get("/api/home")
                assert response.status_code == 200

                stats_b = response.json()["stats"]

                assert stats_b["total_sessions"] == 0
                assert stats_b["total_reps"] == 0
