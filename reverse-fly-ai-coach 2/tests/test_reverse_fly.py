import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.action_checker import check_elbow_angle
from analysis.angles import calculate_angle
from analysis.reverse_fly import FramePose, ReverseFlyAnalyzer, measure_pose


def frame(left_lift, right_lift=None, left_elbow=160, right_elbow=160):
    if right_lift is None:
        right_lift = left_lift
    return FramePose((left_lift, right_lift), (left_elbow, right_elbow))


class ReverseFlyTests(unittest.TestCase):
    def test_counts_reduced_amplitude_and_reports_pass_rate(self):
        analyzer = ReverseFlyAnalyzer()
        poses = [frame(4), frame(35), frame(82, 85), frame(8),
                 frame(32), frame(54, 82), frame(10)]
        for index, pose in enumerate(poses):
            analyzer.update(index * 200, pose)

        self.assertEqual(len(analyzer.reps), 2)
        self.assertEqual(analyzer.reps[0].status, "correct")
        self.assertEqual(analyzer.reps[1].status, "incorrect")
        self.assertEqual(analyzer.reps[1].lift, (54, 82))
        self.assertEqual(analyzer.pass_rate, 0.5)

    def test_elbow_inside_new_interval(self):
        analyzer = ReverseFlyAnalyzer()
        analyzer.update(0, frame(5))
        analyzer.update(200, frame(82, left_elbow=138))
        self.assertEqual(analyzer.update(400, frame(5)).status, "correct")

    def test_top_elbow_violation_fails_rep(self):
        analyzer = ReverseFlyAnalyzer()
        analyzer.update(0, frame(5))
        analyzer.update(200, frame(82, left_elbow=134))
        result = analyzer.update(400, frame(5))
        self.assertEqual(result.status, "incorrect")
        self.assertEqual(result.elbow, (134, 160))

    def test_missing_peak_wrist_excludes_rep_from_pass_rate(self):
        analyzer = ReverseFlyAnalyzer()
        analyzer.update(0, frame(5))
        analyzer.update(200, frame(82, left_elbow=None))
        result = analyzer.update(400, frame(5))
        self.assertEqual(result.status, "unreadable")
        self.assertIsNone(analyzer.pass_rate)

    def test_unreadable_rep_does_not_lower_pass_rate(self):
        analyzer = ReverseFlyAnalyzer()
        poses = [frame(5), frame(82), frame(5),
                 frame(50, left_elbow=None), frame(5)]
        for index, pose in enumerate(poses):
            analyzer.update(index * 200, pose)
        self.assertEqual(len(analyzer.reps), 2)
        self.assertEqual(analyzer.pass_rate, 1.0)
        self.assertFalse(any("幅度不足" in msg for msg in analyzer.reps[1].messages))

    def test_cut_clip_does_not_count_partial_reps(self):
        analyzer = ReverseFlyAnalyzer()
        for index, pose in enumerate([frame(83), frame(5), frame(84)]):
            analyzer.update(index * 200, pose)
        self.assertEqual(analyzer.reps, [])

    def test_long_gap_during_rep_flags_tracking_loss(self):
        analyzer = ReverseFlyAnalyzer()
        analyzer.update(0, frame(5))
        analyzer.update(100, frame(40))
        analyzer.update(200, None)
        analyzer.update(500, frame(80))
        result = analyzer.update(700, frame(5))
        self.assertEqual(result.status, "unreadable")

    def test_3d_lift_tracks_outward_motion_and_ignores_hidden_wrists(self):
        landmarks = [SimpleNamespace(x=0, y=0, z=0, visibility=0)] * 33
        for index, xyz, visibility in [
            (11, (1, 0, 0), 1), (12, (-1, 0, 0), 1),
            (13, (2, 0, 0), 1), (14, (-1, 1, 0), 1),
            (15, (3, 0, 0), 1), (16, (-1, 2, 0), 0.1),
        ]:
            landmarks[index] = SimpleNamespace(
                x=xyz[0], y=xyz[1], z=xyz[2], visibility=visibility
            )
        result = measure_pose(landmarks, min_visibility=0.5)
        self.assertEqual(result.lift, (90, 0))
        self.assertEqual(result.elbow, (180, None))

    def test_nonfinite_elbow_is_unreadable(self):
        self.assertEqual(check_elbow_angle(float("nan"))["status"], "unreadable")
        self.assertIsNone(calculate_angle((float("nan"), 1), (0, 0), (1, 0)))


if __name__ == "__main__":
    unittest.main()
