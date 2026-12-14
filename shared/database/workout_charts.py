
from pathlib import Path
import matplotlib.pyplot as plt

from database.workout_repository import get_workout_history

# 專案根目錄
BASE_DIR = Path(__file__).resolve().parent.parent

# 圖表儲存資料夾
OUTPUT_DIR = BASE_DIR / "outputs"


def plot_reps_trend(user_id):
    """產生使用者的歷史動作次數趨勢圖。"""

    # 1. 取得歷史訓練紀錄
    history = get_workout_history(user_id)

    if not history:
        print("沒有訓練紀錄，無法產生圖表。")
        return None

    # 2. 按時間由舊到新排序
    history = sorted(
        history,
        key=lambda row: (row["started_at"], row["session_id"])
    )

    # 3. 整理 X 軸與 Y 軸資料
    x_values = list(range(1, len(history) + 1))
    reps = [row["total_reps"] for row in history]

    # 4. 建立圖表
    fig, ax = plt.subplots(figsize=(9, 5))

    ax.plot(x_values, reps, marker="o", linewidth=2)

    ax.set_title("Reverse Fly - Repetition Trend")
    ax.set_xlabel("Workout Session")
    ax.set_ylabel("Total Repetitions")

    ax.set_xticks(x_values)
    ax.grid(True, alpha=0.3)

    fig.tight_layout()

    # 5. 儲存 PNG
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / f"{user_id}_reps_trend.png"

    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    print("圖表建立成功！")
    print("圖表位置：", output_path)

    return output_path

def plot_errors_trend(user_id):
    """產生歷史錯誤次數趨勢圖。"""

    history = get_workout_history(user_id)

    if not history:
        print("沒有訓練紀錄，無法產生錯誤趨勢圖。")
        return None

    history = sorted(
        history,
        key=lambda row: (row["started_at"], row["session_id"])
    )

    x_values = list(range(1, len(history) + 1))
    errors = [row["error_count"] for row in history]

    fig, ax = plt.subplots(figsize=(9, 5))

    ax.plot(x_values, errors, marker="o", linewidth=2)

    ax.set_title("Reverse Fly - Error Count Trend")
    ax.set_xlabel("Workout Session")
    ax.set_ylabel("Error Count")
    ax.set_xticks(x_values)
    ax.set_ylim(bottom=0)
    ax.grid(True, alpha=0.3)

    fig.tight_layout()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"{user_id}_errors_trend.png"

    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    print("錯誤次數趨勢圖建立成功！")
    print("圖表位置：", output_path)

    return output_path


def plot_duration_trend(user_id):
    """產生歷史訓練時間趨勢圖。"""

    history = get_workout_history(user_id)

    if not history:
        print("沒有訓練紀錄，無法產生時間趨勢圖。")
        return None

    history = sorted(
        history,
        key=lambda row: (row["started_at"], row["session_id"])
    )

    x_values = list(range(1, len(history) + 1))

    # 將秒數轉換成分鐘
    durations = [
        row["duration_seconds"] / 60
        for row in history
    ]

    fig, ax = plt.subplots(figsize=(9, 5))

    ax.plot(x_values, durations, marker="o", linewidth=2)

    ax.set_title("Reverse Fly - Workout Duration Trend")
    ax.set_xlabel("Workout Session")
    ax.set_ylabel("Duration (Minutes)")
    ax.set_xticks(x_values)
    ax.set_ylim(bottom=0)
    ax.grid(True, alpha=0.3)

    fig.tight_layout()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"{user_id}_duration_trend.png"

    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    print("訓練時間趨勢圖建立成功！")
    print("圖表位置：", output_path)

    return output_path

from database.workout_repository import get_session_error_rate


def plot_error_rate_trend(user_id):
    """產生歷史訓練錯誤率趨勢圖。"""

    # 取得使用者歷史訓練紀錄
    history = get_workout_history(user_id)

    # 按訓練時間由舊到新排序
    history = sorted(
        history,
        key=lambda row: (row["started_at"], row["session_id"])
    )

    # 只保留有單次動作判定資料的訓練
    valid_sessions = []

    for workout in history:
        result = get_session_error_rate(workout["session_id"])

        if result["error_rate"] is not None:
            valid_sessions.append({
                "session_id": workout["session_id"],
                "error_rate": result["error_rate"]
            })

    if not valid_sessions:
        print("目前沒有可計算錯誤率的訓練紀錄。")
        return None

    # X 軸：歷史訓練紀錄 ID
    session_ids = [
        item["session_id"] for item in valid_sessions
    ]

    # Y 軸：每次訓練的錯誤率
    error_rates = [
        item["error_rate"] for item in valid_sessions
    ]

    fig, ax = plt.subplots(figsize=(9, 5))

    ax.plot(session_ids, error_rates, marker="o", linewidth=2)

    ax.set_title("Reverse Fly - Error Rate Trend")
    ax.set_xlabel("Workout Session ID")
    ax.set_ylabel("Incorrect Repetitions (%)")
    ax.set_xticks(session_ids)
    ax.set_ylim(0, 100)
    ax.grid(True, alpha=0.3)

    fig.tight_layout()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / f"{user_id}_error_rate_trend.png"

    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    print("錯誤率趨勢圖建立成功！")
    print("圖表位置：", output_path)

    return output_path
