"""Angular velocity should not amplify single-frame pose jitter."""
import numpy as np
import pytest

from backend.features import features


def _series(rows):
    return next(s for s in features(rows, 'shoulder-axis-lift-v1')['series'] if s['source_key'] == 'left_lift')


def test_single_frame_spike_is_not_amplified():
    t = np.arange(120) / 60
    x = 60 + 20*np.sin(2*np.pi*0.5*t)
    x[50] += 25  # one jittery frame
    rows = [dict(t=a, segment=1, left_lift=b) for a, b in zip(t, x)]
    stats = _series(rows)['statistics']
    true_peak = 20*2*np.pi*0.5  # ≈ 62.8 °/s；未平滑時這一幀會算出約 1500 °/s
    assert stats['max_abs_angular_velocity_deg_s'] < true_peak * 2
    # Raw angles are kept as recorded for Week 6 statistics.
    assert stats['max_angle_deg'] == pytest.approx(x.max())


def test_smoothing_does_not_cross_gaps_or_segments():
    t = np.arange(40) / 30
    x = list(50 + 5*t)
    rows = [dict(t=a, segment=1 if i < 20 else 2, left_lift=b)
            for i, (a, b) in enumerate(zip(t, x))]
    rows[10]['left_lift'] = None
    samples = _series(rows)['samples']
    assert samples[0]['velocity_deg_s'] is None
    assert samples[11]['velocity_deg_s'] is None   # first value after a gap
    assert samples[20]['velocity_deg_s'] is None   # first value of a new segment
    assert samples[5]['velocity_deg_s'] == pytest.approx(5)
