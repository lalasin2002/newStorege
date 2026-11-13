# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

from tools.sentInManager_core import (
    CopyError, copy_plan, latest_scene_file, parse_exclusions, resolve_submission_dir,
    validate_submission,
)


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.source_dir = os.path.join(self.temporary.name, "work")
        self.destination_dir = os.path.join(self.temporary.name, "sent")
        os.makedirs(self.source_dir)
        os.makedirs(self.destination_dir)
        self.scene = os.path.join(self.source_dir, "shot.ma")
        with open(self.scene, "wb") as stream:
            stream.write(b"maya scene data")

    def test_latest_scene_blocks_older_selection(self):
        newer = os.path.join(self.source_dir, "shot_v2.mb")
        with open(newer, "wb") as stream:
            stream.write(b"newer scene")
        os.utime(newer, (os.path.getmtime(self.scene) + 10, os.path.getmtime(self.scene) + 10))
        self.assertEqual(latest_scene_file(self.source_dir), newer)
        plan, issues, warnings = validate_submission(
            self.scene, False, [self.scene], self.destination_dir
        )
        self.assertTrue(any("shot_v2.mb" in issue for issue in issues))
        self.assertTrue(any("낮은" in issue for issue in issues))
        self.assertTrue(any("shot_v2.mb" in warning for warning in warnings))

    def test_open_maya_scene_save_state_does_not_block_disk_file(self):
        plan, issues, warnings = validate_submission(
            self.scene, True, [self.scene], self.destination_dir
        )
        self.assertEqual(issues, [])
        self.assertEqual(len(plan), 1)
        self.assertEqual(warnings, [])
        plan, issues, _ = validate_submission(
            "", False, [self.scene], self.destination_dir, source_dir=self.source_dir
        )
        self.assertEqual(issues, [])
        self.assertEqual(len(plan), 1)

    def test_higher_version_wins_even_when_low_version_was_touched_later(self):
        low = os.path.join(self.source_dir, "test_v01.mb")
        high = os.path.join(self.source_dir, "test_v02.mb")
        for path in (low, high):
            with open(path, "wb") as stream:
                stream.write(b"versioned rig")
        os.utime(high, (1000, 1000))
        os.utime(low, (2000, 2000))
        os.utime(self.scene, (500, 500))
        self.assertEqual(latest_scene_file(self.source_dir), high)
        _, issues, _ = validate_submission(
            self.scene, False, [low], self.destination_dir
        )
        self.assertTrue(any("test_v02.mb" in issue for issue in issues))
        _, issues, _ = validate_submission(
            self.scene, False, [low, high], self.destination_dir
        )
        self.assertTrue(any("낮은 버전" in issue for issue in issues))
        plan, issues, _ = validate_submission(
            self.scene, False, [high], self.destination_dir,
            folder_template="{scene}/rig",
        )
        self.assertEqual(issues, [])
        self.assertEqual([entry["source"] for entry in plan], [high])
        self.assertEqual(
            plan[0]["target"],
            os.path.join(self.destination_dir, "test_v02", "rig", "test_v02.mb"),
        )

    def test_nested_file_preserved_and_existing_file_not_overwritten(self):
        subdir = os.path.join(self.source_dir, "textures")
        os.makedirs(subdir)
        texture = os.path.join(subdir, "diffuse.png")
        with open(texture, "wb") as stream:
            stream.write(b"texture")
        plan, issues, _ = validate_submission(
            self.scene, False, [self.scene, texture], self.destination_dir
        )
        self.assertEqual(issues, [])
        copied = copy_plan(plan)
        self.assertEqual(len(copied), 2)
        target = os.path.join(self.destination_dir, "textures", "diffuse.png")
        with open(target, "rb") as stream:
            self.assertEqual(stream.read(), b"texture")
        _, issues, _ = validate_submission(
            self.scene, False, [self.scene, texture], self.destination_dir
        )
        self.assertTrue(any("이미 있습니다" in issue for issue in issues))
        with open(target, "rb") as stream:
            self.assertEqual(stream.read(), b"texture")

    def test_copy_rolls_back_when_source_changes(self):
        extra = os.path.join(self.source_dir, "extra.txt")
        with open(extra, "wb") as stream:
            stream.write(b"before")
        plan, issues, _ = validate_submission(
            self.scene, False, [self.scene, extra], self.destination_dir
        )
        self.assertEqual(issues, [])
        with open(extra, "ab") as stream:
            stream.write(b" after")
        with self.assertRaises(CopyError) as result:
            copy_plan(plan)
        self.assertEqual(result.exception.completed, [])
        self.assertFalse(os.path.exists(os.path.join(self.destination_dir, "shot.ma")))
        self.assertFalse(os.path.exists(os.path.join(self.destination_dir, "extra.txt")))

    def test_manual_source_and_nested_submission_folder(self):
        manual_dir = os.path.join(self.temporary.name, "rig_work")
        os.makedirs(manual_dir)
        rig = os.path.join(manual_dir, "test_v01.mb")
        with open(rig, "wb") as stream:
            stream.write(b"rig scene")
        template = "{date}_컨펌요청/rig"
        final_dir = os.path.join(self.destination_dir, "20260915_컨펌요청", "rig")
        self.assertEqual(
            resolve_submission_dir(
                self.destination_dir, template, self.scene, date_text="20260915"
            ),
            final_dir,
        )
        plan, issues, warnings = validate_submission(
            self.scene, False, [rig], self.destination_dir,
            source_dir=manual_dir, folder_template="20260915_컨펌요청/rig",
        )
        self.assertEqual(issues, [])
        self.assertTrue(warnings)
        self.assertFalse(os.path.exists(final_dir))
        self.assertEqual(plan[0]["target"], os.path.join(final_dir, "test_v01.mb"))
        copy_plan(plan)
        with open(plan[0]["target"], "rb") as stream:
            self.assertEqual(stream.read(), b"rig scene")

    def test_invalid_nested_paths_block_submission(self):
        for template in ("../outside", "Y:/outside", "{unknown}/rig", "CON/rig"):
            with self.subTest(template=template):
                _, issues, _ = validate_submission(
                    self.scene, False, [self.scene], self.destination_dir,
                    folder_template=template,
                )
                self.assertTrue(issues)
                self.assertFalse(os.path.exists(os.path.join(self.temporary.name, "outside")))
        blocker = os.path.join(self.destination_dir, "20260915_컨펌요청")
        with open(blocker, "wb") as stream:
            stream.write(b"existing")
        _, issues, _ = validate_submission(
            self.scene, False, [self.scene], self.destination_dir,
            folder_template="20260915_컨펌요청/rig",
        )
        self.assertTrue(any("파일이 있습니다" in issue for issue in issues))

    def test_failure_removes_new_submission_folders(self):
        extra = os.path.join(self.source_dir, "extra.txt")
        with open(extra, "wb") as stream:
            stream.write(b"before")
        plan, issues, _ = validate_submission(
            self.scene, False, [self.scene, extra], self.destination_dir,
            folder_template="20260915_컨펌요청/rig",
        )
        self.assertEqual(issues, [])
        with open(extra, "ab") as stream:
            stream.write(b" after")
        with self.assertRaises(CopyError):
            copy_plan(plan)
        self.assertFalse(os.path.exists(
            os.path.join(self.destination_dir, "20260915_컨펌요청")
        ))

    def test_folder_submission_preserves_files_and_empty_directories(self):
        maps = os.path.join(self.source_dir, "maps")
        empty = os.path.join(maps, "unused")
        os.makedirs(empty)
        texture = os.path.join(maps, "body.png")
        with open(texture, "wb") as stream:
            stream.write(b"texture")
        plan, issues, _ = validate_submission(
            self.scene, False, [maps, texture], self.destination_dir,
            source_dir=self.source_dir, folder_template="review",
        )
        self.assertEqual(issues, [])
        self.assertEqual(sum(entry["kind"] == "file" for entry in plan), 1)
        self.assertEqual(sum(entry["kind"] == "directory" for entry in plan), 2)
        self.assertEqual(len(copy_plan(plan)), 1)
        self.assertTrue(os.path.isdir(os.path.join(self.destination_dir, "review", "maps", "unused")))
        with open(os.path.join(self.destination_dir, "review", "maps", "body.png"), "rb") as stream:
            self.assertEqual(stream.read(), b"texture")

    def test_folder_with_older_scene_version_is_blocked(self):
        scenes = os.path.join(self.source_dir, "renders")
        os.makedirs(scenes)
        low = os.path.join(scenes, "shot_v01.mb")
        high = os.path.join(scenes, "shot_v02.mb")
        for path in (low, high):
            with open(path, "wb") as stream:
                stream.write(b"scene")
        _, issues, _ = validate_submission(
            self.scene, False, [scenes], self.destination_dir, source_dir=self.source_dir,
        )
        self.assertTrue(any("shot_v01.mb" in issue for issue in issues))

    def test_folder_submission_rolls_back_files_and_folders_on_change(self):
        maps = os.path.join(self.source_dir, "maps")
        os.makedirs(maps)
        texture = os.path.join(maps, "body.png")
        with open(texture, "wb") as stream:
            stream.write(b"before")
        plan, issues, _ = validate_submission(
            self.scene, False, [maps], self.destination_dir,
            source_dir=self.source_dir, folder_template="review",
        )
        self.assertEqual(issues, [])
        with open(texture, "ab") as stream:
            stream.write(b" after")
        with self.assertRaises(CopyError):
            copy_plan(plan)
        self.assertFalse(os.path.exists(os.path.join(self.destination_dir, "review")))

    def test_exclusions_skip_matching_files_and_subfolders(self):
        maps = os.path.join(self.source_dir, "maps")
        backup = os.path.join(maps, "_backup_old")
        os.makedirs(backup)
        files = {
            os.path.join(backup, "old.png"): b"old",
            os.path.join(maps, "uselist.ods"): b"list",
            os.path.join(maps, "body.png"): b"body",
        }
        for path, data in files.items():
            with open(path, "wb") as stream:
                stream.write(data)
        self.assertEqual(parse_exclusions(" _backup, uselist.ods, _BACKUP "),
                         ("_backup", "uselist.ods"))
        plan, issues, _ = validate_submission(
            self.scene, False, [maps], self.destination_dir, source_dir=self.source_dir,
            exclusions="_backup, uselist.ods",
        )
        self.assertEqual(issues, [])
        self.assertEqual([entry["source"] for entry in plan if entry["kind"] == "file"],
                         [os.path.join(maps, "body.png")])
        copy_plan(plan)
        self.assertFalse(os.path.exists(os.path.join(self.destination_dir, "maps", "_backup_old")))
        self.assertFalse(os.path.exists(os.path.join(self.destination_dir, "maps", "uselist.ods")))
        self.assertTrue(os.path.isfile(os.path.join(self.destination_dir, "maps", "body.png")))
        _, issues, _ = validate_submission(
            self.scene, False, [backup], self.destination_dir, source_dir=self.source_dir,
            exclusions="_backup",
        )
        self.assertTrue(any("검색 제외" in issue for issue in issues))

    def test_exclusions_cannot_allow_older_scene_submission(self):
        low = os.path.join(self.source_dir, "shot_v01.mb")
        high = os.path.join(self.source_dir, "shot_v02.mb")
        for path in (low, high):
            with open(path, "wb") as stream:
                stream.write(b"scene")
        os.utime(high, (os.path.getmtime(self.scene) + 10,
                        os.path.getmtime(self.scene) + 10))
        _, issues, _ = validate_submission(
            self.scene, False, [low], self.destination_dir, source_dir=self.source_dir,
            exclusions="v02",
        )
        self.assertTrue(any("검색 제외" in issue for issue in issues))
        self.assertTrue(any("낮은 버전" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
