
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
    """建立 33 個模擬 MediaPipe 關鍵點。"""
    return [
        {
            "x": 0.5,
            "y": 0.5,
            "visibility": 0.99
        }
        for _ in range(33)
    ]


def test_analyze_frame_api():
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

        # 使用獨立分析器和測試資料庫
        test_manager = AnalyzerManager()

        with (
            patch.object(main, "DB_PATH", test_db),
            patch.object(repo, "DB_PATH", test_db),
            patch("database.user_auth.DB_PATH", test_db),
            patch.object(main, "analyzer_manager", test_manager)
        ):
            with TestClient(main.app) as client:

                # 未登入不可分析
                response = client.post(
                    "/my/workouts/1/analyze-frame",
                    json={"landmarks": make_landmarks()}
                )
                assert response.status_code == 401

                # A 登入並建立訓練
                response = client.post("/login", json={
                    "username": "student_a",
                    "password": "PasswordForStudentA123!"
                })
                assert response.status_code == 200

                response = client.post(
                    "/my/workouts",
                    json={
                        "completed_sets": 1,
                        "total_reps": 0,
                        "duration_seconds": 0,
                        "error_count": 0
                    }
                )
                assert response.status_code == 201

                session_id = response.json()["session_id"]
                url = f"/my/workouts/{session_id}/analyze-frame"

                # 尚未開始分析時，應回傳 409
                response = client.post(
                    url,
                    json={"landmarks": make_landmarks()}
                )
                assert response.status_code == 409

                # A 開始分析
                response = client.post(
                    f"/my/workouts/{session_id}/start-analysis"
                )
                assert response.status_code == 200

                # 正常傳送 33 個關鍵點
                response = client.post(
                    url,
                    json={"landmarks": make_landmarks()}
                )
                assert response.status_code == 200

                analysis = response.json()["analysis"]
                assert analysis["count"] == 0
                assert analysis["completed_rep"] is False
                assert "progress" in analysis
                assert "rep_result" in analysis

                # 關鍵點數量錯誤，應回傳 422
                response = client.post(
                    url,
                    json={"landmarks": make_landmarks()[:20]}
                )
                assert response.status_code == 422

                # B 登入，不能分析 A 的訓練
                response = client.post("/login", json={
                    "username": "student_b",
                    "password": "PasswordForStudentB123!"
                })
                assert response.status_code == 200

                response = client.post(
                    url,
                    json={"landmarks": make_landmarks()}
                )
                assert response.status_code == 404

    print("✅ 逐影格分析 API 測試全部通過！")
