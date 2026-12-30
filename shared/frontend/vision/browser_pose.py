"""Validate browser pose samples and adapt them to the existing scoring pipeline."""
import math
from time import monotonic


class BrowserPoseDetector:
    def open(self):
        self.start_time = monotonic()
        self.last_timestamp_ms = -1
        self.last_frame_id = -1

    def close(self):
        pass

    @staticmethod
    def _integer(value, minimum, maximum):
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError("Invalid integer field")
        return value

    @staticmethod
    def _points(values):
        if not isinstance(values, list) or len(values) not in (0, 33):
            raise ValueError("Expected zero or 33 landmarks")
        points = {}
        for index, point in enumerate(values):
            if not isinstance(point, dict) or set(point) != {"x", "y", "z", "visibility"}:
                raise ValueError("Invalid landmark fields")
            for key, value in point.items():
                if type(value) not in (int, float) or not -100 <= value <= 100:
                    raise ValueError("Invalid landmark coordinate")
                if not math.isfinite(value):
                    raise ValueError("Non-finite landmark")
                if key == "visibility" and not 0 <= value <= 1:
                    raise ValueError("Invalid visibility")
            points[index] = {key: float(value) for key, value in point.items()}
        return points

    def detect(self, payload):
        if not isinstance(payload, dict) or set(payload) != {
            "frame_id", "timestamp_ms", "image_width", "image_height",
            "landmarks", "world_landmarks"
        }:
            raise ValueError("Invalid pose sample")
        width = self._integer(payload["image_width"], 1, 8192)
        height = self._integer(payload["image_height"], 1, 8192)
        frame_id = self._integer(payload["frame_id"], 0, 2**31 - 1)
        timestamp_ms = self._integer(payload["timestamp_ms"], 0, 86_400_000)
        if frame_id <= self.last_frame_id or timestamp_ms <= self.last_timestamp_ms:
            raise ValueError("Pose samples must be in increasing order")
        # A client clock cannot jump arbitrarily ahead of the server session.
        if timestamp_ms > (monotonic() - self.start_time) * 1000 + 5000:
            raise ValueError("Invalid capture timestamp")
        points = self._points(payload["landmarks"])
        world = self._points(payload["world_landmarks"])
        if world and not points:
            raise ValueError("World landmarks require image landmarks")
        self.last_frame_id = frame_id
        self.last_timestamp_ms = timestamp_ms
        return {
            "frame_id": frame_id,
            "timestamp": timestamp_ms / 1000,
            "image_width": width,
            "image_height": height,
            "detected": bool(points),
            "landmarks": points,
            "world_landmarks": world,
        }
