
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


def test_start_analysis_permissions():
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

        # 使用獨立分析器，避免影響正式的分析狀態
        test_manager = AnalyzerManager()

        with (
            patch.object(main, "DB_PATH", test_db),
            patch.object(repo, "DB_PATH", test_db),
            patch("database.user_auth.DB_PATH", test_db),
            patch.object(main, "analyzer_manager", test_manager)
        ):
            with TestClient(main.app) as client:

                # 未登入不能開始分析
                response = client.post(
                    "/my/workouts/1/start-analysis"
                )
                assert response.status_code == 401

                # A 登入
                response = client.post("/login", json={
                    "username": "student_a",
                    "password": "PasswordForStudentA123!"
                })
                assert response.status_code == 200

                # A 建立自己的訓練紀錄
                response = client.post("/my/workouts", json={
                    "completed_sets": 1,
                    "total_reps": 0,
                    "duration_seconds": 0,
                    "error_count": 0
                })
                assert response.status_code == 201

                session_id = response.json()["session_id"]

                # A 可以開始自己的訓練分析
                response = client.post(
                    f"/my/workouts/{session_id}/start-analysis"
                )
                assert response.status_code == 200
                assert response.json()["count"] == 0

                # 重複開始同一訓練應被拒絕
                response = client.post(
                    f"/my/workouts/{session_id}/start-analysis"
                )
                assert response.status_code == 409

                # B 登入
                response = client.post("/login", json={
                    "username": "student_b",
                    "password": "PasswordForStudentB123!"
                })
                assert response.status_code == 200

                # B 不可啟動 A 的訓練分析
                response = client.post(
                    f"/my/workouts/{session_id}/start-analysis"
                )
                assert response.status_code == 404

        # 確認只有 A 的分析器被建立
        assert (user_a, session_id) in test_manager._analyzers
        assert len(test_manager._analyzers) == 1

    print("✅ 開始分析 API 權限測試全部通過！")
