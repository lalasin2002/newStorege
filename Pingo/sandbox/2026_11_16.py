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



count =25
div = (1.0/(count-1))

names = "conveyorBeltA"

for num in range(0 , count):
    parameter = num * div

    


    locator = cmds.spaceLocator(n =names + "_{}_locator".format(str(num+1).zfill(2)  ))[0]
    setValues = {
            "parameter" : parameter,
            "turnOnPercentage" : True
    
        }


    inputConnectData = [
        ("ConveyorBeltA_offset_curveShape.worldSpace[0]" , "inputCurve")
    ]


    connectData = [
        ("position" ,locator + ".translate" )

    ]


    pointOnCurve = createCustomNode(
        names = names + "_{}_pocif".format(str(num+1).zfill(2) ),
        nodeType = "pointOnCurveInfo",
        setValueDict = setValues,
        cnt_sourceDict = inputConnectData,
        cut_destinationDict = connectData
        )



    



