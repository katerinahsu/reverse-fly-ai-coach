
import sqlite3
from contextlib import closing

if __package__:
    from .paths import DB_PATH
else:
    from paths import DB_PATH

if not DB_PATH.is_file():
    raise FileNotFoundError(f"找不到資料庫：{DB_PATH}")

with closing(sqlite3.connect(DB_PATH)) as conn:
    conn.execute("PRAGMA foreign_keys = ON")

    # 檢查目前是否已有 status 欄位
    columns = {
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(exercise_reps)"
        ).fetchall()
    }

    if "status" not in columns:
        with conn:
            # 新增三種判定狀態欄位
            conn.execute("""
                ALTER TABLE exercise_reps
                ADD COLUMN status TEXT
                CHECK (
                    status IN (
                        'correct',
                        'incorrect',
                        'unreadable'
                    )
                )
            """)

            # 將舊紀錄轉換成對應的狀態
            conn.execute("""
                UPDATE exercise_reps
                SET status = CASE
                    WHEN is_correct = 1 THEN 'correct'
                    ELSE 'incorrect'
                END
                WHERE status IS NULL
            """)

        print("✅ status 欄位新增成功！")

    else:
        print("status 欄位已存在，無須重複新增。")

    # 確認新欄位與資料
    columns = conn.execute(
        "PRAGMA table_info(exercise_reps)"
    ).fetchall()

    print("\n更新後的 exercise_reps 欄位：")

    for column in columns:
        print(f"- {column[1]} ({column[2]})")

    results = conn.execute("""
        SELECT status, COUNT(*)
        FROM exercise_reps
        GROUP BY status
    """).fetchall()

    print("\n目前的動作判定統計：")

    for status, count in results:
        print(f"{status}: {count} 筆")

