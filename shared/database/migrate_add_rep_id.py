
import sqlite3

if __package__:
    from .paths import DB_PATH
else:
    from paths import DB_PATH

if not DB_PATH.is_file():
    raise FileNotFoundError(f"找不到資料庫：{DB_PATH}")

with sqlite3.connect(DB_PATH) as conn:
    conn.execute("PRAGMA foreign_keys = ON")

    # 檢查 exercise_errors 現有的欄位
    columns = conn.execute(
        "PRAGMA table_info(exercise_errors)"
    ).fetchall()

    column_names = [column[1] for column in columns]

    # 如果還沒有 rep_id，才新增欄位
    if "rep_id" not in column_names:
        conn.execute("""
            ALTER TABLE exercise_errors
            ADD COLUMN rep_id INTEGER
            REFERENCES exercise_reps(rep_id)
        """)

        conn.commit()
        print("✅ rep_id 欄位新增成功！")
    else:
        print("rep_id 欄位已存在，無須重複新增。")

    # 再次確認欄位
    columns = conn.execute(
        "PRAGMA table_info(exercise_errors)"
    ).fetchall()

    print("\n更新後的 exercise_errors 欄位：")

    for column in columns:
        print(f"- {column[1]} ({column[2]})")
