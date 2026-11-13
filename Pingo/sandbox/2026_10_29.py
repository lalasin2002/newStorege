import maya.cmds as cmds
import maya.mel as mel
import os, time, shutil ,pprint

def turnOfflookDev(clearUndo=False):
    mayaUsdNode = cmds.ls("mayaUsdLayer*", long=True) or []
    mayaUsdScript = cmds.ls("LookdevXUIConfigurationScriptNode*", type="script" , long = 1) or []
    plugins  = ["LookdevXMaya" , "mayaUsdPlugin"]
    
    
    removeData = list(dict.fromkeys(mayaUsdNode + mayaUsdScript))
    totalData = len(removeData)
    totalPlugins = len(plugins)
    log = ""
    
    
    
    for i , item in enumerate(removeData):
        try:
            if not cmds.objExists(item):
                continue
            cmds.lockNode(item, lock=False)
            cmds.delete(item)
            log += u" {}. - {} 데이터 제거 \n" .format(i+1 , item)  
        except RuntimeError as e:
            log += (" {}. - {} 제거 실패 {}\n".format(i+1,item,  e))
    
    
    
    if clearUndo:
        cmds.flushUndo()
    log +="--"* 5 +u"플러그인" + "--"*5 +"\n"
    
    for i , plug in enumerate(plugins)  :
        
        if cmds.pluginInfo(plug, q=True, loaded=True):
            cmds.pluginInfo(plug, e=True, autoload=False)
            try:
                cmds.unloadPlugin(plug, force=True)
                log += u"{}. - {} 언로드 완료\n".format(i + 1, plug)

            except RuntimeError as e:
                log += u" {}. - {} 자동 로드 해제 / 언로드 실패\n".format(
                    i + 1, plug
                )
                log += u"사유: {}\n".format(e)

        else:
            log += u" {}. - {} 이미 언로드 상태\n".format(i + 1, plug)
        
        log += u" {}. - {} 플러그인 체크 해체" .format( i+1 ,plug  ) 
    
    
    cmds.pluginInfo(savePluginPrefs=True)
    log += "--" * 10 +"\n"
    log += u">>> {}의 데이터 제거  , {}의 플러그 인 해체".format(totalData, totalPlugins)
    return log
        
work = turnOfflookDev(True)
print (work)