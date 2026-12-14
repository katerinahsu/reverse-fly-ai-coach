
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import backend.main as main
import database.workout_repository as repo

from backend.analyzer_manager import AnalyzerManager
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user


def test_duplicate_frame_id_api():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        init_database(test_db)
        migrate_user_auth(test_db)

        register_user(
            "student_a",
            "PasswordForStudentA123!",
            test_db
        )

        manager = AnalyzerManager()

        landmarks = [
            {"x": 0.5, "y": 0.5, "visibility": 0.99}
            for _ in range(33)
        ]

        fake_analysis = {
            "side": "left",
            "progress": 0.5,
            "count": 0,
            "completed_rep": False,
            "tracking_interrupted": False,
            "rep_result": None
        }

        with (
            patch.object(main, "DB_PATH", test_db),
            patch.object(repo, "DB_PATH", test_db),
            patch("database.user_auth.DB_PATH", test_db),
            patch.object(main, "analyzer_manager", manager),
            patch(
                "backend.analyzer_manager.SideViewWorkoutAnalyzer.update",
                return_value=fake_analysis
            ),
            patch(
                "backend.analyzer_manager.save_completed_rep",
                return_value=None
            )
        ):
            with TestClient(main.app) as client:
                # 登入
                response = client.post("/login", json={
                    "username": "student_a",
                    "password": "PasswordForStudentA123!"
                })
                assert response.status_code == 200

                # 建立訓練
                response = client.post("/my/workouts", json={
                    "completed_sets": 1,
                    "total_reps": 0,
                    "duration_seconds": 60,
                    "error_count": 0
                })
                assert response.status_code == 201
                session_id = response.json()["session_id"]

                # 啟動分析
                response = client.post(
                    f"/my/workouts/{session_id}/start-analysis"
                )
                assert response.status_code == 200

                url = f"/my/workouts/{session_id}/analyze-frame"

                # 第一次傳送 frame_id=1，應成功
                response = client.post(url, json={
                    "landmarks": landmarks,
                    "frame_id": 1
                })
                assert response.status_code == 200

                # 重複傳送 frame_id=1，應拒絕
                response = client.post(url, json={
                    "landmarks": landmarks,
                    "frame_id": 1
                })
                assert response.status_code == 422
                assert response.json()["detail"] == (
                    "影格重複或順序過期"
                )

                # 較新的 frame_id=2，應成功
                response = client.post(url, json={
                    "landmarks": landmarks,
                    "frame_id": 2
                })
                assert response.status_code == 200
