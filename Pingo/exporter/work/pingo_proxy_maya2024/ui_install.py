# -*- coding: utf-8 -*-
import sys, os
import maya.cmds as cmds
import maya.mel as mel


def onMayaDroppedPythonFile(*args):
    current_file_path = os.path.normpath(__file__)
    current_dir = os.path.dirname(current_file_path)

    fileName = "pingo_proxy_maya2024.pyd"
    modName = "pingo_proxy_maya2024"
    folderName = "pingo_proxy_maya2024"
    isDir = False
    isFile = False

    filePath = os.path.join(current_dir , fileName)

    if os.path.exists(current_dir) is False:
        cmds.confirmDialog(
            title = u"{}'폴더'가 없음".format(folderName),
            message = u"{} 폴더 가 없습니다 설치파일의 폴더명을 확인해주세요".format(folderName),
            button = u"닫기"
            )
    if os.path.exists(filePath) is False:
        cmds.confirmDialog(
            title = u"{}'파일'이 없음" .format(fileName),
            message = u"설치폴더 안에 {} 이 없습니다. 파일을 확인해주세요".format(fileName),
            button = u"닫기"
            )
    
    command_temp = """
import sys
import os
toolPath = r"{path}"
if toolPath not in sys.path:
    sys.path.append(toolPath)

import {mod}
if sys.version_info[0] >= 3:
    import importlib
    importlib.reload({mod})
else:
    reload({mod})

if __name__ == "__main__":
    {mod}.show_ui()
    
"""
    final_command = command_temp.format(path=current_dir , mod =modName)
    gShelfTopLevel = mel.eval('$tmpVar=$gShelfTopLevel')
    current_shelf = cmds.tabLayout(gShelfTopLevel, query=True, selectTab=True)
    cmds.shelfButton(
        parent=current_shelf,
        annotation = "proxy_tool",
        label="proxy_tool2024",
        image="pythonFamily.png",
        command=final_command,
        sourceType="python",
        imageOverlayLabel="proxy_tool2024", 
        overlayLabelColor=(1, .25, .25)
    )
    cmds.confirmDialog(
            title= u"설치 완료",
            message=u"설치 되었습니다. \n\n 버튼 생성 위치 :: {}" .format(current_shelf),
            button=["Close"]
    )



        