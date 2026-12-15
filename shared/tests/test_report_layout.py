"""Keep status swatches off attempt text and reserve room for speed ticks."""
from pathlib import Path
import re
import pytest

frontend = Path(__file__).resolve().parents[1] / 'frontend'


@pytest.mark.parametrize('status', ['correct', 'incorrect', 'unreadable'])
def test_only_legend_receives_status_background(status):
    css = (frontend / 'static/css/summary.css').read_text(encoding='utf8')
    assert f'.legend-dot.{status} {{' in css
    assert not re.search(rf'(?m)^\s*\.{status}\s*\{{', css)


def test_plot_tick_clearance():
    js = (frontend / 'static/js/w8_analysis.js').read_text(encoding='utf8')
    # Allow 7 digits plus sign, decimal point, tick padding and axis title.
    margin = int(re.search(r'h=260,l=(\d+)', js).group(1))
    assert margin >= 86
