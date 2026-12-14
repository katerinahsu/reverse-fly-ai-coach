
import time


class WorkoutSession:
    def __init__(self, target_sets=3, reps_per_set=12):
        self.target_sets = target_sets
        self.reps_per_set = reps_per_set

        self.current_set = 1
        self.current_reps = 0
        self.completed_sets = 0

        self.state = "ready"
        self.started_at = None
        self.elapsed_before_pause = 0.0

    def start(self):
        if self.state != "ready":
            return
        self.started_at = time.monotonic()
        self.state = "running"

    def pause(self):
        if self.state != "running":
            return
        self.elapsed_before_pause += (
            time.monotonic() - self.started_at
        )
        self.started_at = None
        self.state = "paused"

    def resume(self):
        if self.state != "paused":
            return
        self.started_at = time.monotonic()
        self.state = "running"

    def elapsed_time(self):
        if self.state == "running":
            return self.elapsed_before_pause + (
                time.monotonic() - self.started_at
            )
        return self.elapsed_before_pause

    def add_rep(self):
        if self.state != "running":
            return False

        if self.current_reps >= self.reps_per_set:
            return False

        self.current_reps += 1

        if self.current_reps == self.reps_per_set:
            self.completed_sets += 1
            if self.completed_sets == self.target_sets:
                self.finish()
            else:
                self.pause()

        return True

    def next_set(self):
        if (
            self.state != "paused"
            or self.current_reps != self.reps_per_set
            or self.completed_sets >= self.target_sets
        ):
            return False

        self.current_set += 1
        self.current_reps = 0
        self.resume()
        return True

    def finish(self):
        if self.state == "running":
            self.pause()
        self.state = "finished"
