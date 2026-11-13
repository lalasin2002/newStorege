# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import re
import maya.api.OpenMaya as om
import maya.cmds as cmds
import os,sys,math


def createCustomNode( names , nodeType , setValueDict = None , cnt_sourceDict = None , cut_destinationDict = None):

        '''
        Maya 노드를 생성하고 속성값과 입출력 연결을 한 번에 설정한다.

        Args:
            names (str): 생성할 노드의 이름.
            nodeType (str): Maya 노드 타입. 예: ``"multiplyDivide"``.
            setValueDict (dict, optional): 설정할 속성 정보. 키는 노드 속성명이고,
                값은 ``value``와 선택적인 ``type``을 담은 딕셔너리다.
            cnt_sourceDict (dict, optional): 입력 연결 정보. 키는 원본
                ``"노드.속성"``이고 값은 새 노드의 입력 속성명이다.
            cut_destinationDict (dict, optional): 출력 연결 정보. 키는 새 노드의
                출력 속성명이고 값은 대상 ``"노드.속성"``이다.

        Returns:
            tuple or None: 생성 성공 시 ``(node, printResult)``를 반환한다.
            ``printResult``에는 생성된 노드 정보, 설정 및 연결 결과, 처리 중
            발생한 오류 목록이 들어 있다. 노드 생성에 실패하면 ``None``을 반환한다.

        Raises:
            ValueError: 필수 인수가 문자열이 아니거나 선택 인수가 딕셔너리가
                아닌 경우 발생한다.

        Example:
            >>> node, result = createNode(
            ...     "example_multiplyDivide",
            ...     "multiplyDivide",
            ...     setValueDict={
            ...         "input1": {"value": (10, 10, 10), "type": "double3"}
            ...     },
            ...     cnt_sourceDict={"driver.translateX": "input2X"},
            ...     cut_destinationDict=[("outputX", "driven.translateX")]
            ... )

        '''
        try:
            string_type = basestring
        except NameError:
            string_type = str
        node = None
        printResult = {
            "name" : None,
            "nodeType" : None,
            "setAttr" : {},
            "sources" : {},
            "destinations" : {},
            "error" : []
        }

        for varName , x in [ ( "names" ,names) ,  ( "nodeType" ,nodeType)]:
            if not isinstance(x , string_type):
                raise ValueError("> createNode : {} - {} 는 문자열 타입이어야합니다. ".format(varName , x))

        if setValueDict and not isinstance( setValueDict , dict ):
            raise ValueError(u"> createNode : setValueDict 는 dict 자료형이어야합니다. ")
        if cnt_sourceDict and not isinstance( cnt_sourceDict , list ):
            raise ValueError(u"> createNode : cnt_sourceDict 는 list 자료형이어야합니다. " )
        if cut_destinationDict and not isinstance( cut_destinationDict, list ):
            raise ValueError(u"> createNode : cut_destinationDict 는 list 자료형이어야합니다. " )
        try:
            node = cmds.createNode( nodeType , n =  names ) 
            printResult["name"] = node
            printResult["nodeType"] = nodeType

        except:
            node = None

        if node is None:
            return None

        compoundTypes = (
                "double2", "double3",
                "float2", "float3",
                "long2", "long3",
                "short2", "short3"
            )

        if setValueDict:
            setDict = {}
            for inputAttr, attrData in setValueDict.items():
                try:
                    flags = {}
                    if not isinstance(attrData, dict):
                        raise ValueError(
                            u"> createNode : dict {}  자료형이어야 합니다.".format(inputAttr)
                        )
                    if "value" not in attrData:
                        raise ValueError(
                            u"> createNode : setValue {}가 정의되지 않았습니다.".format(inputAttr)
                        )

                    setValue = attrData.get("value")
                    setType = attrData.get("type")

                    if setType:
                        flags = {"type" : setType}
                    keyData = "{}.{}".format(node, inputAttr)

                    if setType in compoundTypes:
                        cmds.setAttr(keyData, *setValue, **flags)
                    else:
                        cmds.setAttr(keyData, setValue, **flags)


                    setDict[keyData] = setValue


                except Exception as e:
                    print ("> createNode : 오류 내용 {}" .format(e))
                    printResult["error"].append("> createNode : 오류 내용 {}\n".format(e))
            printResult["setAttr"] = setDict
            

        if cnt_sourceDict:
            sourceData = {}
            for sourceObjAttr , nodeAttr in cnt_sourceDict:
                try:
                    valueData = "{}.{}" .format(node, nodeAttr)
                    cmds.connectAttr(sourceObjAttr , valueData ,f =1)
                    sourceData[sourceObjAttr ] = valueData
                except Exception as e:
                    print ("> createNode : 오류 내용 {}" .format( e))
                    printResult["error"].append("> createNode 오류 내용 {}\n".format( e))
            printResult["sources"] = sourceData

        if cut_destinationDict:
            destinationData = {}
            for outputAttr , destination in cut_destinationDict:
                try:
                    key_outData = "{}.{}".format(node , outputAttr)
                    cmds.connectAttr(key_outData , destination ,f =1)
                    destinationData[key_outData] = destination
                except Exception as e:
                    print ("> createNode  오류 내용 {}" .format( e))
                    printResult["error"].append("> createNode  오류 내용 {}\n".format( e))
            printResult["destinations"] = destinationData

        return node , printResult



class setup_multMarix():
    def __init__(self , names = None):
        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str
        self.logs= ""
        self.creatNodeFlags = {}
        self.date = {}
        self.current_multMatrix = None
        self.current_decompose = None
        self.names = names 
        '''
        self.defaultValuePlan = { 
                                    "setAttr": {},
                                    "source" :  {},
                                  "destination" : {},
                                 }
        '''


        self.setName(self.names)

        

    def setName(self, names = None , log = False):
        self.names = names
        setFlag = {}
        if isinstance(self.names ,self.string_type ):
            setFlag = {"name" : self.names}
        self.creatNodeFlags.update(setFlag)
        if log:
            self.logs += "> setup_multMarix.setName : {}\n" .format(self.names)

    def createNode(self , names = None):
        if names and isinstance(names ,self.string_type ):
            self.setName(names)

        node = cmds.createNode("multMatrix" , **self.creatNodeFlags)
        self.current_multMatrix = node 
        return node 

    def getOffsetMatrix(self, target_and_attr , inverseTarget_and_attr  ):
        exists = [target_and_attr , inverseTarget_and_attr]
        for item in exists:
            if not cmds.objExists(item):
                raise ValueError("> setup_multMarix.getOffsetMatrix : Object or attribute does not exist: {}".format(item))

        targetValue_matrix = cmds.getAttr(target_and_attr)
        inverseTargetValue_matrix = cmds.getAttr(inverseTarget_and_attr)

        targetMatrix = om.MMatrix(targetValue_matrix)
        inverseMatrix = om.MMatrix(inverseTargetValue_matrix)

        offsetMatrix = targetMatrix * inverseMatrix

        return list(offsetMatrix)


def insertGrp(target, names=[], match=True, keepParent=True):
    '''
    대상 오브젝트와 기존 부모 노드 사이에 지정된 이름의 새로운 그룹 계층을 순차적으로 끼워 넣습니다.

    Args:
        target (str): 그룹을 씌울 기존 자식 대상 오브젝트 이름.
        names (list, optional): 생성할 중간 그룹 노드들의 이름 리스트. 기본값은 [].
        match (bool, optional): 생성되는 새 그룹들의 트랜스폼을 target 오브젝트의 위치/회전에 맞출지 여부. 기본값은 True.
        keepParent (bool, optional): 기존 target의 부모 계층을 유지하여, 새로 만들어진 가장 상위 그룹을 그 부모 아래에 넣을지 여부. 기본값은 True.

    Returns:
        list: 새롭게 생성된 중간 그룹 노드들의 리스트.
    '''
    Groups = []
    isParent = None
    matrix = None
    
    if keepParent:
        isParent = cmds.listRelatives(target, p=1, fullPath=1)

    if match:
        matrix = cmds.xform(target, q=1, ws=1, m=1)
        
    child = None
    for x in names:
        if child is None:
            child = target 

        grp = cmds.createNode("transform", n=x)
        if matrix:
            cmds.xform(grp, ws=1, m=matrix)
            
        cmds.parent(child, grp)
        Groups.append(grp)
        child = grp

    if isParent:
        cmds.parent(Groups[-1], isParent[0])

    return Groups


selects = cmds.ls(sl =1)

pattern = r"(Up_wing)([0-9]+)"

for ctrl in selects:
    search = re.search(pattern , ctrl)
    isExist = False
    subsB = None
    subsC = None
    names = None
    num =None
    if search:
        matchNames = search.groups()
        print (matchNames)

        names = matchNames[0]
        num = matchNames[1]

        subsB = "{}B{}_Detail_Ctrl_offset" .format(names , num)
        subsC = "{}C{}_Detail_Ctrl_offset" .format(names , num)

        isExist = all(cmds.objExists(x) for x in [subsB , subsC])

    if isExist:
        ratioB_attr = "{}.wingB_ratio" .format(ctrl)
        ratioC_attr = "{}.wingC_ratio" .format(ctrl)

        subsB_name = "{}B{}".format(names , num)
        subsC_name = "{}C{}".format(names , num)

        parentB = cmds.listRelatives(subsB , p =1)
        parentC = cmds.listRelatives(subsC , p =1)



        subs_translateB_group = cmds.createNode( "transform" ,n = subsB_name + "_translate_move" )
        subs_translateC_group = cmds.createNode( "transform"  ,n =  subsC_name + "_translate_move" )

        subs_B_groups = insertGrp(subs_translateB_group , [subsB_name + "_translate_move_Offset"] , False , None)
        subs_C_groups = insertGrp(subs_translateC_group , [subsC_name + "_translate_move_Offset"] , False , None)


        insertB_group = insertGrp(subsB , [subsB + "_local_offset"])
        insertC_group = insertGrp(subsC , [subsC + "_local_offset"])

        pos_B = cmds.xform(subsB , ws =1 , q =1 , t =1)
        pos_C = cmds.xform(subsC , ws =1 , q =1 , t =1)
        rotate_data = cmds.xform(ctrl, ws =1 , q =1 , ro =1)
        

        cmds.xform(subs_B_groups[-1] , ws =1 , t = pos_B)
        cmds.xform(subs_C_groups[-1] , ws =1 , t = pos_C)
        cmds.xform(subs_B_groups[-1] , ws =1 , ro =rotate_data)
        cmds.xform(subs_C_groups[-1] , ws =1 , ro = rotate_data)

        

        cmds.parent(subs_B_groups[-1] , parentB[0])
        cmds.parent(subs_C_groups[-1] , parentC[0])

        cmds.parent(insertB_group[-1] , subs_translateB_group)
        cmds.parent(insertC_group[-1] , subs_translateC_group)



        cntSource_B_data = [
            ("{}.translateX" .format(ctrl),  "input1X"),
            ("{}.translateY" .format(ctrl),  "input1Y"),
            ("{}.translateZ" .format(ctrl),  "input1Z"),
            (ratioB_attr  , "input2X"),
            (ratioB_attr  , "input2Y"),
            (ratioB_attr  , "input2Z"),
        ]
        cntSource_C_data = [
                ("{}.translateX" .format(ctrl),  "input1X"),
                ("{}.translateY" .format(ctrl),  "input1Y"),
                ("{}.translateZ" .format(ctrl),  "input1Z"),
                (ratioC_attr  , "input2X"),
                (ratioC_attr  , "input2Y"),
                (ratioC_attr  , "input2Z"),
        ]
        cntDestination_B_data = [
            ("outputX" , "{}.translateX" .format(subs_translateB_group)),
            ("outputY" , "{}.translateY" .format(subs_translateB_group)),
            ("outputZ" , "{}.translateZ" .format(subs_translateB_group)),
        ]
        cntDestination_C_data = [
            ("outputX" , "{}.translateX" .format(subs_translateC_group)),
            ("outputY" , "{}.translateY" .format(subs_translateC_group)),
            ("outputZ" , "{}.translateZ" .format(subs_translateC_group)),
        ]

        ratioB_node = createCustomNode(
                    subsB_name + "translate_multiplyDivide" ,
                    "multiplyDivide" ,
                    None , 
                    cntSource_B_data,
                    cntDestination_B_data
        )
        ratioC_node = createCustomNode(
                    subsC_name + "translate_multiplyDivide" ,
                    "multiplyDivide" ,
                    None , 
                    cntSource_C_data,
                    cntDestination_C_data
                )



'''
selects = cmds.ls(sl =1)

pattern = r"(Up_wing)([0-9]+)"

for ctrl in selects:
    search = re.search(pattern , ctrl)
    isExist = False
    subsB = None
    subsC = None
    names = None
    num =None
    if search:
        matchNames = search.groups()
        print (matchNames)

        names = matchNames[0]
        num = matchNames[1]

        subsB = "{}B{}_Detail_Ctrl_offset" .format(names , num)
        subsC = "{}C{}_Detail_Ctrl_offset" .format(names , num)

        isExist = all(cmds.objExists(x) for x in [subsB , subsC])

    if isExist:
        ratioB_attr = "{}.wingB_ratio" .format(ctrl)
        ratioC_attr = "{}.wingC_ratio" .format(ctrl)

        subsB_name = "{}B{}".format(names , num)
        subsC_name = "{}C{}".format(names , num)


        cntSource_B_data = [
            ("{}.rotateX" .format(ctrl),  "input1X"),
            ("{}.rotateY" .format(ctrl),  "input1Y"),
            ("{}.rotateZ" .format(ctrl),  "input1Z"),
            (ratioB_attr  , "input2X"),
            (ratioB_attr  , "input2Y"),
            (ratioB_attr  , "input2Z"),
        ]
        cntSource_C_data = [
                    ("{}.rotateX" .format(ctrl),  "input1X"),
                    ("{}.rotateY" .format(ctrl),  "input1Y"),
                    ("{}.rotateZ" .format(ctrl),  "input1Z"),
                    (ratioC_attr  , "input2X"),
                    (ratioC_attr  , "input2Y"),
                    (ratioC_attr  , "input2Z"),
                ]

        cntDestination_B_data = [
            ("outputX" , "{}.rotateX" .format(subsB)),
            ("outputY" , "{}.rotateY" .format(subsB)),
            ("outputZ" , "{}.rotateZ" .format(subsB)),
        ]
        cntDestination_C_data = [
            ("outputX" , "{}.rotateX" .format(subsC)),
            ("outputY" , "{}.rotateY" .format(subsC)),
            ("outputZ" , "{}.rotateZ" .format(subsC)),
        ]




        ratioB_node = createCustomNode(
            subsB_name + "rotate_multiplyDivide" ,
            "multiplyDivide" ,
            None , 
            cntSource_B_data,
            cntDestination_B_data
        )
        ratioC_node = createCustomNode(
                    subsC_name + "rotate_multiplyDivide" ,
                    "multiplyDivide" ,
                    None , 
                    cntSource_C_data,
                    cntDestination_C_data
                )

        subsB_space = cmds.listRelatives(subsB , p =1)
        subsC_space = cmds.listRelatives(subsC , p =1)

        cmds.pointConstraint(ctrl , subsB_space[0] , mo=1)
        cmds.pointConstraint(ctrl , subsC_space[0] , mo =1)
        cmds.scaleConstraint(ctrl , subsB_space[0] , mo =1)
        cmds.scaleConstraint(ctrl , subsC_space[0] , mo=1)



'''