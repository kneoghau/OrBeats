"""Bounded, in-place map repairs for known additive-import refusals.

Repairs operate only on a private working copy. The caller must rerun the
normal importer after every verified change; a repair is not proof of import
success.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import tempfile
from pathlib import Path

DEFAULT_MAX_BEAT = 302.68685714285715
REPAIR_NAMES = (
    "wall_duration.py",
    "stripchroma.py",
    "addmissingpreview.py",
    "beat_position.py",
)

_ERROR_REPAIRS = (
    ("invalid wall duration", "wall_duration.py"),
    ("unsupported v2 event/rotation/mod data", "stripchroma.py"),
    ("unsupported v3 custom/mod data", "stripchroma.py"),
    ("preview needs nonnegative start, positive duration and at least1second of audio",
     "addmissingpreview.py"),
    ("invalid v2 editor bpm marker values", "beat_position.py"),
    ("invalid beat position", "beat_position.py"),
)


def repair_for_error(error: str) -> str | None:
    """Return the supplied script for a recognized import error."""
    folded = " ".join(str(error).casefold().split())
    return next((script for phrase, script in _ERROR_REPAIRS if phrase in folded), None)


def _json_files(folder: Path) -> list[Path]:
    files = sorted(
        (path for path in folder.iterdir()
         if path.is_file() and path.suffix.casefold() == ".dat"),
        key=lambda path: path.name.casefold(),
    )
    if any(path.is_symlink() for path in files):
        raise ValueError("Map repair refuses symlinked .dat files")
    return files


def _write_json(path: Path, data: object) -> None:
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.repair-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _read_json(path: Path) -> object:
    def reject_constant(value):
        raise ValueError(f"invalid JSON number {value}")

    with path.open(encoding="utf-8-sig") as stream:
        return json.load(stream, parse_constant=reject_constant)


def _valid_number(value: object) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _fix_wall_durations(data: object) -> bool:
    if not isinstance(data, dict) or not isinstance(data.get("_obstacles"), list):
        return False
    kept = []
    changed = False
    for obstacle in data["_obstacles"]:
        if not isinstance(obstacle, dict):
            kept.append(obstacle)
            continue
        start, duration = obstacle.get("_time"), obstacle.get("_duration")
        if not (_valid_number(start) and _valid_number(duration)):
            kept.append(obstacle)
            continue
        if start >= DEFAULT_MAX_BEAT:
            changed = True
            continue
        try:
            limit = DEFAULT_MAX_BEAT - start
        except OverflowError:
            kept.append(obstacle)
            continue
        if limit <= 0:
            changed = True
            continue
        if duration > limit:
            fixed_duration = math.floor(limit * 1_000_000) / 1_000_000
            if fixed_duration != duration:
                obstacle = dict(obstacle, _duration=fixed_duration)
                changed = True
        kept.append(obstacle)
    if changed:
        data["_obstacles"] = kept
    return changed


def _in_range(value: object, low: float, high: float) -> bool:
    return (type(value) in (int, float) and low <= value <= high)


def _is_fake(obj: dict) -> bool:
    custom = obj.get("_customData", obj.get("customData"))
    if isinstance(custom, dict) and custom.get("_fake"):
        return True
    return bool(obj.get("_fake"))


def _keep_v2_note(note: dict) -> bool:
    return (
        not _is_fake(note)
        and _in_range(note.get("_lineIndex"), 0, 3)
        and _in_range(note.get("_lineLayer"), 0, 2)
        and note.get("_type") in (0, 1, 3)
        and _in_range(note.get("_cutDirection", 0), 0, 8)
    )


def _keep_v2_obstacle(obstacle: dict) -> bool:
    return (
        not _is_fake(obstacle)
        and _in_range(obstacle.get("_lineIndex"), 0, 3)
        and obstacle.get("_type") in (0, 1)
        and _in_range(obstacle.get("_width"), 1, 4)
        and _in_range(obstacle.get("_duration"), 0, math.inf)
    )


def _keep_v3_note(note: dict) -> bool:
    return not _is_fake(note) and _in_range(note.get("x"), 0, 3) and _in_range(note.get("y"), 0, 2)


def _keep_v3_obstacle(obstacle: dict) -> bool:
    return (
        not _is_fake(obstacle)
        and _in_range(obstacle.get("x"), 0, 3)
        and _in_range(obstacle.get("y"), 0, 2)
        and _in_range(obstacle.get("w"), 1, 4)
        and _in_range(obstacle.get("h"), 1, 5)
        and _in_range(obstacle.get("d"), 0, math.inf)
    )


_FILTERS = {
    "_notes": _keep_v2_note,
    "_obstacles": _keep_v2_obstacle,
    "colorNotes": _keep_v3_note,
    "bombNotes": _keep_v3_note,
    "obstacles": _keep_v3_obstacle,
}
_CUSTOM_KEYS = {"_customData", "customData"}
_REQUIREMENT_KEYS = {"_requirements", "_suggestions", "requirements", "suggestions"}
_CUSTOM_EXTENSIONS = {"chroma", "noodle extensions", "mapping extensions"}


def _strip_custom_data(node: object) -> None:
    if isinstance(node, dict):
        for key in list(node):
            if key in _CUSTOM_KEYS:
                del node[key]
            else:
                _strip_custom_data(node[key])
    elif isinstance(node, list):
        for item in node:
            _strip_custom_data(item)


def _clean_requirements(node: object) -> None:
    if isinstance(node, dict):
        for key in list(node):
            value = node[key]
            if key in _REQUIREMENT_KEYS and isinstance(value, list):
                kept = [
                    item for item in value
                    if not (isinstance(item, str) and item.strip().casefold() in _CUSTOM_EXTENSIONS)
                ]
                if kept:
                    node[key] = kept
                else:
                    del node[key]
            else:
                _clean_requirements(value)
    elif isinstance(node, list):
        for item in node:
            _clean_requirements(item)


def _strip_chroma(data: object, *, info_file: bool) -> bool:
    if not isinstance(data, dict):
        return False
    before = json.dumps(data, sort_keys=True, ensure_ascii=False)
    if info_file:
        _clean_requirements(data)
    else:
        for key, keep in _FILTERS.items():
            if isinstance(data.get(key), list):
                if any(not isinstance(item, dict) for item in data[key]):
                    raise ValueError(f"{key} contains a non-object item")
                data[key] = [item for item in data[key] if keep(item)]
        _strip_custom_data(data)
    return before != json.dumps(data, sort_keys=True, ensure_ascii=False)


def _fix_preview(data: object) -> bool:
    if not isinstance(data, dict):
        return False
    changed = False
    for key, value in (("_previewStartTime", 12.0), ("_previewDuration", 10.0)):
        if key not in data or data[key] is None or data[key] == 0:
            data[key] = value
            changed = True
    return changed


def _fix_beat_positions(node: object) -> bool:
    changed = False
    if isinstance(node, dict):
        for key, value in list(node.items()):
            if key in {"_time", "b"} and _valid_number(value) and value < 0:
                node[key] = 0
                changed = True
            changed = _fix_beat_positions(node[key]) or changed
    elif isinstance(node, list):
        for item in node:
            changed = _fix_beat_positions(item) or changed
    return changed


def apply_repair(folder: str | Path, script: str) -> list[str]:
    """Apply one supplied script's behavior and list semantically changed files."""
    if script not in REPAIR_NAMES:
        raise ValueError("Unknown map repair script")
    root = Path(folder)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Map repair requires a real map directory")
    files = _json_files(root)
    changed_files = []
    for path in files:
        is_info = path.name.casefold() == "info.dat"
        if script == "wall_duration.py" and is_info:
            continue
        if script == "addmissingpreview.py" and not is_info:
            continue
        original = _read_json(path)
        data = json.loads(json.dumps(original))
        if script == "wall_duration.py":
            changed = _fix_wall_durations(data)
        elif script == "stripchroma.py":
            changed = _strip_chroma(data, info_file=is_info)
        elif script == "addmissingpreview.py":
            changed = _fix_preview(data)
        else:
            changed = False if is_info else _fix_beat_positions(data)
        if changed and data != original:
            _write_json(path, data)
            changed_files.append(path.name)
    return changed_files


def _copy_working_map(source: Path, destination: Path) -> Path:
    if source.is_symlink() or not source.is_dir() or destination.exists():
        raise ValueError("Cannot create a safe map-repair working copy")
    if any(path.is_symlink() for path in source.rglob("*")):
        raise ValueError("Map repair refuses a source directory containing symlinks")
    shutil.copytree(source, destination, symlinks=True)
    return destination


def process_with_repairs(source: str | Path, working_copy: str | Path, process,
                         on_repair=None):
    """Run processing, repair one matching error, then rerun from the start.

    At most one run of each script is allowed per map. Processing receives the
    original folder until a repair is needed, then only the private working copy.
    """
    source_path = Path(source)
    working_path = source_path
    copy_path = Path(working_copy)
    attempted: set[str] = set()
    while True:
        try:
            return process(working_path), working_path
        except ValueError as error:
            script = repair_for_error(str(error))
            if script is None or script in attempted or len(attempted) >= len(REPAIR_NAMES):
                raise
            if working_path == source_path:
                try:
                    working_path = _copy_working_map(source_path, copy_path)
                except (OSError, ValueError) as copy_error:
                    raise ValueError(f"{error}; could not prepare safe repair copy: {copy_error}") from error
            attempted.add(script)
            try:
                changed = apply_repair(working_path, script)
            except (OSError, ValueError, json.JSONDecodeError) as repair_error:
                raise ValueError(f"{error}; automatic repair {script} failed: {repair_error}") from error
            if not changed:
                raise ValueError(f"{error}; automatic repair {script} made no applicable change") from error
            if on_repair:
                on_repair(script, changed)
