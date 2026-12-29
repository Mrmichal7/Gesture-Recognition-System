import pytest

from src import benchmark as bm


@pytest.mark.parametrize("name, segments, scale, expected", bm.SCENARIOS,
                         ids=[s[0] for s in bm.SCENARIOS])
def test_presentation_scenario(name, segments, scale, expected):
    assert bm._run_presentation(segments, scale) == expected
