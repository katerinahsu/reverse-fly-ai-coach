
from database.workout_repository import (
    save_rep_result_for_user
)


def save_completed_rep(
    user_id,
    session_id,
    analysis_result
):
    """
    將已完成的俯身飛鳥動作結果儲存到資料庫。

    未完成動作時不寫入。
    """

    if not analysis_result["completed_rep"]:
        return None

    rep_result = analysis_result["rep_result"]

    if rep_result is None:
        raise ValueError(
            "動作已完成，但缺少單次動作評估結果"
        )

    rep_id = save_rep_result_for_user(
        user_id=user_id,
        session_id=session_id,
        rep_number=rep_result["rep_number"],
        errors=rep_result["errors"],
        status=rep_result["status"]
    )

    return rep_id
