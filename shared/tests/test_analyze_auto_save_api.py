
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import main
from backend.analyzer_manager import AnalyzerManager
from analysis.side_view_workout_analyzer import (
    SideViewWorkoutAnalyzer
)
from database import workout_repository as repo
from database.init_db import init_database
from database.migrate_add_user_auth import migrate_user_auth
from database.user_auth import register_user


def test_analyze_frame_auto_saves_to_database():
    with tempfile.TemporaryDirectory() as temp_dir:
        test_db = Path(temp_dir) / "test_workout.db"

        init_database(test_db)
        migrate_user_auth(test_db)

        user_id = register_user(
            "student_a",
            "PasswordForStudentA123!",
            test_db
        )

        manager = AnalyzerManager()

        # 模擬分析器完成一次正確動作
        fake_analysis = {
            "side": "left",
            "progress": 0.0,
            "count": 1,
            "completed_rep": True,
            "tracking_interrupted": False,
            "rep_result": {
                "rep_number": 1,
                "status": "correct",
                "errors": [],
                "valid_ratio": 1.0
            }
        }

        landmarks = [
            {"x": 0.5, "y": 0.5, "visibility": 0.99}
            for _ in range(33)
        ]

        with (
            patch.object(main, "DB_PATH", test_db),
            patch.object(repo, "DB_PATH", test_db),
            patch("database.user_auth.DB_PATH", test_db),
            patch("database.user_progress.DB_PATH", test_db),
            patch.object(main, "analyzer_manager", manager),
            patch.object(
                SideViewWorkoutAnalyzer,
                "update",
                return_value=fake_analysis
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
                    "total_reps": 1,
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

                # 呼叫真正的 analyze-frame API
                response = client.post(
                    f"/my/workouts/{session_id}/analyze-frame",
                    json={"landmarks": landmarks}
                )
                assert response.status_code == 200
                assert response.json()["analysis"]["completed_rep"]
                assert isinstance(
                    response.json()["analysis"]["saved_rep_id"],
                    int
                )

                # 查詢歷史圖表，確認資料更新
                response = client.get("/my/chart-data")
                assert response.status_code == 200

                chart = response.json()["chart_data"]

                assert chart["datasets"]["accuracy"] == [100.0]
                assert chart["datasets"]["error_rate"] == [0.0]
                assert chart["datasets"]["total_reps"] == [1]

        # 最後確認 SQLite 真的有動作紀錄
        with closing(sqlite3.connect(test_db)) as conn:
            reps = conn.execute("""
                SELECT rep_number, status
                FROM exercise_reps
                WHERE session_id = ?
            """, (session_id,)).fetchall()

        assert reps == [(1, "correct")]

    print("✅ 逐影格分析、自動儲存及歷史成績整合成功！")
