
import sqlite3
from contextlib import closing
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import main
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user
from database import workout_repository as repo


def test_workout_permissions():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        # 建立獨立的測試資料庫
        init_database(test_db)
        migrate_user_auth(test_db)

        # 建立兩個測試帳號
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

        # 暫時將程式指向測試資料庫
        with (
            patch.object(main, "DB_PATH", test_db),
            patch.object(repo, "DB_PATH", test_db),
            patch(
                "database.user_auth.DB_PATH",
                test_db
            )
        ):
            with TestClient(main.app) as client:

                # A 登入
                response = client.post("/login", json={
                    "username": "student_a",
                    "password": "PasswordForStudentA123!"
                })
                assert response.status_code == 200

                # A 建立自己的訓練紀錄
                response = client.post(
                    "/my/workouts",
                    json={
                        "completed_sets": 1,
                        "total_reps": 2,
                        "duration_seconds": 60,
                        "error_count": 0
                    }
                )
                assert response.status_code == 201
                session_id = response.json()["session_id"]

                # A 可以儲存自己的動作結果
                response = client.post(
                    f"/my/workouts/{session_id}/reps",
                    json={
                        "rep_number": 1,
                        "status": "correct",
                        "errors": []
                    }
                )
                assert response.status_code == 201

                # 切換成 B 帳號
                response = client.post("/login", json={
                    "username": "student_b",
                    "password": "PasswordForStudentB123!"
                })
                assert response.status_code == 200

                # B 不可以修改 A 的訓練紀錄
                response = client.post(
                    f"/my/workouts/{session_id}/reps",
                    json={
                        "rep_number": 2,
                        "status": "incorrect",
                        "errors": ["elbow_too_bent"]
                    }
                )

                assert response.status_code == 404

        # 確認資料庫沒有被 B 寫入
        with closing(sqlite3.connect(test_db)) as conn:
            rows = conn.execute("""
                SELECT rep_number, status
                FROM exercise_reps
                WHERE session_id = ?
                ORDER BY rep_number
            """, (session_id,)).fetchall()

        assert rows == [(1, "correct")]


