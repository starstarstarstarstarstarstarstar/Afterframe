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


def test_a_run_with_several_constructed_surfaces_lists_them_all_in_order():
    # the wall-sheet tools write config['constructed'] = the base's labels plus one per wall
    cfg = {"ceil": {"label": "ceiling: flat sheet"}, "constructed": ["ceiling: flat sheet", "wall 0: flat sheet on an assumed plane", "wall 1: flat sheet on an assumed plane"]}
    assert constructed_labels(cfg) == ["ceiling: flat sheet", "wall 0: flat sheet on an assumed plane", "wall 1: flat sheet on an assumed plane"]


def test_the_ceiling_label_is_kept_when_the_list_does_not_name_it():
    cfg = {"ceil": {"label": "ceiling: flat sheet"}, "constructed": ["wall 0: flat sheet"]}
    assert constructed_labels(cfg) == ["ceiling: flat sheet", "wall 0: flat sheet"]


def test_a_malformed_list_is_ignored_item_by_item():
    assert constructed_labels({"constructed": ["", None, "wall 2: flat sheet", "wall 2: flat sheet"]}) == ["wall 2: flat sheet"]
    assert constructed_labels({"constructed": "wall 3: flat sheet"}) == ["wall 3: flat sheet"]
    assert constructed_labels({"constructed": None}) == []
