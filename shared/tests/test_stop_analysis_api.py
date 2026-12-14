
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import main
from backend.analyzer_manager import AnalyzerManager
from database import workout_repository as repo
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user


def make_landmarks():
    return [
        {"x": 0.5, "y": 0.5, "visibility": 0.99}
        for _ in range(33)
    ]


def test_stop_analysis_flow():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        init_database(test_db)
        migrate_user_auth(test_db)

        user_a = register_user(
            "student_a",
            "PasswordForStudentA123!",
            test_db
        )
        register_user(
            "student_b",
            "PasswordForStudentB123!",
            test_db
        )

        manager = AnalyzerManager()

        with (
            patch.object(main, "DB_PATH", test_db),
            patch.object(repo, "DB_PATH", test_db),
            patch("database.user_auth.DB_PATH", test_db),
            patch.object(main, "analyzer_manager", manager)
        ):
            with TestClient(main.app) as client:
                # 未登入不能結束訓練
                response = client.post(
                    "/my/workouts/1/stop-analysis"
                )
                assert response.status_code == 401

                # A 登入
                response = client.post("/login", json={
                    "username": "student_a",
                    "password": "PasswordForStudentA123!"
                })
                assert response.status_code == 200

                # 建立訓練紀錄
                response = client.post("/my/workouts", json={
                    "completed_sets": 1,
                    "total_reps": 0,
                    "duration_seconds": 0,
                    "error_count": 0
                })
                assert response.status_code == 201
                session_id = response.json()["session_id"]

                start_url = (
                    f"/my/workouts/{session_id}/start-analysis"
                )
                frame_url = (
                    f"/my/workouts/{session_id}/analyze-frame"
                )
                stop_url = (
                    f"/my/workouts/{session_id}/stop-analysis"
                )

                # 開始分析
                assert client.post(start_url).status_code == 200

                # 分析一個模擬影格
                response = client.post(
                    frame_url,
                    json={"landmarks": make_landmarks()}
                )
                assert response.status_code == 200

                # B 不可以結束 A 的分析
                response = client.post("/login", json={
                    "username": "student_b",
                    "password": "PasswordForStudentB123!"
                })
                assert response.status_code == 200
                assert client.post(stop_url).status_code == 404

                # A 重新登入，正常結束分析
                response = client.post("/login", json={
                    "username": "student_a",
                    "password": "PasswordForStudentA123!"
                })
                assert response.status_code == 200

                response = client.post(stop_url)
                assert response.status_code == 200
                assert response.json()["session_id"] == session_id

                # 已結束的分析不能繼續處理影格
                response = client.post(
                    frame_url,
                    json={"landmarks": make_landmarks()}
                )
                assert response.status_code == 409

                # 重複結束也應拒絕
                assert client.post(stop_url).status_code == 409

        # 確認分析器已從記憶體清除
        assert (user_a, session_id) not in manager._analyzers


