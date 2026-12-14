
import sqlite3
from pathlib import Path

# 取得資料庫檔案位置
DB_PATH = Path(__file__).resolve().parent / "workout.db"

# 避免連錯資料庫時自動建立新的空白檔案
if not DB_PATH.is_file():
    raise FileNotFoundError(f"找不到資料庫：{DB_PATH}")

# 連接現有的資料庫
with sqlite3.connect(DB_PATH) as conn:

    # 查詢資料庫內所有資料表
    cursor = conn.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """)

    tables = [row[0] for row in cursor.fetchall()]

    print("目前資料庫中的資料表：")

    for table in tables:
        print(f"\n資料表：{table}")

        # 顯示這張資料表的所有欄位
        columns = conn.execute(
            f'PRAGMA table_info("{table}")'
        ).fetchall()

        for column in columns:
            print(f"  - {column[1]} ({column[2]})")


# 確認預期的四張資料表是否齊全
expected = {
    "users",
    "workout_sessions",
    "exercise_errors",
    "exercise_reps"
}

if expected.issubset(set(tables)):
    print("\n✅ 四張資料表皆建立成功！")
else:
    print("\n❌ 缺少資料表：", expected - set(tables))
