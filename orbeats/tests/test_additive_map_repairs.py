"""Hermetic repair/re-scan tests; no FTP, console or live BeatSaver access."""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "tools"))

import additive_companion  # noqa: E402
import map_repairs  # noqa: E402


@pytest.mark.parametrize(
    ("message", "script"),
    [
        ("Import Refused: Invalid Wall Duration; Unsupported Value, Supported Range Is 0..5.68685714285715", "wall_duration.py"),
        ("Expert (Expert.dat): Unsupported V2 Event/Rotation/Mod Data", "stripchroma.py"),
        ("Expert (ExpertStandard.dat): Unsupported V3 Custom/Mod Data", "stripchroma.py"),
        ("Import Refused: Preview Needs Nonnegative Start, Positive Duration And At Least1second Of Audio", "addmissingpreview.py"),
        ("Easy (Easy.dat): Invalid V2 Editor BPM Marker Values", "beat_position.py"),
        ("Invalid Beat Position; Unsupported Value, Supported Range Is 0..1000000", "beat_position.py"),
        ("native conversion requires unrotated vanilla V3 source", None),
    ],
)
def test_error_families_map_only_to_the_requested_repairs(message, script):
    assert map_repairs.repair_for_error(message) == script


def _write(path: Path, data: object) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def test_wall_duration_repair_trims_only_invalid_v2_walls(tmp_path):
    path = tmp_path / "Expert.dat"
    _write(path, {
        "_obstacles": [
            {"_time": 297, "_duration": 10, "_lineIndex": 0},
            {"_time": 1, "_duration": 2, "_lineIndex": 1},
            {"_time": 303, "_duration": 1, "_lineIndex": 2},
        ],
    })
    changed = map_repairs.apply_repair(tmp_path, "wall_duration.py")
    result = json.loads(path.read_text())
    assert changed == ["Expert.dat"]
    assert result["_obstacles"] == [
        {"_time": 297, "_duration": 5.686857, "_lineIndex": 0},
        {"_time": 1, "_duration": 2, "_lineIndex": 1},
    ]


def test_stripchroma_removes_only_its_supported_custom_and_out_of_range_data(tmp_path):
    info_path = tmp_path / "Info.dat"
    map_path = tmp_path / "Expert.dat"
    _write(info_path, {"_requirements": ["Chroma", "Noodle Extensions"], "_songName": "Song"})
    _write(map_path, {
        "_notes": [
            {"_lineIndex": 0, "_lineLayer": 1, "_type": 0, "_cutDirection": 1},
            {"_lineIndex": 8, "_lineLayer": 1, "_type": 0, "_cutDirection": 1},
        ],
        "_customData": {"_customEvents": [{"_time": 1}]},
    })
    changed = map_repairs.apply_repair(tmp_path, "stripchroma.py")
    assert set(changed) == {"Info.dat", "Expert.dat"}
    assert "_requirements" not in json.loads(info_path.read_text())
    result = json.loads(map_path.read_text())
    assert len(result["_notes"]) == 1
    assert "_customData" not in result


def test_preview_repair_only_fills_missing_or_zero_values(tmp_path):
    info = tmp_path / "Info.dat"
    _write(info, {"_previewStartTime": 0, "_previewDuration": 5})
    assert map_repairs.apply_repair(tmp_path, "addmissingpreview.py") == ["Info.dat"]
    assert json.loads(info.read_text()) == {"_previewStartTime": 12.0, "_previewDuration": 5}
    _write(info, {"_previewStartTime": -1, "_previewDuration": 5})
    assert map_repairs.apply_repair(tmp_path, "addmissingpreview.py") == []
    assert json.loads(info.read_text())["_previewStartTime"] == -1


def test_beat_position_repair_clamps_only_negative_times_and_never_touches_info(tmp_path):
    info = tmp_path / "Info.dat"
    chart = tmp_path / "Easy.dat"
    _write(info, {"_time": -3})
    _write(chart, {"_notes": [{"_time": -2, "b": 1}], "customData": {"b": -1}})
    assert map_repairs.apply_repair(tmp_path, "beat_position.py") == ["Easy.dat"]
    assert json.loads(info.read_text())["_time"] == -3
    assert json.loads(chart.read_text()) == {
        "_notes": [{"_time": 0, "b": 1}],
        "customData": {"b": 0},
    }


def test_distinct_repairs_rescan_sequentially_without_mutating_source(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    _write(source / "Info.dat", {"_previewStartTime": 0, "_previewDuration": 0})
    _write(source / "Expert.dat", {"_notes": [{"_time": -1}]})
    original = {p.name: p.read_bytes() for p in source.iterdir()}
    original_zip = tmp_path / "uploaded.zip"
    original_zip.write_bytes(b"unchanged source archive")
    working_copy = tmp_path / "repair-work"
    calls = []

    def process(folder):
        calls.append(folder)
        chart = json.loads((folder / "Expert.dat").read_text())
        if chart["_notes"][0]["_time"] < 0:
            raise ValueError("Invalid Beat Position; Unsupported Value, Supported Range Is 0..1000000")
        info = json.loads((folder / "Info.dat").read_text())
        if info["_previewStartTime"] == 0:
            raise ValueError("Preview Needs Nonnegative Start, Positive Duration And At Least1second Of Audio")
        return "converted"

    result, repaired_folder = map_repairs.process_with_repairs(
        source, working_copy, process
    )
    assert result == "converted"
    assert repaired_folder == working_copy
    assert len(calls) == 3
    assert all(path == working_copy for path in calls[1:])
    assert {p.name: p.read_bytes() for p in source.iterdir()} == original
    assert original_zip.read_bytes() == b"unchanged source archive"
    assert json.loads((working_copy / "Expert.dat").read_text())["_notes"][0]["_time"] == 0
    assert json.loads((working_copy / "Info.dat").read_text())["_previewStartTime"] == 12.0


def test_unfixable_values_preserve_processing_error_and_skip(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    _write(source / "Info.dat", {"_previewStartTime": -1, "_previewDuration": 5})
    _write(source / "Expert.dat", {})
    calls = []

    def process(_folder):
        calls.append(True)
        raise ValueError("Preview Needs Nonnegative Start, Positive Duration And At Least1second Of Audio")

    with pytest.raises(ValueError, match="Preview Needs.*made no applicable change"):
        map_repairs.process_with_repairs(source, tmp_path / "work", process)
    assert len(calls) == 1


def test_repeated_error_after_a_real_repair_is_not_retried_forever(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    _write(source / "Easy.dat", {"_notes": [{"_time": -1}]})
    calls = []

    def process(_folder):
        calls.append(True)
        raise ValueError("Invalid Beat Position; Unsupported Value, Supported Range Is 0..1000000")

    with pytest.raises(ValueError, match="Invalid Beat Position"):
        map_repairs.process_with_repairs(source, tmp_path / "work", process)
    assert len(calls) == 2
    assert json.loads((source / "Easy.dat").read_text())["_notes"][0]["_time"] == -1


def test_all_distinct_repairs_run_once_then_stop_at_the_four_script_bound(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    _write(source / "Info.dat", {"_previewStartTime": 0, "_previewDuration": 0})
    _write(source / "Expert.dat", {
        "_notes": [{"_time": -1}],
        "_obstacles": [{"_time": 297, "_duration": 10, "_lineIndex": 0,
                        "_type": 0, "_width": 1}],
        "_customData": {"_customEvents": [{"_time": 1}]},
    })
    errors = [
        "Invalid Wall Duration; Unsupported Value, Supported Range Is 0..5.68685714285715",
        "Preview Needs Nonnegative Start, Positive Duration And At Least1second Of Audio",
        "Invalid Beat Position; Unsupported Value, Supported Range Is 0..1000000",
        "Unsupported V3 Custom/Mod Data",
        "Invalid Wall Duration; still invalid after all repairs",
    ]
    calls = []
    repairs = []

    def process(_folder):
        error = errors[len(calls)]
        calls.append(error)
        raise ValueError(error)

    with pytest.raises(ValueError, match="still invalid after all repairs"):
        map_repairs.process_with_repairs(
            source, tmp_path / "work", process,
            on_repair=lambda script, changed: repairs.append((script, changed)),
        )
    assert len(calls) == 5
    assert {script for script, _ in repairs} == set(map_repairs.REPAIR_NAMES)
    assert len(repairs) == len(map_repairs.REPAIR_NAMES)


def test_unmapped_error_is_preserved_without_creating_a_repair_copy(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "Expert.dat").write_text("unchanged", encoding="utf-8")

    def process(_folder):
        raise ValueError("unrecognized converter failure")

    with pytest.raises(ValueError, match="unrecognized converter failure"):
        map_repairs.process_with_repairs(source, tmp_path / "work", process)
    assert not (tmp_path / "work").exists()
    assert (source / "Expert.dat").read_text(encoding="utf-8") == "unchanged"


@pytest.mark.parametrize("extension", ["ne", "me", "chroma"])
def test_beatsaver_download_keeps_original_zip_and_accepts_repairable_mod_metadata(
    tmp_path, monkeypatch, extension
):
    info = {
        "_version": "2.1.0",
        "_songName": "Synthetic",
        "_difficultyBeatmapSets": [],
    }
    info_bytes = json.dumps(info).encode()
    chart_bytes = b'{"_notes":[]}'
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("Info.dat", info_bytes)
        zipped.writestr("Expert.dat", chart_bytes)
    zip_bytes = archive.getvalue()
    metadata = {
        "versions": [{
            "hash": hashlib.sha1(info_bytes + chart_bytes).hexdigest(),
            "downloadURL": "https://cdn.beatsaver.com/synthetic.zip",
            "diffs": [{extension: True, "difficulty": "Expert"}],
        }],
    }

    class Response:
        def __init__(self, content, url):
            self.content = content
            self.url = url

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit=-1):
            return self.content

        def geturl(self):
            return self.url

    def open_url(request, timeout):
        assert timeout in (45, 120)
        if "/maps/id/" in request.full_url:
            return Response(json.dumps(metadata).encode(), request.full_url)
        return Response(zip_bytes, "https://cdn.beatsaver.com/synthetic.zip")

    class Importer:
        @staticmethod
        def references(_info):
            return ["Expert.dat"]

    class Prepare:
        @staticmethod
        def local_file(folder, name):
            return Path(folder) / name

    monkeypatch.setattr(additive_companion.urllib.request, "urlopen", open_url)
    monkeypatch.setattr(
        additive_companion,
        "helper",
        lambda name: Importer if name == "import_v4_additive.py" else Prepare,
    )
    destination = tmp_path / "extracted"
    folder = additive_companion.download("abc123", destination)
    assert folder == destination
    assert (tmp_path / "beatsaver-abc123-original.zip").read_bytes() == zip_bytes
    assert (folder / "beatsaver-metadata.json").is_file()
