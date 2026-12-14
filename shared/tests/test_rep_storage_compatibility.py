
import inspect
from database.workout_repository import save_exercise_rep

source = inspect.getsource(save_exercise_rep)

assert "status" in source
assert "INSERT INTO exercise_reps" in source

print("✅ 舊版儲存函式已包含 status 欄位！")
print("✅ 初步相容性檢查通過！")
