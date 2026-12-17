from copy import deepcopy

import numpy as np
import pytest

from backend.analysis import measure_recorded_pose
from backend.features import HORIZONTAL_ANGLE
from backend.quality import grade, standing, TorsoCalibration, assess_torso
from backend.replay import motion
from thresholds import snapshot
from test_replay import fixture


def recorded():
    data = fixture()
    data["thresholds"] = deepcopy(snapshot())
    data["reps"][0]["peak_angle_definition"] = HORIZONTAL_ANGLE
    return data


def measured(points, time):
    frame = dict(detected=True, timestamp=time, landmarks={}, world_landmarks={})
    for i, point in zip((11,12,13,14,15,16,23,24), np.array(points)*[1,-1,-1]):
        frame["landmarks"][i] = dict(visibility=1.)
        frame["world_landmarks"][i] = dict(zip("xyz", point))
    row = measure_recorded_pose(frame)
    standing(frame, row, .5)
    return row


@pytest.mark.parametrize("scale", [.7, 1, 1.4])
def test_calibrated_angles_and_lengths(scale):
    data = recorded()
    rotation = np.array([[1,0,0], [0,.8,-.6], [0,.6,.8]])
    data["reference_axis"] = (rotation @ data["reference_axis"]).tolist()
    for p in data["samples"]:
        body = np.array(p["joints"])
        body[3:6:2,0] -= .05
        p["joints"] = (scale * body @ rotation.T).tolist()
    clip = motion(data)["clips"][0]
    rows = []
    for t, _, guide in clip["frames"]:
        row = measured(guide, t)
        rows.append(row)
        assert row["axis"] == pytest.approx(data["reference_axis"], abs=.001)
        j = np.array(guide)
        assert np.linalg.norm(j[2:4]-j[:2], axis=1) == pytest.approx(
            scale*np.array([.25,.30]), abs=.0002)
        assert np.linalg.norm(j[4:6]-j[2:4], axis=1) == pytest.approx(
            [scale*np.hypot(.21,.1)]*2, abs=.0002)
        for side in ("left","right"):
            assert grade("elbow", row[side+"_elbow"]) == "理想"
            if t == clip["peak"]:
                assert grade("upper_arm",row["horizontal"][side]) == "理想"
                assert row["horizontal"][side] == pytest.approx(100, abs=.05)
                assert row[side+"_lift"] == pytest.approx(80, abs=.05)
                assert row[side+"_elbow"] == pytest.approx(160, abs=.05)
    cal = TorsoCalibration()
    cal.axis, cal.span = data["reference_axis"], 2
    rep = dict(status="correct", grade="理想")
    assess_torso(rep, rows, cal, False)
    assert rep["torso_grade"] == "理想" and rep["torso"] < .05
    assert rows[0]["left_lift"] == pytest.approx(12.5, abs=.05)


def test_snapshot_not_live_defaults():
    data = recorded()
    rules = data["thresholds"]["rules"]
    rules["upper_arm"].update(ideal_min=91, ideal_max=97)
    rules["elbow"].update(ideal_min=151, ideal_max=157)
    clip = motion(data)["clips"][0]
    row = measured(next(g for t, _, g in clip["frames"] if t == clip["peak"]), .5)
    assert row["horizontal"]["left"] == pytest.approx(94, abs=.05)
    assert row["right_elbow"] == pytest.approx(154, abs=.05)


def test_peak_sample_preserved_without_copying_pose():
    data = recorded()
    before = motion(data)["clips"][0]
    data["reps"][0]["peak"] = .509
    joints = deepcopy(data["samples"][10]["joints"])
    joints[2][1], joints[4][1], joints[6][1] = .12, .16, .08
    data["samples"][10]["joints"] = joints
    after = motion(data)["clips"][0]
    assert after["peak"] == .5
    assert after["frames"][10][1][2][1] == pytest.approx(-.08)
    assert [f[2] for f in after["frames"]] == [f[2] for f in before["frames"]]


def test_legacy_unknown_angle_and_missing_score():
    data = fixture()
    del data["reps"][0]["rep_score"]
    clip = motion(data)["clips"][0]
    assert not clip["horizontal"] and clip["score"] is None
    assert clip["grade"] == "不合格"


@pytest.mark.parametrize("pitch", [9, 45, 60])
def test_bent_display_and_fixed_swing_plane(pitch):
    data = recorded()
    angle = np.radians(pitch)
    data["reference_axis"] = [0, -np.cos(angle), -np.sin(angle)]
    original = deepcopy(data)
    clip = motion(data)["clips"][0]
    assert data == original
    basis = np.array(clip["displayBasis"])
    assert basis @ basis.T == pytest.approx(np.eye(3))
    assert np.linalg.det(basis) == pytest.approx(1)
    assert clip["normalized"] == (pitch < 45)
    poses = np.array([f[2] for f in clip["frames"]]) @ basis.T
    i = next(i for i, f in enumerate(clip["frames"]) if f[0] == clip["peak"])
    assert poses[0] == pytest.approx(poses[-1])
    for k in (0, 1):
        arm = poses[:, k+2] - poses[:, k]
        fore = poses[:, k+4] - poses[:, k+2]
        assert arm[0, 1] < -.24
        assert arm[i, 1] == pytest.approx(0., abs=.0002)
        assert np.all(fore[:, 1] < 0)
        assert np.all(np.diff(arm[:i+1, 1]) >= -.0002)
        assert np.all(np.diff(arm[i:, 1]) <= .0002)
        plane = np.cross(arm, fore)
        plane /= np.linalg.norm(plane, axis=1)[:, None]
        assert min(plane @ plane[0]) > .9999
        peak = measured(clip["frames"][i][2], clip["peak"])
        side = ("left", "right")[k]
        assert peak["horizontal"][side] == pytest.approx(100, abs=.05)
        assert peak[side+"_elbow"] == pytest.approx(160, abs=.05)
        assert peak[side+"_lift"] < 90
    for _, actual, guide in clip["frames"]:
        delta = np.array(actual) - np.array(guide)
        assert np.linalg.norm(delta @ basis.T, axis=1) == pytest.approx(
            np.linalg.norm(delta, axis=1))
