"""Dependency-free tests for the browser adapter and existing calibration."""
from pathlib import Path
import math
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "frontend"))
from vision.browser_pose import BrowserPoseDetector
from vision.pose_quality import PoseQualityTracker
from vision.calibration import MotionCalibration


def sample(frame_id=0, ms=0, angle=0):
    image = [dict(x=.5, y=.5, z=0, visibility=.9) for _ in range(33)]
    world = [dict(x=0, y=0, z=0, visibility=.9) for _ in range(33)]
    a = math.radians(angle)
    for shoulder, elbow, hip in ((11, 13, 23), (12, 14, 24)):
        world[elbow].update(x=math.sin(a), y=math.cos(a))
        world[hip].update(y=1)
    return dict(frame_id=frame_id, timestamp_ms=ms, image_width=640,
                image_height=360, landmarks=image, world_landmarks=world)


class BrowserPoseTests(unittest.TestCase):
    def setUp(self):
        self.detector = BrowserPoseDetector()
        self.detector.open()

    def test_format_and_timestamp(self):
        frame = self.detector.detect(sample(1, 100))
        self.assertEqual(frame["timestamp"], .1)
        self.assertTrue(frame["detected"])
        self.assertEqual(set(frame["landmarks"]), set(range(33)))
        self.assertEqual(frame["image_width"], 640)

    def test_no_person(self):
        payload = sample()
        payload.update(landmarks=[], world_landmarks=[])
        self.assertFalse(self.detector.detect(payload)["detected"])

    def test_bad_values_and_recovery(self):
        for bad in (float("nan"), float("inf"), 1e100, True, "0.1"):
            payload = sample()
            payload["world_landmarks"][0]["x"] = bad
            with self.assertRaises(ValueError):
                self.detector.detect(payload)
        self.detector.detect(sample())

    def test_reject_wrong_order_and_future(self):
        self.detector.detect(sample(1,100))
        for payload in (sample(1,200), sample(2,100), sample(2,30_000)):
            with self.assertRaises(ValueError):
                self.detector.detect(payload)
        self.detector.detect(sample(2,200))

    def test_incomplete_landmarks(self):
        payload = sample()
        payload["landmarks"].pop()
        with self.assertRaises(ValueError):
            self.detector.detect(payload)

    def test_original_calibration_still_accepts_sequence(self):
        tracker = PoseQualityTracker(stable_seconds=1)
        calibration = MotionCalibration()
        for i in range(45):
            angle = 0 if i < 25 or i >= 34 else 45
            frame = self.detector.detect(sample(i, i*100, angle))
            frame["quality"] = tracker.update(frame, allow_reselect=calibration.status == "WAIT_START")
            result = calibration.update(frame)
        self.assertEqual(result["status"], "PASSED")

    def test_original_tracking_gap_still_fails(self):
        tracker = PoseQualityTracker(stable_seconds=1)
        calibration = MotionCalibration()
        for i in range(25):
            frame = self.detector.detect(sample(i, i*100))
            frame["quality"] = tracker.update(frame, allow_reselect=calibration.status == "WAIT_START")
            calibration.update(frame)
        self.assertEqual(calibration.status, "TRIAL")
        frame = self.detector.detect(sample(25, 3100, 45))
        frame["quality"] = tracker.update(frame, allow_reselect=False)
        self.assertEqual(calibration.update(frame)["status"], "FAILED")


if __name__ == "__main__":
    unittest.main()
