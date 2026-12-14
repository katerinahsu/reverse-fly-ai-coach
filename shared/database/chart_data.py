
from database.user_progress import get_user_progress


def get_user_chart_data(user_id, db_path=None):
    """將個人訓練紀錄整理成網頁折線圖資料。"""

    records = get_user_progress(user_id, db_path)

    labels = []
    error_rates = []
    accuracies = []
    total_reps = []

    for record in records:
        labels.append(record["date"])
        error_rates.append(record["error_rate"])
        accuracies.append(record["accuracy"])
        total_reps.append(record["total_reps"])

    return {
        "labels": labels,
        "datasets": {
            "error_rate": error_rates,
            "accuracy": accuracies,
            "total_reps": total_reps
        }
    }
