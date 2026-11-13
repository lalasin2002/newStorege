# -*- coding: utf-8 -*-
"""프로젝트에 포함되는 제출 경로 프리셋과 마지막 선택 상태."""

import json
import os
import tempfile


def load_preset_state(path):
    if not os.path.isfile(path):
        return {
            "presets": {}, "last_selected": "", "last_exclusions": "",
            "migrated_from_user": False,
        }
    with open(path, "r", encoding="utf-8") as stream:
        stored = json.load(stream)
    entries = stored.get("presets", {}) if isinstance(stored, dict) else {}
    if not isinstance(entries, dict):
        raise ValueError("프리셋 데이터 형식이 올바르지 않습니다.")
    result = {}
    for name, value in entries.items():
        if (
            isinstance(name, str)
            and isinstance(value, dict)
            and isinstance(value.get("base_dir"), str)
            and isinstance(value.get("folder_template", ""), str)
            and isinstance(value.get("exclusions", ""), str)
        ):
            result[name] = {
                "base_dir": value["base_dir"],
                "folder_template": value.get("folder_template", ""),
                "exclusions": value.get("exclusions", ""),
            }
    selected = stored.get("last_selected", "") if isinstance(stored, dict) else ""
    if not isinstance(selected, str) or selected not in result:
        selected = ""
    migrated = bool(stored.get("migrated_from_user", False)) if isinstance(stored, dict) else False
    last_exclusions = stored.get("last_exclusions", "") if isinstance(stored, dict) else ""
    if not isinstance(last_exclusions, str):
        last_exclusions = ""
    return {
        "presets": result, "last_selected": selected,
        "last_exclusions": last_exclusions, "migrated_from_user": migrated,
    }


def load_presets(path):
    return load_preset_state(path)["presets"]


def save_preset_state(path, presets, last_selected="", last_exclusions=""):
    parent = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(parent):
        os.makedirs(parent)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=parent, prefix="sentin_", suffix=".json",
            delete=False
        ) as stream:
            temporary_path = stream.name
            json.dump({
                "version": 3,
                "migrated_from_user": True,
                "last_selected": last_selected if last_selected in presets else "",
                "last_exclusions": last_exclusions,
                "presets": presets,
            }, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)


def save_presets(path, presets):
    save_preset_state(path, presets)
