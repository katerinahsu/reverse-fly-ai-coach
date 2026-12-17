"""Week 6 statistics and Week 7 Morlet CWT for segmented MediaPipe angles."""
from itertools import groupby
import numpy as np


def scalogram(samples):
    """Uniform resampling per continuous run, never across rest or missing data."""
    runs = []
    for _, part in groupby(samples, key=lambda p: (p["segment_id"], p["angle_deg"] is None)):
        points = list(part)
        if len(points) < 32 or points[0]["angle_deg"] is None:
            continue
        t = np.array([p["time_s"] for p in points])
        step = max(float(np.median(np.diff(t))), 1/120)
        n = 1 + int(round((t[-1]-t[0])/step))
        if n < 32:
            continue
        grid, dt = np.linspace(t[0], t[-1], n, retstep=True)
        low, high = max(.5, 2/(t[-1]-t[0])), min(6., .25/dt)
        if low < high:
            runs.append((grid, dt, low, high, np.interp(grid, t, [p["angle_deg"] for p in points])))
    if not runs:
        return None
    freq = np.linspace(min(r[2] for r in runs), max(r[3] for r in runs), 65)
    start, end = samples[0]["time_s"], samples[-1]["time_s"]
    axis = np.linspace(start, end, min(720, max(2, sum(len(r[0]) for r in runs))))
    power = np.full((len(freq), len(axis)), np.nan)
    factor = 4*np.pi/(6+np.sqrt(38))
    for t, dt, low, high, signal in runs:
        signal -= signal.mean()
        cols = np.flatnonzero((axis >= t[0]) & (axis <= t[-1]))
        idx = np.rint((axis[cols]-t[0])/dt).astype(int)
        distance = np.minimum(idx, len(t)-1-idx)
        for j, hz in enumerate(freq):
            if not low <= hz <= high:
                continue
            scale = 1/(hz*factor*dt)
            valid = distance >= np.sqrt(2)*scale
            if not valid.any():
                continue
            radius = int(np.ceil(5*scale))
            u = np.arange(-radius, radius+1)/scale
            kernel = np.pi**(-.25)*np.exp(6j*u-.5*u*u)/np.sqrt(scale)
            coeff = np.convolve(signal, kernel, 'full')[radius+idx[valid]]
            power[j, cols[valid]] = abs(coeff)**2
    if not np.isfinite(power).any():
        return None
    return dict(time_s=axis.tolist(), frequency_hz=freq.tolist(),
                power=np.where(np.isfinite(power), power.round(6), None).tolist())


# Persist this identifier with the samples, independently of the wire schema.
ANALYSIS_VERSION = 'shoulder-axis-lift-v1'
COUNT_ANGLE = 'shoulder_axis_outward_projection_asin'
HORIZONTAL_ANGLE = 'torso_transverse_horizontal_abduction_atan2'


SMOOTH_HALF_WINDOW = 2  # 5 幀窗，與軀幹偏移的平滑方式一致
OUTLIER_DEG = 15        # 與 5 幀中位數相差超過此值的單幀視為骨架跳點


def _smoothed(rows, key):
    """Angles used only for differentiation, never for Week 6 statistics.

    Within each continuous valid run (never across a segment change or a gap):
    1. frames far from the 5-frame median (window kept full at run edges) are
       treated as pose-estimation jumps and replaced by that median;
    2. a centered moving median, shrinking at run edges, removes small jitter.
    Smooth motion passes through unchanged, so real speeds are preserved.
    """
    out = [None]*len(rows)
    start = 0
    while start < len(rows):
        if rows[start].get(key) is None:
            start += 1
            continue
        end = start
        while (end+1 < len(rows) and rows[end+1].get(key) is not None
               and rows[end+1]['segment'] == rows[start]['segment']):
            end += 1
        run = np.array([rows[i][key] for i in range(start, end+1)], float)
        n, width = len(run), 2*SMOOTH_HALF_WINDOW+1
        clean = run.copy()
        if n >= width:
            for i in range(n):
                lo = min(max(i-SMOOTH_HALF_WINDOW, 0), n-width)
                med = np.median(run[lo:lo+width])
                if abs(run[i]-med) > OUTLIER_DEG:
                    clean[i] = med
        for i in range(n):
            h = min(SMOOTH_HALF_WINDOW, i, n-1-i)
            out[start+i] = float(np.median(clean[i-h:i+h+1]))
        start = end+1
    return out


def features(rows, analysis_version='unknown'):
    known = analysis_version == ANALYSIS_VERSION
    coordinates = '3d' if known else 'unknown'
    definitions = {
        'lift': COUNT_ANGLE,
        'elbow': 'shoulder_elbow_wrist_interior_angle',
    } if known else {'lift': 'unknown', 'elbow': 'unknown'}
    series = []
    for key in ('left_elbow', 'right_elbow', 'left_lift', 'right_lift'):
        # Some unversioned payloads have only the older field names.
        alias = key.replace('_lift', '_arm_raise')
        if not known and key != alias and not any(key in row for row in rows):
            key = alias
        samples, values, speeds = [], [], []
        smooth = _smoothed(rows, key)
        previous = None
        for i, row in enumerate(rows):
            t, seg, angle = row['t'], row['segment'], row.get(key)
            v = None
            if angle is not None:
                values.append(angle)
                if previous and previous['segment'] == seg and previous.get(key) is not None:
                    # 以去除跳點並平滑後的角度微分，避免骨架抖動被放大成數百 °/s
                    v = (smooth[i]-smooth[i-1])/(t-previous['t'])
                    speeds.append(abs(v))
            samples.append(dict(time_s=t, segment_id=seg, angle_deg=angle, velocity_deg_s=v))
            previous = row
        if not values:
            continue
        mean, std = float(np.mean(values)), float(np.std(values, ddof=0))
        stats = dict(mean_angle_deg=mean, std_angle_deg=std, min_angle_deg=min(values),
                     max_angle_deg=max(values), rom_deg=max(values)-min(values),
                     angle_cv_pct=100*std/abs(mean) if abs(mean)>1e-12 else None,
                     n_valid_angles=len(values), n_invalid_angles=len(rows)-len(values),
                     n_valid_velocities=len(speeds),
                     mean_abs_angular_velocity_deg_s=float(np.mean(speeds)) if speeds else None,
                     max_abs_angular_velocity_deg_s=max(speeds, default=None))
        # 'joint' stays stable for schema 1 clients. Use source_key for exports.
        kind = 'elbow' if key.endswith('_elbow') else 'lift'
        series.append(dict(joint=alias, source_key=key, compatibility_alias=alias != key,
                           angle_definition=definitions[kind], angle_unit='deg',
                           coordinate_system=coordinates,
                           samples=samples, statistics=stats, wavelet=scalogram(samples)))
    return dict(schema_version=1, analysis_version=analysis_version,
                coordinate_system=coordinates, angle_definition=definitions, series=series)
