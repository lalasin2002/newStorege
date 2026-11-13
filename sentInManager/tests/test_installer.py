# -*- coding: utf-8 -*-
"""Maya 명령을 흉내 내 설치 및 재설치 흐름을 확인한다."""

import ast
import importlib.util
import io
import os
import runpy
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


class FakeCommands(object):
    def __init__(self):
        self.buttons = {}
        self.dialogs = []
        self.selected_shelf = "Shelf1"
        self.saved_shelves = []

    def confirmDialog(self, **kwargs):
        self.dialogs.append(kwargs)

    def tabLayout(self, shelf_top, **kwargs):
        return self.selected_shelf

    def shelfLayout(self, shelf, **kwargs):
        return list(self.buttons)

    def saveAllShelves(self, shelf_top):
        self.saved_shelves.append(shelf_top)
        return True

    def shelfButton(self, *args, **kwargs):
        if kwargs.get("query"):
            if args[0] not in self.buttons:
                raise RuntimeError("Not a shelf button")
            return self.buttons[args[0]]["docTag"]
        if kwargs.get("edit"):
            self.buttons[args[0]].update(kwargs)
            return args[0]
        name = "Shelf1|button{}".format(len(self.buttons) + 1)
        self.buttons[name] = kwargs
        return name


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.commands = FakeCommands()
        maya = types.ModuleType("maya")
        maya.__path__ = []
        cmds = types.ModuleType("maya.cmds")
        mel = types.ModuleType("maya.mel")
        cmds.confirmDialog = self.commands.confirmDialog
        cmds.tabLayout = self.commands.tabLayout
        cmds.shelfLayout = self.commands.shelfLayout
        cmds.shelfButton = self.commands.shelfButton
        cmds.saveAllShelves = self.commands.saveAllShelves
        mel.eval = lambda command: "shelfTop"
        self.modules = patch.dict(sys.modules, {
            "maya": maya, "maya.cmds": cmds, "maya.mel": mel
        })
        self.modules.start()
        self.addCleanup(self.modules.stop)
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "install.py")
        spec = importlib.util.spec_from_file_location("sentin_installer_test", path)
        self.install = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.install)

    def test_drop_creates_and_second_drop_updates_one_button(self):
        button = self.install.onMayaDroppedPythonFile()
        self.assertEqual(len(self.commands.buttons), 1)
        command = self.commands.buttons[button]["command"]
        ast.parse(command)
        self.assertIn("sentInManager.show()", command)
        self.assertIn("[SentIn shelf] CLICK", command)
        self.assertIn("traceback.print_exc()", command)
        self.assertIn("sys.modules.pop('sentInManager_config', None)", command)
        self.assertIn("sys.modules.pop('sentInManager', None)", command)
        self.assertIn(repr(os.path.dirname(self.install.__file__)), command)
        self.assertEqual(self.commands.buttons[button]["sourceType"], "python")
        self.assertEqual(self.install.onMayaDroppedPythonFile(), button)
        self.assertEqual(len(self.commands.buttons), 1)
        self.assertEqual(self.commands.saved_shelves, ["shelfTop", "shelfTop"])
        self.assertIn("기존 버튼 갱신", self.commands.dialogs[-1]["message"])

    def test_missing_files_stop_before_creating_button(self):
        with tempfile.TemporaryDirectory() as directory:
            tool_dir = os.path.join(directory, "sentInManager")
            os.makedirs(tool_dir)
            self.install.__file__ = os.path.join(tool_dir, "install.py")
            self.assertIsNone(self.install.onMayaDroppedPythonFile())
            self.assertEqual(self.commands.buttons, {})
            self.assertIn("필수 파일", self.commands.dialogs[-1]["title"])
            self.assertIn(tool_dir, self.commands.dialogs[-1]["message"])
            self.assertIn("install.py", self.commands.dialogs[-1]["message"])

    def test_core_and_presets_exist_only_in_tools(self):
        root = os.path.dirname(os.path.dirname(__file__))
        for filename in ("sentInManager_core.py", "sentInManager_presets.py"):
            self.assertFalse(os.path.exists(os.path.join(root, filename)))
            self.assertTrue(os.path.isfile(os.path.join(root, "tools", filename)))

    def test_debug_prints_checked_paths_and_shelf_result(self):
        output = io.StringIO()
        with patch("sys.stdout", output):
            self.assertIsNotNone(self.install.onMayaDroppedPythonFile())
        printed = output.getvalue()
        self.assertIn("DROP HANDLER CALLED", printed)
        self.assertIn("CHECK OK", printed)
        self.assertIn("tools{}sentInManager_core.py".format(os.sep), printed)
        self.assertIn("Selected Shelf=Shelf1", printed)
        self.assertIn("DONE button=", printed)

    def test_script_editor_runpy_install_uses_workspace_file(self):
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "install.py")
        output = io.StringIO()
        with patch("sys.stdout", output):
            installer = runpy.run_path(path)
            self.assertIsNotNone(installer["onMayaDroppedPythonFile"]())
        self.assertIn("FILE LOADED: " + path, output.getvalue())
        self.assertIn("install.py=" + path, output.getvalue())


if __name__ == "__main__":
    unittest.main()
