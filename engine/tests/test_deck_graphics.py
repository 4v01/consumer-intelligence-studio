import pytest
from consumer_intelligence.drafts import validate_art, validate_chart


def test_graphics_are_bounded_draw_commands():
    ink = {"color": "467ACB", "transparency": 0}
    shape = dict(path=[["M", 0, 0], ["L", 2, 3]], line=ink, fill=ink, width=2)
    validate_art({"graphics": [shape]})
    for path in (
        [["M", 0, 0], ["C", 1]],
        [["L", 1, 1], ["Z"]],
        [["M", 0, 0], ["L", float("nan"), 2]],
    ):
        with pytest.raises(ValueError):
            validate_art({"graphics": [dict(shape, path=path)]})
    with pytest.raises(ValueError):
        validate_art({"underlay": "https://example.com/image.png"})


def test_coordinate_and_area_series():
    xy = dict(axes=["认知", "考虑"], bubble=True, points=[[0, -2, 4]], names=["甲"])
    validate_art({"xy": xy})
    for bad in ({"points": [[1, 2, -3]]}, {"names": []}, {"points": [[1, True, 2]]}):
        with pytest.raises(ValueError):
            validate_art({"xy": {**xy, **bad}})
    validate_chart(
        dict(
            labels=["周一", "周二"],
            percent=[False],
            series=[dict(type="area", name="累计", values=[None, 0])],
        )
    )
