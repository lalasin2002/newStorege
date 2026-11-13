# -*- coding: utf-8 -*-
import maya.cmds as cmds
import maya.api.OpenMaya as om
import math

def createPocif(Name=None, CrvName="", Parameter=0, TurnOnPercentage=True, connectTask=None):
    """
    'pointOnCurveInfo' 노드를 생성하고, 매개변수 및 백분율 모드를 설정합니다.
    선택적으로 주어진 커브에 연결합니다.

    Args:
        Name (str): 생성할 'pointOnCurveInfo' 노드의 이름.
        CrvName (str, optional): 연결할 커브의 이름(Transform 또는 Shape). 비어 있으면 연결하지 않습니다.
        Parameter (float, optional): 'parameter' 속성에 설정할 값. 기본값은 0.
        TurnOnPercentage (bool, optional): 'turnOnPercentage' 속성을 활성화할지 여부. 기본값은 True.
        connectTask (list, optional): [ (NodeAttr, target.attr), ... ] 형태의 연결 리스트.

    Returns:
        str: 생성된 'pointOnCurveInfo' 노드의 이름.
    """
    try:
        string_type = basestring
    except NameError:
        string_type = str

    # 노드 생성
    pocifDict = {}
    if isinstance(Name, string_type):
        pocifDict["n"] = Name
        
    POCIF = cmds.createNode('pointOnCurveInfo', **pocifDict)
    cmds.setAttr("{}.turnOnPercentage".format(POCIF), TurnOnPercentage)
    cmds.setAttr("{}.parameter".format(POCIF), Parameter)

    if cmds.objExists(CrvName):
        shapes = cmds.listRelatives(CrvName, shapes=True, noIntermediate=True) or []
        target_curve = shapes[0] if shapes else CrvName
        
        if cmds.objExists("{}.worldSpace[0]".format(target_curve)):
            cmds.connectAttr("{}.worldSpace[0]".format(target_curve), "{}.inputCurve".format(POCIF), f=True)

    if isinstance(connectTask, list) and all(isinstance(x, tuple) and len(x) == 2 for x in connectTask):
        for nodeAttr, connectTarget in connectTask:
            source_attr = "{}.{}".format(POCIF, nodeAttr)
            if cmds.objExists(source_attr) and cmds.objExists(connectTarget):
                cmds.connectAttr(source_attr, connectTarget, f=True)
    return POCIF

selects = cmds.ls(sl =1 , fl =1)

div = 1.0/(len(selects )-1)
curve = "C_lipUp_BlshPocifJNT_CRV"
prefix_name = "C_lipUp_BlshPocifJNT_CRV"
for i ,x in enumerate(selects):
    num = 1+1
    par = div * i
    name = "{}_{}_pointOnCurveInfo".format(prefix_name , num)
    pocif = createPocif(Name = name , CrvName = curve , Parameter = par , TurnOnPercentage = True)
    Jnt = cmds.createNode("joint" , n = "{}_{}_JNT" .format(prefix_name , num))
    cmds.connectAttr("{}.position" .format(pocif) , "{}.translate" .format(Jnt) , f =1)
        
       
    