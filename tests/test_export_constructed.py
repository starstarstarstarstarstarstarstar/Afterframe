"""The bundle tells the viewer which surfaces were CONSTRUCTED (built on an assumption, not reconstructed from the photos alone), so the viewer can say so on screen."""
from afterframe.export.bundle import constructed_labels


def test_constructed_labels_from_a_ceiling_sheet_run():
    cfg = {"scene": "x", "ceil": {"arm": "ceiling_sheet_x34", "label": "ceiling: flat sheet on an assumed plane, colours trained from the photos"}}
    assert constructed_labels(cfg) == ["ceiling: flat sheet on an assumed plane, colours trained from the photos"]


def test_an_ordinary_run_has_no_constructed_surface():
    assert constructed_labels({}) == []
    assert constructed_labels({"ceil": {}}) == []
    assert constructed_labels({"ceil": None}) == []
    assert constructed_labels({"ceil": {"label": ""}}) == []
