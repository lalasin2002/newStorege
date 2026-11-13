# -*- coding: utf-8 -*-
import sys, os
import maya.cmds as cmds
import maya.mel as mel


def onMayaDroppedPythonFile(*args):
    current_file_path = os.path.normpath(__file__)
    current_dir = os.path.dirname(current_file_path)
    missingfiles = []
    checkCodeFiles = ["autoRig.py" , "autoRig.pyc"]
    checkOthers = ["autoRig.ui","ctrls_data","guide_rigs","rig_module","tools"]

    if "autoRig" in current_dir and os.path.exists(current_dir):
        isDir = True

    nonExistCodes =[]
    for codeFile in checkCodeFiles:
        codePath = os.path.join(current_dir ,  codeFile )
        if not os.path.exists(codePath):
            nonExistCodes.append(codeFile)
        else:
            isCode = True
            break

    if isCode == False:
        missingfiles += nonExistCodes
    
    for other in checkOthers:
        otherPath = os.path.join(current_dir , other)
        if not os.path.exists(otherPath):
            missingfiles.append(other)
    
    if not checkOthers in missingfiles:
        isOthers = True

    if isDir == False:
        cmds.confirmDialog( title = u"'autoRig 폴더' 채로두세요" , message = "autoRig 폴더 안이 아님",button=[u"확인"] )
        return
    
    if missingfiles:
        missing_str = ", ".join(missingfiles)
        cmds.confirmDialog(title= u"주요 파일이 없음", message = u"{a} 이 없습니다" .format(a = missing_str)  ,button=[u"파일을 확인하세요"] )
        return
    
    command_template = """
import sys
import os
ToolPath = r"{path}"
parentPath = os.path.dirname(ToolPath)

# autoRig.py를 top-level module로 로드하지 않고 autoRig package로 로드한다.
# 프로젝트 폴더 자체가 sys.path에 있으면 다른 프로젝트의 tools package와
# 충돌할 수 있으므로 부모 폴더만 검색 경로의 최우선에 둔다.
if ToolPath in sys.path:
    sys.path.remove(ToolPath)
if parentPath not in sys.path:
    sys.path.insert(0, parentPath)

# 이전 shelf가 autoRig.py를 top-level module로 로드한 Maya session도 정리한다.
loadedAutoRig = sys.modules.get("autoRig")
if loadedAutoRig is not None and not hasattr(loadedAutoRig, "__path__"):
    del sys.modules["autoRig"]

from autoRig import autoRig as autoRigModule
try:
    import importlib
    importlib.reload(autoRigModule)
except:
    reload(autoRigModule)

if __name__ == "__main__":
    try:
        autoRigUi.close()
        autoRigUi.deleteLater()
    except:
        pass

    autoRigUi = autoRigModule.DesignerUI()
    autoRigUi.show()
"""
    final_command = command_template.format(path=current_dir)
    gShelfTopLevel = mel.eval('$tmpVar=$gShelfTopLevel')
    current_shelf = cmds.tabLayout(gShelfTopLevel, query=True, selectTab=True)

    cmds.shelfButton(
        parent=current_shelf,
        annotation="autoRig",
        label="autoRig",
        image="pythonFamily.png",
        command=final_command,
        sourceType="python",
        imageOverlayLabel="autoRig", 
        overlayLabelColor=(1, .25, .25)
    )
    cmds.confirmDialog(
        title= u"설치 완료",
        message=u"설치 경로(sys.path) :: {}\n\n autoRig 버튼 생성 위치 :: {}" .format(current_dir ,current_shelf),
        button=["Close"]
    )
