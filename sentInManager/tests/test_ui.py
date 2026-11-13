# -*- coding: utf-8 -*-
"""Maya 없이 Qt 화면과 씬 경로 연동을 확인한다."""

import os
import json
import sys
import tempfile
import types
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6 import QtCore, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtWidgets

maya = types.ModuleType("maya")
maya.__path__ = []
maya_cmds = types.ModuleType("maya.cmds")
maya_ui = types.ModuleType("maya.OpenMayaUI")
maya_ui.MQtUtil = types.SimpleNamespace(mainWindow=lambda: 0)
scene_holder = {"path": "", "modified": False, "project": ""}


def fake_file(**kwargs):
    if kwargs.get("sceneName"):
        return scene_holder["path"]
    if kwargs.get("modified"):
        return scene_holder["modified"]
    raise AssertionError(kwargs)


maya_cmds.file = fake_file
def fake_workspace(**kwargs):
    if kwargs.get("query") and "fileRuleEntry" in kwargs:
        raise TypeError("fileRuleEntry cannot be combined with query=True")
    if kwargs.get("rootDirectory"):
        return scene_holder["project"]
    if kwargs.get("fileRuleEntry") == "scene":
        return "scenes"
    raise AssertionError(kwargs)


maya_cmds.workspace = fake_workspace
sys.modules["maya"] = maya
sys.modules["maya.cmds"] = maya_cmds
sys.modules["maya.OpenMayaUI"] = maya_ui

import sentInManager


class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        cls.preferences = tempfile.TemporaryDirectory()
        maya_cmds.internalVar = lambda **kwargs: cls.preferences.name

    @classmethod
    def tearDownClass(cls):
        cls.preferences.cleanup()

    def setUp(self):
        self.preset_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.preset_dir.cleanup)
        old_path = sentInManager.config.PRESET_PATH
        sentInManager.config.PRESET_PATH = os.path.join(
            self.preset_dir.name, "sentInManager_presets.json"
        )
        self.addCleanup(setattr, sentInManager.config, "PRESET_PATH", old_path)

    def test_scene_directory_and_latest_file_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "work")
            target = os.path.join(directory, "sent")
            os.makedirs(source)
            os.makedirs(target)
            scene = os.path.join(source, "shot.ma")
            with open(scene, "wb") as stream:
                stream.write(b"maya")
            scene_holder["path"] = scene
            dialog = sentInManager.DesignerUI()
            try:
                self.assertEqual(dialog.currentPath_Le.text(), scene)
                self.assertEqual(dialog.sceneDirectory_Le.text(), source)
                self.assertIn("shot.ma", dialog.latestScene_Label.text())
                self.assertTrue(dialog.treeView.model())
                self.assertFalse(dialog.submit_Btn.isEnabled())

                event_loop = QtCore.QEventLoop()
                QtCore.QTimer.singleShot(700, event_loop.quit)
                (getattr(event_loop, "exec", None) or event_loop.exec_)()
                self.assertTrue(any(
                    os.path.normcase(os.path.realpath(path)) ==
                    os.path.normcase(os.path.realpath(scene))
                    for path in dialog._selected_paths()
                ))
                dialog.sentInPath_Le.setText(target)
                plan, issues, _ = dialog._preflight()
                self.assertEqual(issues, [])
                self.assertEqual(len(plan), 1)
                self.assertTrue(dialog.submit_Btn.isEnabled())
            finally:
                dialog.close()

    def test_final_confirmation_requires_explicit_check(self):
        scene_holder["path"] = ""
        dialog = sentInManager.DesignerUI()
        states = []

        def inspect_confirmation():
            confirmation = self.app.activeModalWidget()
            checkbox = confirmation.findChild(QtWidgets.QCheckBox)
            buttons = confirmation.findChild(QtWidgets.QDialogButtonBox)
            submit = buttons.button(QtWidgets.QDialogButtonBox.Ok)
            states.append(submit.isEnabled())
            checkbox.setChecked(True)
            states.append(submit.isEnabled())
            submit.click()

        try:
            QtCore.QTimer.singleShot(0, inspect_confirmation)
            approved = dialog._confirm_submission([], [])
            self.assertEqual(states, [False, True])
            self.assertTrue(approved)
        finally:
            dialog.close()

    def test_poll_tracks_newer_scene_without_reselecting_files(self):
        with tempfile.TemporaryDirectory() as directory:
            scene = os.path.join(directory, "shot.ma")
            with open(scene, "wb") as stream:
                stream.write(b"maya")
            scene_holder["path"] = scene
            dialog = sentInManager.DesignerUI()
            try:
                newer = os.path.join(directory, "shot_v2.mb")
                with open(newer, "wb") as stream:
                    stream.write(b"newer")
                os.utime(newer, (os.path.getmtime(scene) + 10, os.path.getmtime(scene) + 10))
                dialog._poll_scene_state()
                self.assertIn("shot_v2.mb", dialog.latestScene_Label.text())
                self.assertEqual(dialog.currentPath_Le.text(), scene)
                self.assertFalse(dialog.submit_Btn.isEnabled())
                _, issues, _ = dialog._preflight()
                self.assertTrue(any("shot_v2.mb" in issue for issue in issues))
            finally:
                dialog.close()

    def test_manual_source_and_saved_destination_preset(self):
        with tempfile.TemporaryDirectory() as directory:
            scene_dir = os.path.join(directory, "scene")
            manual_dir = os.path.join(directory, "rig_work")
            destination = os.path.join(directory, "sent")
            for path in (scene_dir, manual_dir, destination):
                os.makedirs(path)
            scene = os.path.join(scene_dir, "shot.ma")
            rig = os.path.join(manual_dir, "test_v01.mb")
            for path in (scene, rig):
                with open(path, "wb") as stream:
                    stream.write(b"maya")
            scene_holder["path"] = scene
            dialog = sentInManager.DesignerUI()
            try:
                dialog.sourcePath_Le.setText(manual_dir)
                dialog.sentInPath_Le.setText(destination)
                dialog.folderTemplate_Le.setText("20260915_컨펌요청/rig")
                event_loop = QtCore.QEventLoop()
                QtCore.QTimer.singleShot(700, event_loop.quit)
                (getattr(event_loop, "exec", None) or event_loop.exec_)()
                self.assertEqual(dialog.source_directory, manual_dir)
                self.assertTrue(any(
                    os.path.normcase(os.path.realpath(path)) ==
                    os.path.normcase(os.path.realpath(rig))
                    for path in dialog._selected_paths()
                ))
                self.assertIn("20260915_컨펌요청", dialog.finalPath_Label.text())
                plan, issues, _ = dialog._preflight()
                self.assertEqual(issues, [])
                self.assertEqual(plan[0]["source"], rig)
                dialog._store_preset("원청 rig")
                self.assertIn("원청 rig", dialog.presets)

                dialog.sentInPath_Le.clear()
                dialog.folderTemplate_Le.clear()
                dialog.preset_Combo.setCurrentIndex(0)
                dialog.preset_Combo.setCurrentIndex(
                    dialog.preset_Combo.findText("원청 rig")
                )
                self.assertEqual(dialog.sentInPath_Le.text(), destination)
                self.assertEqual(dialog.folderTemplate_Le.text(), "20260915_컨펌요청/rig")
                reopened = sentInManager.DesignerUI()
                try:
                    self.assertEqual(reopened.preset_Combo.currentText(), "원청 rig")
                    self.assertEqual(reopened.sentInPath_Le.text(), destination)
                    self.assertEqual(reopened.folderTemplate_Le.text(), "20260915_컨펌요청/rig")
                finally:
                    reopened.close()
            finally:
                dialog.close()

    def test_folder_only_submit_copies_nested_files_and_empty_folders(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "work")
            destination = os.path.join(directory, "sent")
            maps = os.path.join(source, "maps")
            empty = os.path.join(maps, "empty")
            backup = os.path.join(maps, "_backup")
            os.makedirs(empty)
            os.makedirs(backup)
            os.makedirs(destination)
            texture = os.path.join(maps, "body.png")
            with open(texture, "wb") as stream:
                stream.write(b"texture")
            with open(os.path.join(backup, "old.png"), "wb") as stream:
                stream.write(b"old")
            with open(os.path.join(maps, "uselist.ods"), "wb") as stream:
                stream.write(b"list")
            scene_holder.update(path="", modified=False, project="")
            dialog = sentInManager.DesignerUI()
            try:
                dialog.sourcePath_Le.setText(source)
                dialog.exclude_Le.setText("_backup, uselist.ods")
                event_loop = QtCore.QEventLoop()
                QtCore.QTimer.singleShot(700, event_loop.quit)
                (getattr(event_loop, "exec", None) or event_loop.exec_)()
                index = dialog.file_proxy.mapFromSource(dialog.file_model.index(maps))
                self.assertTrue(index.isValid())
                dialog.treeView.selectionModel().select(
                    index, QtCore.QItemSelectionModel.ClearAndSelect |
                    QtCore.QItemSelectionModel.Rows,
                )
                dialog.sentInPath_Le.setText(destination)
                dialog.validate_Btn.click()
                self.assertTrue(dialog.submit_Btn.isEnabled())
                plan, issues, _ = dialog._preflight()
                self.assertEqual(issues, [])
                self.assertTrue(any(entry["kind"] == "directory" for entry in plan))
                with mock.patch.object(dialog, "_confirm_submission", return_value=True), \
                     mock.patch.object(QtWidgets.QMessageBox, "information"):
                    dialog.submit_Btn.click()
                self.assertTrue(os.path.isdir(os.path.join(destination, "maps", "empty")))
                self.assertFalse(os.path.exists(os.path.join(destination, "maps", "_backup")))
                self.assertFalse(os.path.exists(os.path.join(destination, "maps", "uselist.ods")))
                with open(os.path.join(destination, "maps", "body.png"), "rb") as stream:
                    self.assertEqual(stream.read(), b"texture")
            finally:
                dialog.close()

    def test_exclusions_hide_names_and_refresh_rescans_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "work")
            backup = os.path.join(source, "_backup")
            os.makedirs(backup)
            scene = os.path.join(source, "shot.ma")
            excluded_file = os.path.join(source, "uselist.ods")
            for path in (scene, excluded_file):
                with open(path, "wb") as stream:
                    stream.write(b"data")
            scene_holder.update(path=scene, modified=False, project="")
            dialog = sentInManager.DesignerUI()
            try:
                dialog.exclude_Le.setText(" _backup, uselist.ods ")
                event_loop = QtCore.QEventLoop()
                QtCore.QTimer.singleShot(700, event_loop.quit)
                (getattr(event_loop, "exec", None) or event_loop.exec_)()
                self.assertFalse(dialog.file_proxy.mapFromSource(
                    dialog.file_model.index(backup)
                ).isValid())
                self.assertFalse(dialog.file_proxy.mapFromSource(
                    dialog.file_model.index(excluded_file)
                ).isValid())
                self.assertTrue(dialog.file_proxy.mapFromSource(
                    dialog.file_model.index(scene)
                ).isValid())
                self.assertTrue(any(
                    os.path.normcase(os.path.realpath(path)) ==
                    os.path.normcase(os.path.realpath(scene))
                    for path in dialog._selected_paths()
                ))

                added = os.path.join(source, "new_render.png")
                with open(added, "wb") as stream:
                    stream.write(b"render")
                old_model = dialog.file_model
                dialog.refreshFileList_Btn.click()
                self.assertIsNot(dialog.file_model, old_model)
                event_loop = QtCore.QEventLoop()
                QtCore.QTimer.singleShot(700, event_loop.quit)
                (getattr(event_loop, "exec", None) or event_loop.exec_)()
                self.assertTrue(dialog.file_proxy.mapFromSource(
                    dialog.file_model.index(added)
                ).isValid())
            finally:
                dialog.close()

    def test_tree_context_menu_adds_and_removes_exclusion(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "work")
            os.makedirs(source)
            scene = os.path.join(source, "shot.ma")
            backup = os.path.join(source, "_backup")
            with open(scene, "wb") as stream:
                stream.write(b"maya")
            os.makedirs(backup)
            scene_holder.update(path=scene, modified=False, project="")
            dialog = sentInManager.DesignerUI()
            try:
                dialog.show()
                self.app.processEvents()
                source_index = dialog.file_model.index(backup)
                index = dialog.file_proxy.mapFromSource(source_index)
                self.assertTrue(index.isValid())
                position = dialog.treeView.visualRect(index).center()
                self.assertEqual(dialog.treeView.indexAt(position), index)

                menu = dialog._build_tree_context_menu(position)
                action = menu.actions()[0]
                self.assertIn("_backup", action.text())
                self.assertTrue(action.isEnabled())
                action.trigger()
                self.assertEqual(dialog.exclude_Le.text(), "_backup")
                self.assertFalse(dialog.file_proxy.mapFromSource(source_index).isValid())

                menu = dialog._build_tree_context_menu(QtCore.QPoint(-1, -1))
                remove_menu = menu.actions()[1].menu()
                self.assertTrue(remove_menu.isEnabled())
                self.assertEqual(remove_menu.actions()[0].text(), "_backup")
                remove_menu.actions()[0].trigger()
                self.assertEqual(dialog.exclude_Le.text(), "")
                self.assertTrue(dialog.file_proxy.mapFromSource(source_index).isValid())

                file_index = dialog.file_proxy.mapFromSource(dialog.file_model.index(scene))
                file_menu = dialog._build_tree_context_menu(
                    dialog.treeView.visualRect(file_index).center()
                )
                self.assertIn("shot.ma", file_menu.actions()[0].text())
                file_menu.actions()[0].trigger()
                self.assertEqual(dialog.exclude_Le.text(), "shot.ma")
                self.assertFalse(dialog.file_proxy.mapFromSource(
                    dialog.file_model.index(scene)
                ).isValid())
            finally:
                dialog.close()

    def test_exclusions_saved_on_close_and_per_preset_switch(self):
        scene_holder.update(path="", modified=False, project="")
        dialog = sentInManager.DesignerUI()
        try:
            dialog.sentInPath_Le.setText("Y:/client")
            dialog.exclude_Le.setText("_backup")
            dialog._store_preset("rig")
            dialog.exclude_Le.setText("_backup, uselist.ods")
            dialog.preset_Combo.setCurrentIndex(0)
            dialog.exclude_Le.setText("render_old")
            dialog._store_preset("render")
            dialog.exclude_Le.setText("render_old, preview")
            dialog.preset_Combo.setCurrentIndex(dialog.preset_Combo.findText("rig"))
            self.assertEqual(dialog.exclude_Le.text(), "_backup, uselist.ods")
            dialog.exclude_Le.setText("_backup, uselist.ods, temp")
        finally:
            dialog.close()

        with open(sentInManager.config.PRESET_PATH, "r", encoding="utf-8") as stream:
            saved = json.load(stream)
        self.assertEqual(saved["version"], 3)
        self.assertEqual(saved["last_selected"], "rig")
        self.assertEqual(saved["last_exclusions"], "_backup, uselist.ods, temp")
        self.assertEqual(saved["presets"]["rig"]["exclusions"], "_backup, uselist.ods, temp")
        self.assertEqual(saved["presets"]["render"]["exclusions"], "render_old, preview")

        reopened = sentInManager.DesignerUI()
        try:
            self.assertEqual(reopened.preset_Combo.currentText(), "rig")
            self.assertEqual(reopened.exclude_Le.text(), "_backup, uselist.ods, temp")
            reopened.preset_Combo.setCurrentIndex(reopened.preset_Combo.findText("render"))
            self.assertEqual(reopened.exclude_Le.text(), "render_old, preview")
        finally:
            reopened.close()

    def test_exclusions_without_preset_restore_after_close(self):
        scene_holder.update(path="", modified=False, project="")
        dialog = sentInManager.DesignerUI()
        dialog.exclude_Le.setText("_backup, uselist.ods")
        dialog.close()
        reopened = sentInManager.DesignerUI()
        try:
            self.assertEqual(reopened.exclude_Le.text(), "_backup, uselist.ods")
            self.assertEqual(reopened.preset_Combo.currentIndex(), 0)
        finally:
            reopened.close()

    def test_buttons_choose_folders_create_open_and_save_preset(self):
        with tempfile.TemporaryDirectory() as directory:
            scene_dir = os.path.join(directory, "scene")
            manual_dir = os.path.join(directory, "manual")
            destination = os.path.join(directory, "sent")
            for path in (scene_dir, manual_dir, destination):
                os.makedirs(path)
            scene = os.path.join(scene_dir, "shot.ma")
            with open(scene, "wb") as stream:
                stream.write(b"maya")
            scene_holder.update(path=scene, modified=False, project="")
            dialog = sentInManager.DesignerUI()
            final_dir = os.path.join(destination, "20260915_컨펌요청", "rig")
            try:
                with mock.patch.object(
                    QtWidgets.QFileDialog, "getExistingDirectory",
                    side_effect=[manual_dir, manual_dir, destination],
                ) as picker:
                    dialog.sceneDirectory_select_Btn.click()
                    self.assertEqual(dialog.sceneDirectory_Le.text(), manual_dir)
                    self.assertEqual(dialog.sourcePath_Le.text(), manual_dir)
                    dialog.parentDirectory_Btn.click()
                    self.assertEqual(dialog.sceneDirectory_Le.text(), directory)
                    self.assertEqual(dialog.sourcePath_Le.text(), directory)
                    self.assertFalse(dialog.submit_Btn.isEnabled())
                    dialog.sourcePath_select_Btn.click()
                    self.assertEqual(dialog.sourcePath_Le.text(), manual_dir)
                    dialog.useSceneDirectory_Btn.click()
                    self.assertEqual(dialog.sourcePath_Le.text(), scene_dir)
                    self.assertEqual(dialog.sceneDirectory_Le.text(), scene_dir)
                    dialog.sentInPath_select_Btn.click()
                    self.assertEqual(dialog.sentInPath_Le.text(), destination)
                    self.assertEqual(picker.call_count, 3)

                dialog.folderTemplate_Le.setText("20260915_컨펌요청/rig")
                with mock.patch.object(dialog, "_open_directory") as opener:
                    dialog.openSubmissionFolder_Btn.click()
                    opener.assert_called_once_with(destination)
                    dialog.createFolder_Btn.click()
                    self.assertTrue(os.path.isdir(final_dir))
                    dialog.openSubmissionFolder_Btn.click()
                    opener.assert_called_with(final_dir)

                with mock.patch.object(
                    QtWidgets.QInputDialog, "getText", return_value=("원청 rig", True)
                ):
                    dialog.savePreset_Btn.click()
                self.assertIn("원청 rig", dialog.presets)
                dialog.sentInPath_Le.clear()
                dialog.folderTemplate_Le.clear()
                dialog.preset_Combo.setCurrentIndex(0)
                dialog.preset_Combo.setCurrentIndex(dialog.preset_Combo.findText("원청 rig"))
                self.assertEqual(dialog.sentInPath_Le.text(), destination)
                self.assertEqual(dialog.folderTemplate_Le.text(), "20260915_컨펌요청/rig")
                dialog.deletePreset_Btn.click()
                self.assertNotIn("원청 rig", dialog.presets)
                dialog.sentInPath_Le.setText(os.path.join(directory, "offline_client"))
                dialog.folderTemplate_Le.setText("{scene}/rig")
                dialog._store_preset("오프라인 원청")
                self.assertIn("오프라인 원청", dialog.presets)
            finally:
                dialog.close()

    def test_unsaved_scene_can_submit_latest_file_and_create_nested_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            project = os.path.join(directory, "project")
            source = os.path.join(project, "scenes")
            destination = os.path.join(directory, "sent")
            os.makedirs(source)
            os.makedirs(destination)
            latest = os.path.join(source, "test_v02.mb")
            with open(latest, "wb") as stream:
                stream.write(b"latest scene")
            scene_holder.update(path="", modified=True, project=project)
            dialog = sentInManager.DesignerUI()
            try:
                self.assertEqual(dialog.sourcePath_Le.text(), source)
                self.assertNotIn("저장", dialog.sceneState_Label.text())
                event_loop = QtCore.QEventLoop()
                QtCore.QTimer.singleShot(700, event_loop.quit)
                (getattr(event_loop, "exec", None) or event_loop.exec_)()
                self.assertTrue(any(
                    os.path.normcase(os.path.realpath(path)) ==
                    os.path.normcase(os.path.realpath(latest))
                    for path in dialog._selected_paths()
                ))
                dialog.sentInPath_Le.setText(destination)
                dialog.folderTemplate_Le.setText("20260915_컨펌요청/rig")
                dialog.validate_Btn.click()
                self.assertTrue(dialog.submit_Btn.isEnabled())
                final = os.path.join(destination, "20260915_컨펌요청", "rig")
                with mock.patch.object(dialog, "_confirm_submission", return_value=True), \
                     mock.patch.object(QtWidgets.QMessageBox, "information"):
                    dialog.submit_Btn.click()
                with open(os.path.join(final, "test_v02.mb"), "rb") as stream:
                    self.assertEqual(stream.read(), b"latest scene")
            finally:
                scene_holder.update(modified=False, project="")
                dialog.close()

    def test_open_scene_with_unsaved_changes_validates_disk_file(self):
        with tempfile.TemporaryDirectory() as directory:
            source = os.path.join(directory, "work")
            destination = os.path.join(directory, "sent")
            os.makedirs(source)
            os.makedirs(destination)
            scene = os.path.join(source, "test_v01.mb")
            with open(scene, "wb") as stream:
                stream.write(b"saved on disk")
            scene_holder.update(path=scene, modified=True, project="")
            dialog = sentInManager.DesignerUI()
            try:
                event_loop = QtCore.QEventLoop()
                QtCore.QTimer.singleShot(700, event_loop.quit)
                (getattr(event_loop, "exec", None) or event_loop.exec_)()
                dialog.sentInPath_Le.setText(destination)
                dialog.validate_Btn.click()
                self.assertTrue(dialog.submit_Btn.isEnabled())
                self.assertFalse(any(
                    "저장" in dialog.validation_List.item(index).text()
                    for index in range(dialog.validation_List.count())
                ))
            finally:
                scene_holder["modified"] = False
                dialog.close()


if __name__ == "__main__":
    unittest.main()
