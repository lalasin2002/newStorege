# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from datetime import datetime
from importlib import util as importlib_util
import os

import maya.OpenMayaUI as omui
import maya.cmds as cmds

try:
    from PySide6 import QtCore, QtGui, QtUiTools, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtGui, QtUiTools, QtWidgets
    from shiboken2 import wrapInstance

import sentInManager_config as config


def _load_tool_module(filename, module_name):
    path = os.path.join(config.TOOLS_PATH, filename)
    specification = importlib_util.spec_from_file_location(module_name, path)
    module = importlib_util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


_core = _load_tool_module("sentInManager_core.py", "sentInManagerToolsCore")
_presets = _load_tool_module("sentInManager_presets.py", "sentInManagerToolsPresets")
CopyError = _core.CopyError
copy_plan = _core.copy_plan
latest_scene_file = _core.latest_scene_file
parse_exclusions = _core.parse_exclusions
resolve_submission_dir = _core.resolve_submission_dir
validate_submission = _core.validate_submission
load_presets = _presets.load_presets
save_presets = _presets.save_presets
load_preset_state = _presets.load_preset_state
save_preset_state = _presets.save_preset_state


UI_PATH = os.path.join(config.ROOT_DIR, "sentInManager.ui")
_dialog = None


def maya_main_window():
    pointer = omui.MQtUtil.mainWindow()
    return wrapInstance(int(pointer), QtWidgets.QWidget) if pointer else None


def _same_path(left, right):
    return os.path.normcase(os.path.realpath(left)) == os.path.normcase(os.path.realpath(right))


class SceneFileModel(QtWidgets.QFileSystemModel):
    """제출 기준 최신 씬을 파일 트리에서 금색으로 표시한다."""

    def __init__(self, parent=None):
        super(SceneFileModel, self).__init__(parent)
        self.latest_path = None

    def set_latest_path(self, path):
        old = self.latest_path
        self.latest_path = path
        for changed in (old, path):
            if changed:
                index = self.index(changed)
                if index.isValid():
                    self.dataChanged.emit(index, index)

    def data(self, index, role=QtCore.Qt.DisplayRole):
        if (
            role == QtCore.Qt.BackgroundRole
            and self.latest_path
            and index.isValid()
            and _same_path(self.filePath(index), self.latest_path)
        ):
            return QtGui.QBrush(QtGui.QColor("#5a4e1a"))
        if (
            role == QtCore.Qt.ForegroundRole
            and self.latest_path
            and index.isValid()
            and _same_path(self.filePath(index), self.latest_path)
        ):
            return QtGui.QBrush(QtGui.QColor("#f2cc60"))
        return super(SceneFileModel, self).data(index, role)


class ExclusionProxyModel(QtCore.QSortFilterProxyModel):
    """입력한 부분 문자열이 파일·폴더 이름에 있으면 트리에서 숨긴다."""

    def __init__(self, parent=None):
        super(ExclusionProxyModel, self).__init__(parent)
        self.patterns = ()
        self.root_path = ""

    def set_patterns(self, patterns):
        self.patterns = patterns
        self.invalidate()

    def set_root_path(self, path):
        self.root_path = path
        self.invalidate()

    def filterAcceptsRow(self, row, parent):
        model = self.sourceModel()
        index = model.index(row, 0, parent)
        if not index.isValid() or not self.patterns:
            return True
        path = model.filePath(index)
        current = self.root_path
        while current:
            if _same_path(path, current):
                return True
            upper = os.path.dirname(current)
            if upper == current:
                break
            current = upper
        name = model.fileName(index).casefold()
        return not any(pattern in name for pattern in self.patterns)


class DesignerUI(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super(DesignerUI, self).__init__(parent if parent is not None else maya_main_window())
        self.setWindowTitle("Sent In Manager")
        self.current_scene_path = ""
        self.scene_directory = ""
        self.source_directory = ""
        self.source_is_manual = False
        self.final_submission_dir = ""
        self.latest_scene_path = None
        self._latest_mtime = None
        self.current_scene_modified = False
        self._auto_scene_path = None
        self.exclusions = ()
        self.active_preset_name = ""
        self._load_ui()
        self._setup_file_tree()
        self._connect_widgets()
        self._setup_presets()
        self.refresh_scene()
        self.scene_poll_timer = QtCore.QTimer(self)
        self.scene_poll_timer.setInterval(5000)
        self.scene_poll_timer.timeout.connect(self._poll_scene_state)
        self.scene_poll_timer.start()

    def _load_ui(self):
        if not os.path.isfile(UI_PATH):
            raise IOError(u"UI 파일이 없습니다: {}".format(UI_PATH))
        ui_file = QtCore.QFile(UI_PATH)
        if not ui_file.open(QtCore.QIODevice.ReadOnly):
            raise IOError(u"UI 파일을 열 수 없습니다: {}".format(UI_PATH))
        loader = QtUiTools.QUiLoader()
        self.ui = loader.load(ui_file)
        ui_file.close()
        if self.ui is None:
            raise RuntimeError(u"UI 로딩 실패: {}".format(loader.errorString()))

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.ui)
        self.setStyleSheet(self.ui.styleSheet())
        self.resize(self.ui.size())

        names = {
            "currentPath_Le": QtWidgets.QLineEdit,
            "sceneDirectory_Le": QtWidgets.QLineEdit,
            "sourcePath_Le": QtWidgets.QLineEdit,
            "exclude_Le": QtWidgets.QLineEdit,
            "sceneState_Label": QtWidgets.QLabel,
            "latestScene_Label": QtWidgets.QLabel,
            "sentInPath_Le": QtWidgets.QLineEdit,
            "folderTemplate_Le": QtWidgets.QLineEdit,
            "finalPath_Label": QtWidgets.QLabel,
            "preset_Combo": QtWidgets.QComboBox,
            "treeView": QtWidgets.QTreeView,
            "selectedFiles_Table": QtWidgets.QTableWidget,
            "validation_List": QtWidgets.QListWidget,
            "refreshScene_Btn": QtWidgets.QPushButton,
            "sceneDirectory_select_Btn": QtWidgets.QPushButton,
            "parentDirectory_Btn": QtWidgets.QPushButton,
            "sourcePath_select_Btn": QtWidgets.QPushButton,
            "refreshFileList_Btn": QtWidgets.QPushButton,
            "useSceneDirectory_Btn": QtWidgets.QPushButton,
            "sentInPath_select_Btn": QtWidgets.QPushButton,
            "createFolder_Btn": QtWidgets.QPushButton,
            "openSubmissionFolder_Btn": QtWidgets.QPushButton,
            "savePreset_Btn": QtWidgets.QPushButton,
            "deletePreset_Btn": QtWidgets.QPushButton,
            "validate_Btn": QtWidgets.QPushButton,
            "submit_Btn": QtWidgets.QPushButton,
            "openFolder_CB": QtWidgets.QCheckBox,
        }
        for name, widget_type in names.items():
            widget = self.ui.findChild(widget_type, name)
            if widget is None:
                raise RuntimeError(u"UI 위젯이 없습니다: {}".format(name))
            setattr(self, name, widget)

        self.selectedFiles_Table.horizontalHeader().setStretchLastSection(True)
        self.selectedFiles_Table.horizontalHeader().setSectionResizeMode(
            0, QtWidgets.QHeaderView.ResizeToContents
        )
        self.selectedFiles_Table.verticalHeader().hide()
        self.validation_List.addItem(u"씬과 파일을 확인한 뒤 검증을 누르세요.")

    def _setup_file_tree(self):
        self.file_model = SceneFileModel(self)
        self.file_model.setFilter(QtCore.QDir.AllEntries | QtCore.QDir.NoDotAndDotDot)
        self.file_model.setReadOnly(True)
        self.file_model.directoryLoaded.connect(self._on_directory_loaded)
        self.file_proxy = ExclusionProxyModel(self)
        self.file_proxy.setSourceModel(self.file_model)
        self.file_proxy.set_patterns(self.exclusions)
        self.treeView.setModel(self.file_proxy)
        self.treeView.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.treeView.setRootIsDecorated(True)
        self.treeView.setColumnWidth(0, 280)
        self.treeView.setColumnWidth(3, 150)
        self.treeView.selectionModel().selectionChanged.connect(self._selection_changed)
        self.treeView.setEnabled(False)

    def _connect_widgets(self):
        self.refreshScene_Btn.clicked.connect(self.refresh_scene)
        self.sceneDirectory_select_Btn.clicked.connect(self.choose_source)
        self.parentDirectory_Btn.clicked.connect(self.use_parent_directory)
        self.sourcePath_Le.textChanged.connect(self._source_path_changed)
        self.exclude_Le.textChanged.connect(self._schedule_exclusions)
        self.refreshFileList_Btn.clicked.connect(self.refresh_file_list)
        self.exclusion_timer = QtCore.QTimer(self)
        self.exclusion_timer.setSingleShot(True)
        self.exclusion_timer.setInterval(300)
        self.exclusion_timer.timeout.connect(self._apply_exclusions)
        self.treeView.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.treeView.customContextMenuRequested.connect(self._show_tree_context_menu)
        self.sourcePath_select_Btn.clicked.connect(self.choose_source)
        self.useSceneDirectory_Btn.clicked.connect(self.use_scene_directory)
        self.sentInPath_select_Btn.clicked.connect(self.choose_destination)
        self.createFolder_Btn.clicked.connect(self.create_submission_folder)
        self.openSubmissionFolder_Btn.clicked.connect(self.open_submission_folder)
        self.sentInPath_Le.textChanged.connect(self._destination_changed)
        self.folderTemplate_Le.textChanged.connect(self._destination_changed)
        self.preset_Combo.currentIndexChanged.connect(self._apply_selected_preset)
        self.savePreset_Btn.clicked.connect(self.save_current_preset)
        self.deletePreset_Btn.clicked.connect(self.delete_selected_preset)
        self.validate_Btn.clicked.connect(self.validate)
        self.submit_Btn.clicked.connect(self.submit)

    def _setup_presets(self):
        try:
            preference_dir = cmds.internalVar(userPrefDir=True)
        except (AttributeError, RuntimeError):
            preference_dir = QtCore.QStandardPaths.writableLocation(
                QtCore.QStandardPaths.AppDataLocation
            )
        legacy_path = os.path.join(
            preference_dir or os.path.expanduser("~"), "sentInManager_presets.json"
        )
        self.preset_path = config.PRESET_PATH
        try:
            state = load_preset_state(self.preset_path)
            if not state["migrated_from_user"]:
                legacy_presets = load_presets(legacy_path) if os.path.isfile(legacy_path) else {}
                merged = dict(legacy_presets)
                merged.update(state["presets"])
                save_preset_state(
                    self.preset_path, merged, state["last_selected"],
                    state["last_exclusions"],
                )
                state = load_preset_state(self.preset_path)
            self.presets = state["presets"]
            selected_name = state["last_selected"]
            last_exclusions = state["last_exclusions"]
        except (OSError, ValueError) as error:
            self.presets = {}
            selected_name = ""
            last_exclusions = ""
            QtWidgets.QMessageBox.warning(
                self, u"프리셋 읽기 실패", u"저장된 프리셋을 읽을 수 없습니다:\n{}".format(error)
            )
        self.exclude_Le.setText(last_exclusions)
        self._apply_exclusions()
        self._refresh_preset_combo(selected_name)
        if selected_name:
            self._apply_selected_preset(self.preset_Combo.currentIndex(), persist=False)

    def _refresh_preset_combo(self, selected_name=None):
        blocked = self.preset_Combo.blockSignals(True)
        self.preset_Combo.clear()
        self.preset_Combo.addItem(u"프리셋 선택")
        for name in sorted(self.presets):
            self.preset_Combo.addItem(name)
        index = self.preset_Combo.findText(selected_name) if selected_name else 0
        self.preset_Combo.setCurrentIndex(max(index, 0))
        self.preset_Combo.blockSignals(blocked)

    def _save_exclusion_state(self, selected_name=None):
        selected = self.active_preset_name if selected_name is None else selected_name
        updated = dict(self.presets)
        if self.active_preset_name in updated:
            current_preset = dict(updated[self.active_preset_name])
            current_preset["exclusions"] = self.exclude_Le.text().strip()
            updated[self.active_preset_name] = current_preset
        save_preset_state(
            self.preset_path, updated, selected, self.exclude_Le.text().strip()
        )
        self.presets = updated

    def _apply_selected_preset(self, index, persist=True):
        name = self.preset_Combo.itemText(index)
        if persist:
            try:
                self._save_exclusion_state(name if name in self.presets else "")
            except OSError as error:
                QtWidgets.QMessageBox.warning(
                    self, u"프리셋 선택 저장 실패", u"이전 프리셋의 제외 규칙을 저장할 수 없습니다:\n{}".format(error)
                )
        if name in self.presets:
            preset = self.presets[name]
            self.sentInPath_Le.setText(preset["base_dir"])
            self.folderTemplate_Le.setText(preset["folder_template"])
            self.exclude_Le.setText(preset.get("exclusions", ""))
            self._apply_exclusions()
            self.active_preset_name = name
        else:
            self.active_preset_name = ""

    def save_current_preset(self, _checked=False):
        current = self.preset_Combo.currentText()
        suggested = current if current in self.presets else ""
        name, accepted = QtWidgets.QInputDialog.getText(
            self, u"제출 경로 프리셋", u"프리셋 이름", text=suggested
        )
        if accepted and name.strip():
            self._store_preset(name.strip())

    def _store_preset(self, name):
        base = self.sentInPath_Le.text().strip()
        template = self.folderTemplate_Le.text().strip()
        try:
            # 프리셋은 제출 폴더가 잠시 오프라인이거나 작업 씬을 아직 고르지 않아도 저장한다.
            resolve_submission_dir(base, template, self.latest_scene_path or "preview.ma")
            updated = dict(self.presets)
            if self.active_preset_name in updated:
                previous = dict(updated[self.active_preset_name])
                previous["exclusions"] = self.exclude_Le.text().strip()
                updated[self.active_preset_name] = previous
            updated[name] = {
                "base_dir": base, "folder_template": template,
                "exclusions": self.exclude_Le.text().strip(),
            }
            save_preset_state(
                self.preset_path, updated, name, self.exclude_Le.text().strip()
            )
        except (OSError, ValueError) as error:
            QtWidgets.QMessageBox.warning(
                self, u"프리셋 저장 실패", u"프리셋을 저장할 수 없습니다:\n{}".format(error)
            )
            return
        self.presets = updated
        self.active_preset_name = name
        self._refresh_preset_combo(name)
        self._add_status(u"프리셋 저장: {}".format(name), "#89d185")

    def delete_selected_preset(self, _checked=False):
        name = self.preset_Combo.currentText()
        if name not in self.presets:
            return
        updated = dict(self.presets)
        del updated[name]
        try:
            save_preset_state(
                self.preset_path, updated, "", self.exclude_Le.text().strip()
            )
        except OSError as error:
            QtWidgets.QMessageBox.warning(
                self, u"프리셋 삭제 실패", u"프리셋 파일을 저장할 수 없습니다:\n{}".format(error)
            )
            return
        self.presets = updated
        self.active_preset_name = ""
        self._refresh_preset_combo()
        self._add_status(u"프리셋 삭제: {}".format(name), "#89d185")

    def _maya_scene_state(self):
        scene_path = cmds.file(query=True, sceneName=True) or ""
        modified = bool(cmds.file(query=True, modified=True))
        return os.path.abspath(scene_path) if scene_path else "", modified

    def _default_source_directory(self, scene_path):
        if scene_path:
            return os.path.dirname(scene_path)
        try:
            project_root = cmds.workspace(query=True, rootDirectory=True) or ""
            # fileRuleEntry 자체가 조회 플래그이므로 query=True와 함께 넘기면
            # Maya에서 "must be passed a boolean argument" 오류가 발생한다.
            scene_rule = cmds.workspace(fileRuleEntry="scene") or "scenes"
        except (AttributeError, RuntimeError, TypeError):
            return ""
        if not project_root:
            return ""
        scene_dir = os.path.join(project_root, scene_rule)
        return scene_dir if os.path.isdir(scene_dir) else project_root

    def refresh_scene(self, _checked=False):
        scene_path, modified = self._maya_scene_state()
        self.current_scene_path = scene_path
        self.current_scene_modified = modified
        self.scene_directory = self._default_source_directory(scene_path)
        self.currentPath_Le.setText(scene_path)
        self.sceneDirectory_Le.setText(
            self.sourcePath_Le.text().strip() if self.source_is_manual else self.scene_directory
        )
        self._render_scene_state()
        if self.source_is_manual:
            self._render_latest_scene()
            self._render_preview()
            self._invalidate()
        else:
            self._set_source_directory(self.scene_directory, manual=False)

    def _set_source_directory(self, path, manual=True):
        blocked = self.sourcePath_Le.blockSignals(True)
        self.sourcePath_Le.setText(path)
        self.sourcePath_Le.blockSignals(blocked)
        self.sceneDirectory_Le.setText(path)
        self.source_is_manual = manual
        self._activate_source_directory()

    def _source_path_changed(self, text):
        self.source_is_manual = True
        self.sceneDirectory_Le.setText(text)
        self._activate_source_directory()

    def _activate_source_directory(self):
        value = self.sourcePath_Le.text().strip()
        self.source_directory = os.path.abspath(value) if value else ""
        self.file_proxy.set_root_path(self.source_directory)
        self.treeView.selectionModel().clearSelection()
        self._auto_scene_path = None
        if self.source_directory and os.path.isdir(self.source_directory):
            self.treeView.setEnabled(True)
            root = self.file_model.setRootPath(self.source_directory)
            self.treeView.setRootIndex(self.file_proxy.mapFromSource(root))
            self.latest_scene_path = latest_scene_file(self.source_directory)
            self._latest_mtime = self._file_mtime(self.latest_scene_path)
            self.file_model.set_latest_path(self.latest_scene_path)
            self._auto_scene_path = self.latest_scene_path
            if self._auto_scene_path:
                self._select_current_scene()
        else:
            self.treeView.setEnabled(False)
            self.latest_scene_path = None
            self._latest_mtime = None
            self.file_model.set_latest_path(None)
        self._render_latest_scene()
        self._render_preview()
        self._invalidate()

    def _schedule_exclusions(self, _text):
        self.exclusion_timer.start()

    def _apply_exclusions(self):
        self.exclusion_timer.stop()
        patterns = parse_exclusions(self.exclude_Le.text())
        if patterns == self.exclusions:
            return
        self.exclusions = patterns
        self.file_proxy.set_patterns(patterns)
        self._activate_source_directory()

    def _add_exclusion_name(self, name):
        name = name.strip()
        if not name:
            return
        values = [part.strip() for part in self.exclude_Le.text().split(",") if part.strip()]
        if name.casefold() not in (part.casefold() for part in values):
            values.append(name)
            self.exclude_Le.setText(u", ".join(values))
            self._apply_exclusions()

    def _remove_exclusion_name(self, name):
        values = [
            part.strip() for part in self.exclude_Le.text().split(",")
            if part.strip() and part.strip().casefold() != name.casefold()
        ]
        self.exclude_Le.setText(u", ".join(values))
        self._apply_exclusions()

    def _show_tree_context_menu(self, position):
        menu = self._build_tree_context_menu(position)
        run_menu = getattr(menu, "exec", None) or menu.exec_
        run_menu(self.treeView.viewport().mapToGlobal(position))

    def _build_tree_context_menu(self, position):
        index = self.treeView.indexAt(position)
        name = ""
        if index.isValid():
            source_index = self.file_proxy.mapToSource(index)
            name = os.path.basename(self.file_model.filePath(source_index))
        menu = QtWidgets.QMenu(self)
        add_action = menu.addAction(u"제외 추가: {}".format(name) if name else u"제외 추가")
        add_action.setEnabled(bool(name))
        if name:
            add_action.triggered.connect(
                lambda _checked=False, value=name: self._add_exclusion_name(value)
            )
        remove_menu = QtWidgets.QMenu(u"제외 제거", menu)
        menu.addMenu(remove_menu)
        patterns = parse_exclusions(self.exclude_Le.text())
        remove_menu.setEnabled(bool(patterns))
        for pattern in patterns:
            action = remove_menu.addAction(pattern)
            action.triggered.connect(
                lambda _checked=False, value=pattern: self._remove_exclusion_name(value)
            )
        return menu

    def refresh_file_list(self, _checked=False):
        self.exclusion_timer.stop()
        self.exclusions = parse_exclusions(self.exclude_Le.text())
        old_proxy = self.file_proxy
        old_model = self.file_model
        self.treeView.setModel(None)
        self._setup_file_tree()
        old_proxy.deleteLater()
        old_model.deleteLater()
        self._activate_source_directory()
        self._add_status(u"작업 폴더 재탐색 완료: {}".format(
            self.source_directory or u"폴더 미선택"
        ), "#89d185")

    def choose_source(self, _checked=False):
        start = self.sourcePath_Le.text().strip() or self.scene_directory or os.path.expanduser("~")
        selected = QtWidgets.QFileDialog.getExistingDirectory(
            self, u"작업 폴더 선택", start,
            QtWidgets.QFileDialog.ShowDirsOnly | QtWidgets.QFileDialog.DontUseNativeDialog,
        )
        if selected:
            self._set_source_directory(selected, manual=True)

    def use_parent_directory(self, _checked=False):
        current = self.source_directory
        if not current or not os.path.isdir(current):
            QtWidgets.QMessageBox.warning(
                self, u"작업 폴더 없음", u"먼저 현재 작업 디렉토리를 선택하세요."
            )
            return
        parent = os.path.dirname(os.path.normpath(current))
        if parent == current or not os.path.isdir(parent):
            self._add_status(u"현재 작업 디렉토리는 더 이상 상위 폴더로 이동할 수 없습니다.", "#cca700")
            return
        self._set_source_directory(parent, manual=True)
        self._add_status(u"상위 폴더로 이동: {}".format(parent), "#89d185")

    def use_scene_directory(self, _checked=False):
        self.refresh_scene()
        if self.scene_directory:
            self._set_source_directory(self.scene_directory, manual=False)
        else:
            QtWidgets.QMessageBox.warning(
                self, u"작업 폴더 없음", u"현재 씬과 Maya 프로젝트에서 폴더를 찾지 못했습니다. 폴더 선택으로 직접 지정하세요."
            )

    def _render_scene_state(self):
        if not self.current_scene_path:
            message = u"열린 Maya 씬 경로가 없습니다. Maya 프로젝트 또는 직접 지정한 작업 폴더의 최신 파일을 검사합니다."
        elif not os.path.isfile(self.current_scene_path):
            message = u"열린 Maya 씬 파일은 경로에 없습니다. 제출 기준은 작업 폴더입니다."
        else:
            message = u"열린 Maya 씬은 참고 경로입니다. 제출 기준은 작업 폴더의 최신 씬입니다."
        self.sceneState_Label.setText(message)

    @staticmethod
    def _file_mtime(path):
        try:
            return os.path.getmtime(path) if path else None
        except OSError:
            return None

    def _poll_scene_state(self):
        scene_path, modified = self._maya_scene_state()
        if bool(scene_path) != bool(self.current_scene_path) or (
            scene_path and not _same_path(scene_path, self.current_scene_path)
        ):
            self.refresh_scene()
            return
        if modified != self.current_scene_modified:
            self.current_scene_modified = modified
            self._render_scene_state()
            self._invalidate()

        latest = latest_scene_file(self.source_directory)
        mtime = self._file_mtime(latest)
        if (
            bool(latest) != bool(self.latest_scene_path)
            or (latest and not _same_path(latest, self.latest_scene_path))
            or mtime != self._latest_mtime
        ):
            self.latest_scene_path = latest
            self._latest_mtime = mtime
            self.file_model.set_latest_path(latest)
            self._render_latest_scene()
            self._render_preview()
            self._invalidate()
        previous_final = self.final_submission_dir
        self._update_final_path()
        if self.final_submission_dir != previous_final:
            self._render_preview()
            self._invalidate()

    def _render_latest_scene(self):
        latest = self.latest_scene_path
        if not latest:
            self.latestScene_Label.setStyleSheet("")
            self.latestScene_Label.setText(u"작업 폴더에 .ma/.mb 파일이 없습니다. 다른 파일·폴더를 제출할 수 있습니다.")
            return
        try:
            timestamp = datetime.fromtimestamp(os.path.getmtime(latest)).strftime("%Y-%m-%d %H:%M")
        except OSError:
            self.latestScene_Label.setText(u"최근 씬 파일을 다시 읽어 주세요.")
            return
        if any(pattern in os.path.basename(latest).casefold() for pattern in self.exclusions):
            self.latestScene_Label.setText(u"제출 기준 최신 씬 {}은 검색 제외로 목록에서 숨겨졌습니다. 씬 제출 전 제외 규칙을 수정하세요.".format(latest))
            self.latestScene_Label.setStyleSheet("color: #f48771;")
            return
        if self.current_scene_path and _same_path(latest, self.current_scene_path):
            prefix = u"제출 기준 최신 씬 = 현재 열린 씬"
            color = "#89d185"
        else:
            prefix = u"제출 기준 최신 씬 (열린 Maya 씬과 독립)"
            color = "#3794ff"
        self.latestScene_Label.setText(u"{}: {} ({}) — 파일 트리에서 금색 표시".format(
            prefix, latest, timestamp
        ))
        self.latestScene_Label.setStyleSheet("color: {};".format(color))

    def _on_directory_loaded(self, directory):
        if self._auto_scene_path and _same_path(directory, self.source_directory):
            self._select_current_scene()

    def _select_current_scene(self):
        source_index = self.file_model.index(self._auto_scene_path)
        index = self.file_proxy.mapFromSource(source_index)
        if index.isValid():
            self.treeView.selectionModel().select(
                index,
                QtCore.QItemSelectionModel.ClearAndSelect | QtCore.QItemSelectionModel.Rows,
            )
            self.treeView.scrollTo(index)
            self._auto_scene_path = None

    def choose_destination(self, _checked=False):
        start = self.sentInPath_Le.text().strip() or self.source_directory or os.path.expanduser("~")
        selected = QtWidgets.QFileDialog.getExistingDirectory(
            self, u"제출 폴더 선택", start,
            QtWidgets.QFileDialog.ShowDirsOnly | QtWidgets.QFileDialog.DontUseNativeDialog,
        )
        if selected:
            self.sentInPath_Le.setText(selected)

    def create_submission_folder(self, _checked=False):
        base = self.sentInPath_Le.text().strip()
        template = self.folderTemplate_Le.text().strip()
        try:
            final_dir = resolve_submission_dir(base, template, self.latest_scene_path or "")
            if not os.path.isdir(base):
                raise ValueError(u"기본 제출 폴더가 존재하지 않습니다: {}".format(base))
            if not template:
                raise ValueError(u"만들 추가 폴더를 입력하세요.")
            if not os.path.isdir(final_dir):
                os.makedirs(final_dir)
        except (OSError, ValueError) as error:
            QtWidgets.QMessageBox.warning(self, u"폴더 생성 실패", str(error))
            return
        self._update_final_path()
        self._add_status(u"제출 폴더 준비: {}".format(final_dir), "#89d185")

    @staticmethod
    def _open_directory(path):
        if hasattr(os, "startfile"):
            os.startfile(path)
        elif not QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(path)):
            raise OSError(u"파일 탐색기를 열지 못했습니다.")

    def open_submission_folder(self, _checked=False):
        self._update_final_path()
        base = self.sentInPath_Le.text().strip()
        path = self.final_submission_dir if os.path.isdir(self.final_submission_dir) else base
        if not os.path.isdir(path):
            QtWidgets.QMessageBox.warning(self, u"제출 폴더 없음", u"먼저 기본 제출 폴더를 지정하세요.")
            return
        try:
            self._open_directory(path)
        except OSError as error:
            QtWidgets.QMessageBox.warning(self, u"폴더 열기 실패", str(error))

    def _selected_paths(self):
        return [
            self.file_model.filePath(self.file_proxy.mapToSource(index))
            for index in self.treeView.selectionModel().selectedRows(0)
        ]

    def _selection_changed(self, selected, deselected):
        self._auto_scene_path = None
        self._invalidate()
        self._render_preview()

    def _destination_changed(self, text):
        self._render_preview()
        self._invalidate()

    def _update_final_path(self):
        try:
            final_dir = resolve_submission_dir(
                self.sentInPath_Le.text().strip(),
                self.folderTemplate_Le.text().strip(),
                self.latest_scene_path or "",
            )
        except ValueError as error:
            self.final_submission_dir = ""
            self.finalPath_Label.setText(u"최종 제출 폴더: {}".format(error))
            self.finalPath_Label.setStyleSheet("color: #f48771;")
            return
        self.final_submission_dir = final_dir
        base = self.sentInPath_Le.text().strip()
        if not os.path.isdir(base):
            self.finalPath_Label.setText(
                u"최종 제출 폴더: 기본 제출 폴더가 존재하지 않습니다: {}".format(base)
            )
            self.finalPath_Label.setStyleSheet("color: #f48771;")
            return
        state = u"기존 폴더" if os.path.isdir(final_dir) else u"제출 시 생성"
        self.finalPath_Label.setText(u"최종 제출 폴더 ({}): {}".format(state, final_dir))
        self.finalPath_Label.setStyleSheet("color: #89d185;")

    def _invalidate(self):
        self.submit_Btn.setEnabled(False)
        self.validation_List.clear()
        self.validation_List.addItem(u"항목이나 경로가 바뀌었습니다. 다시 검증하세요.")

    def _render_preview(self):
        selected = self._selected_paths()
        self._update_final_path()
        destination = self.final_submission_dir
        table = self.selectedFiles_Table
        table.setRowCount(len(selected))
        for row, source in enumerate(selected):
            relative = os.path.relpath(source, self.source_directory) if self.source_directory else source
            target = os.path.join(destination, relative) if destination else u"제출 폴더 미선택"
            if os.path.isdir(source):
                relative += u" (폴더 · 하위 항목 포함)"
            source_item = QtWidgets.QTableWidgetItem(relative)
            target_item = QtWidgets.QTableWidgetItem(target)
            if self.latest_scene_path and _same_path(source, self.latest_scene_path):
                source_item.setBackground(QtGui.QColor("#5a4e1a"))
                source_item.setForeground(QtGui.QColor("#f2cc60"))
            table.setItem(row, 0, source_item)
            table.setItem(row, 1, target_item)

    def _preflight(self, render=True):
        self._poll_scene_state()
        actual_scene, modified = self._maya_scene_state()
        if bool(actual_scene) != bool(self.current_scene_path) or (
            actual_scene and not _same_path(actual_scene, self.current_scene_path)
        ):
            self.refresh_scene()
            if not self.source_is_manual:
                QtWidgets.QMessageBox.warning(
                    self, u"작업 폴더 변경", u"Maya 씬이 바뀌어 기본 작업 폴더도 바뀌었습니다. 파일을 다시 확인하세요."
                )
                return [], [u"작업 폴더의 파일을 다시 확인하고 검증하세요."], []

        plan, issues, warnings = validate_submission(
            actual_scene, modified, self._selected_paths(), self.sentInPath_Le.text().strip(),
            source_dir=self.sourcePath_Le.text().strip(),
            folder_template=self.folderTemplate_Le.text().strip(),
            exclusions=self.exclude_Le.text(),
        )
        if render:
            self.validation_List.clear()
            for message in issues:
                self._add_status(u"차단: " + message, "#f48771")
            for message in warnings:
                self._add_status(u"주의: " + message, "#cca700")
            if not issues:
                file_count = sum(entry.get("kind", "file") == "file" for entry in plan)
                folder_count = len(plan) - file_count
                self._add_status(
                    u"검증 통과: 파일 {}개, 폴더 {}개 → {}".format(
                        file_count, folder_count, self.final_submission_dir
                    ),
                    "#89d185",
                )
            self.submit_Btn.setEnabled(not issues and bool(plan))
        return plan, issues, warnings

    def _add_status(self, message, color):
        item = QtWidgets.QListWidgetItem(message)
        item.setForeground(QtGui.QColor(color))
        self.validation_List.addItem(item)

    def validate(self, _checked=False):
        self._preflight()

    def _confirm_submission(self, plan, warnings):
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle(u"최종 제출 확인")
        dialog.resize(680, 420)
        layout = QtWidgets.QVBoxLayout(dialog)
        layout.addWidget(QtWidgets.QLabel(u"선택 파일·폴더와 제출 위치를 직접 점검해 주세요."))
        summary = QtWidgets.QPlainTextEdit(dialog)
        summary.setReadOnly(True)
        lines = [
            u"작업 폴더: {}".format(self.source_directory),
            u"제출 기준 최신 씬: {}".format(self.latest_scene_path or u"없음"),
            u"최종 제출 폴더: {}".format(self.final_submission_dir),
            u"복사 예정: 파일 {}개, 폴더 {}개".format(
                sum(entry.get("kind", "file") == "file" for entry in plan),
                sum(entry.get("kind", "file") == "directory" for entry in plan),
            ), u"",
        ]
        lines.extend(u"{}: {}  →  {}".format(
            u"폴더" if entry.get("kind") == "directory" else u"파일",
            entry["source"], entry["target"]
        ) for entry in plan)
        if warnings:
            lines.extend([u"", u"주의 사항"])
            lines.extend(warnings)
        summary.setPlainText(u"\n".join(lines))
        layout.addWidget(summary)
        checked = QtWidgets.QCheckBox(u"모든 파일·폴더와 제출 경로를 직접 확인했습니다.", dialog)
        layout.addWidget(checked)
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel, parent=dialog
        )
        confirm_button = buttons.button(QtWidgets.QDialogButtonBox.Ok)
        confirm_button.setText(u"제출")
        confirm_button.setEnabled(False)
        buttons.button(QtWidgets.QDialogButtonBox.Cancel).setText(u"취소")
        checked.toggled.connect(confirm_button.setEnabled)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        run_dialog = getattr(dialog, "exec", None) or dialog.exec_
        return run_dialog() == QtWidgets.QDialog.Accepted

    def submit(self, _checked=False):
        plan, issues, warnings = self._preflight()
        if issues or not plan:
            return
        if not self._confirm_submission(plan, warnings):
            return

        checked_plan, checked_issues, checked_warnings = self._preflight()
        if checked_issues or checked_plan != plan or checked_warnings != warnings:
            QtWidgets.QMessageBox.warning(
                self, u"제출 중단", u"확인 이후 파일이나 경로 상태가 바뀌었습니다. 다시 검증하세요."
            )
            return

        self.submit_Btn.setEnabled(False)
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            completed = copy_plan(checked_plan)
        except CopyError as error:
            self._add_status(u"복사 실패: {}".format(error), "#f48771")
            QtWidgets.QMessageBox.critical(
                self, u"제출 실패",
                u"{}\n\n이미 복사된 파일: {}개. 제출 폴더를 확인하세요.".format(error, len(error.completed)),
            )
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()

        self.validation_List.clear()
        folder_count = sum(entry.get("kind") == "directory" for entry in checked_plan)
        self._add_status(u"복사 완료: 파일 {}개, 폴더 {}개".format(
            len(completed), folder_count
        ), "#89d185")
        QtWidgets.QMessageBox.information(
            self, u"제출 완료", u"파일 {}개, 폴더 {}개를 제출했습니다.\n{}".format(
                len(completed), folder_count, self.final_submission_dir
            )
        )
        if self.openFolder_CB.isChecked():
            try:
                self._open_directory(self.final_submission_dir)
            except OSError as error:
                self._add_status(u"폴더를 열 수 없습니다: {}".format(error), "#cca700")

    def closeEvent(self, event):
        self.exclusion_timer.stop()
        if hasattr(self, "scene_poll_timer"):
            self.scene_poll_timer.stop()
        try:
            self._save_exclusion_state()
        except OSError as error:
            QtWidgets.QMessageBox.warning(
                self, u"검색 제외 저장 실패", u"검색 제외 규칙을 저장할 수 없습니다:\n{}".format(error)
            )
        super(DesignerUI, self).closeEvent(event)


def show():
    global _dialog
    if _dialog is not None:
        _dialog.close()
        _dialog.deleteLater()
    _dialog = DesignerUI()
    _dialog.show()
    _dialog.raise_()
    _dialog.activateWindow()
    return _dialog
