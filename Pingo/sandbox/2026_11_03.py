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
        if cnt_sourceDict and not isinstance( cnt_sourceDict , dict ):
            raise ValueError(u"> createNode : cnt_sourceDict 는 dict 자료형이어야합니다. " )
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
            for sourceObjAttr , nodeAttr in cnt_sourceDict.items():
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


pattern =r"([L:R]_)([a-zA-Z0-9]+)(_Detail)"

selects = cmds.ls(sl =1 , type = "joint")

for jnt in selects:
    search = re.search(pattern , jnt)
    if search:
        match_string = search.group()
        print (match_string)
        elements = "{}_matrixElement" .format(match_string)
        if not cmds.objExists(elements):
            continue

        setup = setup_multMarix("{}_multMatrix" .format(match_string))
        multMatrixNode = setup.createNode()

        cmds.connectAttr(elements + ".matrix" , multMatrixNode + ".matrixIn[1]" , f =1)
        cmds.connectAttr(jnt + ".parentInverseMatrix[0]" , multMatrixNode + ".matrixIn[2]" , f =1)

        decomposeNode = createCustomNode(
            names = "{}_decomposeMatrix" .format(match_string),
            nodeType="decomposeMatrix",
            setValueDict = None,
            cnt_sourceDict={multMatrixNode + ".matrixSum": "inputMatrix"},
            cut_destinationDict=[("outputTranslate", jnt + ".translate"),
                                  ("outputRotate", jnt + ".rotate"),
                                  ("outputScale", jnt + ".scale")]
        )
        getOffsetRotate = cmds.xform(jnt , ws =1 , q =1 , ro =1)
        rotation = om.MEulerRotation(
            math.radians(getOffsetRotate[0]),
            math.radians(getOffsetRotate[1]),
            math.radians(getOffsetRotate[2])

        )
        offsetMatrix = rotation.asMatrix()
        cmds.setAttr(multMatrixNode + ".matrixIn[0]" , list(offsetMatrix) , type = "matrix")


            

        

