"""Run production browser scripts with synthetic media and a deterministic clock."""
from pathlib import Path
import subprocess

import pytest

from test_video_save_mode import video


@pytest.mark.parametrize("scenario", [
    "permission", "late_start", "calibration", "restart", "late_frame",
    "401", "409", "500", "timeout", "offline", "recover", "late_finish",
    "pagehide", "rest", "save_retry", "active_offline", "no_completed_reps",
    "incomplete_motion", "no_valid_pose", "no_frames", "body_timeout", "stop_timeout", "start_timeout", "save_401", "save_500",
])
def test_camera_lifecycle(scenario):
    script = Path(__file__).with_name("camera_lifecycle.js")
    subprocess.run(["node", str(script), scenario], check=True, timeout=15)


def test_stop_releases_only_owner_calibration(video, monkeypatch):
    from uuid import uuid4
    from backend import reports

    monkeypatch.setattr(reports, 'active', {})
    response = video.bridge.return_value.open.return_value
    response.data = b'{"success":true}'
    response.content_type = 'application/json'
    token = str(uuid4())
    for owner in ('alice', 'bob'):
        reports.live_frame(owner, token, 1, 0, {'timestamp': 0}, calibrating=True)
    headers = {'X-Workout': token}
    assert video.client.post('/api/stop', headers=headers).status_code == 200
    assert set(reports.active) == {('bob', token)}
    reports.live_frame('alice', token, 1, 0, {'timestamp': 1})
    assert video.client.post('/api/stop', headers=headers).status_code == 200
    assert len(reports.active['alice', token][1].samples) == 1
    video.spy.assert_not_called()
