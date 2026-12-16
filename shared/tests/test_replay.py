from backend.replay import motion
import numpy as np


def fixture():
    joints = [[.17,0,-.45],[-.17,0,-.45],[.42,0,-.45],[-.42,0,-.45],
              [.63,.1,-.45],[-.63,.1,-.45],[.1,0,0],[-.1,0,0]]
    r = dict(rep=1, set_number=1, peak=.5,start=.2,end=.8,status="incorrect",
             grade="不合格",rep_score=75,torso_mode="完整校正",torso=18,
             torso_over_s=.4,torso_grade="不合格",left={},right={},notes=[])
    return dict(reference_axis=[0,0,-1],reps=[r],
                samples=[dict(segment=1,t=i/20,joints=joints) for i in range(21)])


def test_reference_matches_time_and_anatomy():
    clip = motion(fixture())["clips"][0]
    assert clip["score"]==75 and clip["grade"]=="不合格"
    for t,observed,reference in clip["frames"]:
        xyz=np.array(reference)
        u,v=xyz[2]-xyz[0],xyz[4]-xyz[2]
        assert abs(np.linalg.norm(u)-.25)<.001
        assert abs(np.linalg.norm(v)-np.hypot(.21,.1))<.001
        if t==clip['peak']:
            assert abs(np.degrees(np.arctan2(u[0],-u[1]))-95)<.1
            assert abs(np.degrees(np.arccos(-u@v/np.linalg.norm(u)/np.linalg.norm(v)))-155)<.1


def test_replay_omits_missing_and_discontinuous_data():
    d=fixture()
    for p in d["samples"][4:13]:p.pop("joints")
    assert motion(d)["clips"]==[]
    d=fixture()
    d["reference_axis"]=None
    assert motion(d)["clips"]==[]
    d=fixture()
    d["reps"][0]["status"]="unreadable"
    assert not motion(d)["clips"]


def test_screen_coordinates_are_optional_and_preserve_grading():
    data = fixture()
    original = motion(data)["clips"][0]
    for sample in data["samples"]:
        sample["screen"] = [[sample["t"], .25]] * 8
    clip = motion(data)["clips"][0]
    for old, new in zip(original["frames"], clip["frames"], strict=True):
        assert old == new[:3]
        assert new[3][0] == [new[0], .25]
    assert original["grade"] == clip["grade"]
