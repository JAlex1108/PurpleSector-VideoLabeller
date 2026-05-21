"""Tests for the CSV-backed upsert label store."""

import csv

from classifier.label_store import CSV_HEADER, LabelStore


def _read_rows(csv_path):
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def test_set_label_writes_header_and_row(tmp_path):
    csv_path = tmp_path / "labels.csv"
    store = LabelStore(csv_path)

    store.set_label("clip_a.mp4", "1")

    rows = _read_rows(csv_path)
    assert tuple(rows[0]) == CSV_HEADER
    assert rows[1] == ["clip_a.mp4", "1"]


def test_relabel_upserts_single_row(tmp_path):
    csv_path = tmp_path / "labels.csv"
    store = LabelStore(csv_path)

    store.set_label("clip_a.mp4", "1")
    store.set_label("clip_a.mp4", "3")  # relabel

    rows = _read_rows(csv_path)
    data_rows = rows[1:]
    assert data_rows == [["clip_a.mp4", "3"]]
    assert store.get("clip_a.mp4") == "3"


def test_multiple_videos_preserve_insertion_order(tmp_path):
    csv_path = tmp_path / "labels.csv"
    store = LabelStore(csv_path)

    store.set_label("b.mp4", "2")
    store.set_label("a.mp4", "1")

    rows = _read_rows(csv_path)
    assert rows[1] == ["b.mp4", "2"]
    assert rows[2] == ["a.mp4", "1"]


def test_existing_csv_is_loaded_on_init(tmp_path):
    csv_path = tmp_path / "labels.csv"
    csv_path.write_text("video_name,label\nold.mp4,5\n", encoding="utf-8")

    store = LabelStore(csv_path)

    assert store.get("old.mp4") == "5"
    store.set_label("new.mp4", "2")
    assert store.get("old.mp4") == "5"
    assert store.get("new.mp4") == "2"


def test_get_unlabelled_returns_none(tmp_path):
    store = LabelStore(tmp_path / "labels.csv")
    assert store.get("missing.mp4") is None


def test_reload_picks_up_external_changes(tmp_path):
    csv_path = tmp_path / "labels.csv"
    store = LabelStore(csv_path)
    store.set_label("a.mp4", "1")

    # Simulate an external edit to the CSV, then reload.
    csv_path.write_text("video_name,label\na.mp4,9\nb.mp4,4\n", encoding="utf-8")
    store.reload()

    assert store.get("a.mp4") == "9"
    assert store.get("b.mp4") == "4"


def test_reload_reflects_persisted_state_after_relabel(tmp_path):
    csv_path = tmp_path / "labels.csv"
    store = LabelStore(csv_path)
    store.set_label("a.mp4", "1")
    store.set_label("a.mp4", "2")
    store.reload()
    assert store.get("a.mp4") == "2"


def test_loads_headerless_existing_csv(tmp_path):
    csv_path = tmp_path / "labels.csv"
    csv_path.write_text("old.mp4,5\n", encoding="utf-8")

    store = LabelStore(csv_path)
    assert store.get("old.mp4") == "5"
