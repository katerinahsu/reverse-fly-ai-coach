"""A video replay should not depend on a database session."""
from test_video_save_mode import video, analysis, counts


def test_temporary_replay_and_saved_replay_match(video):
    data = analysis('correct')
    data.update(reference_axis=[0, 0, -1], file_hash='synthetic')
    for sample in data['samples']:
        sample.update(joints=[[.17,0,-.45],[-.17,0,-.45],[.42,0,-.45],[-.42,0,-.45],
                              [.63,.1,-.45],[-.63,.1,-.45],[.1,0,0],[-.1,0,0]],
                      screen=[[.5,.5]]*8)
    from copy import deepcopy
    def analyze(**kwargs):
        video.bridge.return_value.open.return_value.get_json.side_effect = lambda: deepcopy(data)
        return video.client.post('/api/analyze-video', params=kwargs, content=b'clip')
    response = analyze()
    assert 'no-store' in response.headers['cache-control']
    result = response.json()
    assert result['session_id'] is None and 'samples' not in result
    assert result['preview_motion']['clips']
    assert counts(video) == (0,0,0,0)
    saved = analyze(save='true').json()
    assert saved['saved'] and 'preview_motion' not in saved
    assert video.client.get('/api/history').json()['records'][0]['has_motion']
    assert video.client.get(f"/api/history/{saved['session_id']}/motion").json() == result['preview_motion']
