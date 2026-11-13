# -*- coding: utf-8 -*-
"""Maya에 이 파일을 드롭해 현재 Shelf에 SentIn 버튼을 설치한다."""

import os
import sys
import traceback

print(
    "[SentIn install] FILE LOADED: {}".format(os.path.abspath(globals().get("__file__", "install.py"))),
    flush=True,
)

import maya.cmds as cmds
import maya.mel as mel


FOLDER_NAME = "sentInManager"
REQUIRED_FILES = (
    "sentInManager.py",
    os.path.join("tools", "__init__.py"),
    os.path.join("tools", "sentInManager_core.py"),
    os.path.join("tools", "sentInManager_presets.py"),
    "sentInManager_config.py",
    "sentInManager_presets.json",
    "sentInManager.ui",
)
BUTTON_TAG = "sentInManager/install"
INSTALLER_VERSION = "tools-only-debug-20260915"


def _log(message):
    print("[SentIn install] {}".format(message), flush=True)


def _shelf_command(tool_dir):
    # repr을 사용해 공백, 백슬래시가 있는 Windows 경로도 Python 코드로 안전하게 넣는다.
    return (
        "import sys\n"
        "import traceback\n"
        "tool_dir = {path}\n"
        "print('[SentIn shelf] CLICK tool_dir=' + tool_dir, flush=True)\n"
        "if tool_dir in sys.path:\n"
        "    sys.path.remove(tool_dir)\n"
        "sys.path.insert(0, tool_dir)\n"
        "old_module = sys.modules.get('sentInManager')\n"
        "print('[SentIn shelf] cached_module=' + str(getattr(old_module, '__file__', None)), flush=True)\n"
        "old_dialog = getattr(old_module, '_dialog', None)\n"
        "if old_dialog is not None:\n"
        "    old_dialog.close()\n"
        "    old_dialog.deleteLater()\n"
        "sys.modules.pop('sentInManager', None)\n"
        "sys.modules.pop('sentInManager_config', None)\n"
        "try:\n"
        "    import sentInManager\n"
        "    print('[SentIn shelf] imported=' + str(sentInManager.__file__), flush=True)\n"
        "    sentInManager.show()\n"
        "    print('[SentIn shelf] UI SHOWN', flush=True)\n"
        "except Exception:\n"
        "    print('[SentIn shelf] ERROR while opening UI', flush=True)\n"
        "    traceback.print_exc()\n"
        "    raise\n"
    ).format(path=repr(tool_dir))


def _existing_button(shelf):
    children = cmds.shelfLayout(shelf, query=True, childArray=True) or []
    for child in children:
        try:
            if cmds.shelfButton(child, query=True, docTag=True) == BUTTON_TAG:
                return child
        except RuntimeError:
            # Shelf에는 버튼 이외의 UI 요소가 있을 수 있다.
            continue
    return None


def _install():
    tool_dir = os.path.dirname(os.path.abspath(__file__))
    _log("START version={} python={}".format(INSTALLER_VERSION, sys.executable))
    _log("install.py={}".format(os.path.abspath(__file__)))
    _log("tool_dir={}".format(tool_dir))
    if os.path.basename(tool_dir) != FOLDER_NAME:
        _log("FAIL folder name: expected={} actual={}".format(FOLDER_NAME, os.path.basename(tool_dir)))
        cmds.confirmDialog(
            title=u"설치 폴더 확인",
            message=u"install.py를 sentInManager 폴더 안에 둔 채로 드롭하세요.",
            button=[u"확인"],
        )
        return None

    missing = []
    for name in REQUIRED_FILES:
        path = os.path.join(tool_dir, name)
        exists = os.path.isfile(path)
        _log("CHECK {} {}".format("OK" if exists else "MISSING", path))
        if not exists:
            missing.append(path)
    if missing:
        _log("FAIL required files: {}".format(len(missing)))
        cmds.confirmDialog(
            title=u"필수 파일 없음",
            message=u"실행한 설치 파일: {}\n없는 파일:\n{}".format(
                os.path.abspath(__file__), u"\n".join(missing)
            ),
            button=[u"확인"],
        )
        return None

    _log("CHECK files passed; looking for active Shelf")
    shelf_top = mel.eval("$tmpVar=$gShelfTopLevel")
    _log("Shelf top={}".format(shelf_top))
    shelf = cmds.tabLayout(shelf_top, query=True, selectTab=True)
    _log("Selected Shelf={}".format(shelf))
    if not shelf:
        _log("FAIL no Shelf selected")
        cmds.confirmDialog(
            title=u"Shelf 선택 필요",
            message=u"Maya에서 Shelf 탭을 선택한 뒤 다시 드롭하세요.",
            button=[u"확인"],
        )
        return None

    command = _shelf_command(tool_dir)
    button = _existing_button(shelf)
    _log("Existing SentIn button={}".format(button))
    options = dict(
        annotation="Sent In Manager",
        label="SentIn",
        image="pythonFamily.png",
        command=command,
        sourceType="python",
        imageOverlayLabel="SentIn",
        overlayLabelColor=(1, 0.25, 0.25),
        docTag=BUTTON_TAG,
    )
    if button:
        _log("Updating Shelf button={}".format(button))
        cmds.shelfButton(button, edit=True, **options)
        action = u"기존 버튼 갱신"
    else:
        _log("Creating Shelf button in={}".format(shelf))
        button = cmds.shelfButton(parent=shelf, **options)
        action = u"새 버튼 생성"

    try:
        _log("Saving Shelf settings")
        saved = cmds.saveAllShelves(shelf_top)
    except RuntimeError as error:
        _log("Shelf save FAILED: {}".format(error))
        saved = False
    _log("Shelf save result={}".format(saved))
    save_message = u"Shelf 설정 저장 완료" if saved else u"Shelf 저장 실패: Maya Shelf Editor에서 Save All Shelves를 실행하세요."
    cmds.confirmDialog(
        title=u"설치 완료",
        message=u"경로: {}\nShelf: {}\n{}\n{}".format(
            tool_dir, shelf, action, save_message
        ),
        button=[u"확인"],
    )
    _log("DONE button={} shelf={}".format(button, shelf))
    return button


def onMayaDroppedPythonFile(*args):
    _log("DROP HANDLER CALLED")
    try:
        return _install()
    except Exception as error:
        _log("ERROR {}: {}".format(type(error).__name__, error))
        traceback.print_exc()
        raise
