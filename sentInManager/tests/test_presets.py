# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from tools.sentInManager_presets import (
    load_preset_state, load_presets, save_preset_state, save_presets,
)


class PresetTests(unittest.TestCase):
    def test_saved_paths_survive_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "prefs", "sentInManager_presets.json")
            self.assertEqual(load_presets(path), {})
            presets = {
                "원청 rig": {
                    "base_dir": "Y:/원청",
                    "folder_template": "{date}_컨펌요청/rig",
                }
            }
            save_presets(path, presets)
            expected = dict(presets)
            expected["원청 rig"] = dict(presets["원청 rig"], exclusions="")
            self.assertEqual(load_presets(path), expected)
            with open(path, "r", encoding="utf-8") as stream:
                self.assertEqual(json.load(stream)["version"], 3)

    def test_last_selected_preset_survives_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "sentInManager_presets.json")
            presets = {"render": {
                "base_dir": "Y:/원청", "folder_template": "renders",
                "exclusions": "_backup, uselist.ods",
            }}
            save_preset_state(path, presets, "render", "_backup")
            self.assertEqual(load_preset_state(path)["last_selected"], "render")
            self.assertEqual(load_preset_state(path)["presets"], presets)
            self.assertEqual(load_preset_state(path)["last_exclusions"], "_backup")
            save_preset_state(path, {}, "")
            self.assertEqual(load_preset_state(path)["presets"], {})
            self.assertTrue(load_preset_state(path)["migrated_from_user"])

    def test_existing_version_two_presets_load_with_empty_exclusions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "sentInManager_presets.json")
            with open(path, "w", encoding="utf-8") as stream:
                json.dump({
                    "version": 2, "migrated_from_user": True,
                    "last_selected": "rig",
                    "presets": {"rig": {
                        "base_dir": "Y:/원청", "folder_template": "rig",
                    }},
                }, stream)
            state = load_preset_state(path)
            self.assertEqual(state["presets"]["rig"]["exclusions"], "")
            self.assertEqual(state["last_exclusions"], "")
            self.assertEqual(state["last_selected"], "rig")


if __name__ == "__main__":
    unittest.main()
