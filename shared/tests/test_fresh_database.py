
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing

from database.init_db import init_database

# 建立暫存資料夾，測試結束後自動清除
with tempfile.TemporaryDirectory() as temp_dir:

    test_db = Path(temp_dir) / "test_workout.db"

    # 從零建立一個全新的 SQLite 資料庫
    init_database(test_db)

    with closing(sqlite3.connect(test_db)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        # 檢查資料表
        tables = {
            row[0]
            for row in conn.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
            """).fetchall()
        }

        expected_tables = {
            "users",
            "workout_sessions",
            "exercise_reps",
            "exercise_errors"
        }


        print("預期資料表：", sorted(expected_tables))
        print("實際資料表：", sorted(tables))

        assert expected_tables.issubset(tables)

        # 檢查 rep_id 欄位
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(exercise_errors)"
            ).fetchall()
        }

        assert "rep_id" in columns

        # 確認 exercise_reps 包含 status 欄位
        rep_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(exercise_reps)"
            ).fetchall()
        }

        assert "status" in rep_columns

        # 確認資料表結構具有三種狀態限制
        create_sql = conn.execute("""
            SELECT sql
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'exercise_reps'
        """).fetchone()[0]

        for status in ("correct", "incorrect", "unreadable"):
            assert f"'{status}'" in create_sql

        print("✅ status 欄位與三種狀態限制存在！")


        # 檢查 rep_id 的外鍵關聯
        foreign_keys = conn.execute(
            "PRAGMA foreign_key_list(exercise_errors)"
        ).fetchall()

        assert any(
            fk[2] == "exercise_reps"
            and fk[3] == "rep_id"
            and fk[4] == "rep_id"
            for fk in foreign_keys
        )

        print("✅ 四張資料表建立成功！")
        print("✅ rep_id 欄位存在！")
        print("✅ rep_id 外鍵關聯正確！")

print("✅ 全新資料庫初始化測試通過！")
