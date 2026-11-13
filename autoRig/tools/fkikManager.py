
# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import maya.api.OpenMaya as om
import maya.cmds as cmds
import os,sys , pprint


class fkManager():
    def __init__(self):

        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str

        self.workPlan = {}
        self.detailPlan = {
            "joint" : None,
            "ctrl" : None,
            "index" : None,
            "parentConstraint" : None,
            "pointConstraint" : None,
            "orientConstraint" : None,
            "scaleConstraint" : None,
            "parentConstraint_maintainOffset" : None,
            "pointConstraint_maintainOffset" : None,
            "orientConstraint_maintainOffset" : None,
            "scaleConstraint_maintainOffset" : None,
            "source_connectData" : []
        }

    def defineJoint(self , Jnt , index = None):
        methodName = "defineJoint"
        self._jointRaise(Jnt , methodName , False)

        if index is not None:
            if isinstance(index, bool) or not isinstance(index, int):
                raise ValueError(u"> fkManager.{} : index 입력에는 int만 적용됩니다.".format(methodName))
            if index < 0:
                raise ValueError(u"> fkManager.{} : index는 0 이상이어야 합니다." .format(methodName))

        existJnt_in_plan = self.workPlan.get(Jnt)
        if index is None:
            index = self._queryIndex()
    
        data = {
            "joint" : Jnt,
            "index" : index 
        }
        

        if existJnt_in_plan:
            self.workPlan[Jnt].update(data)
        else:
            copyData = self._createDatailPlan()
            copyData.update(data)
            self.workPlan[Jnt] = copyData

    def defineCtrl(self , ctrl , Jnt ):
        methodName = "defineCtrl"

        self._jointRaise(Jnt , methodName , True)
        self._existObjectRaise(ctrl , methodName , True , True)
        existJnt_in_plan = self.workPlan.get(Jnt)

        data = {
            "ctrl" : ctrl
        }

        self.workPlan[Jnt].update(data)

    def define_parentConstraint(self , Jnt ,apply = True , maintainOffset = True , ctrl = None):
        methodName = "define_parentConstraint"
        self._jointRaise(Jnt , methodName , True)

        self._boolRaise(apply , methodName)
        self._boolRaise(maintainOffset  , methodName)

        data = {
            "parentConstraint" : apply ,
            "parentConstraint_maintainOffset" : maintainOffset
        }

        if ctrl:
            self.defineCtrl(ctrl , Jnt)
        self.workPlan[Jnt].update(data)


    def define_pointConstraint(self , Jnt , apply = True , maintainOffset = True , ctrl = None):
        methodName = "define_pointConstraint"
        self._jointRaise(Jnt , methodName , True)
        
        self._boolRaise(apply , methodName)
        self._boolRaise(maintainOffset  , methodName)

        data = {
            "pointConstraint" : apply ,
            "pointConstraint_maintainOffset" : maintainOffset
        }

        if ctrl:
            self.defineCtrl(ctrl , Jnt)
        self.workPlan[Jnt].update(data)

    def define_orientConstraint(self , Jnt , apply = True , maintainOffset = True , ctrl = None):
        methodName = "define_orientConstraint"
        self._jointRaise(Jnt , methodName , True)
        
        self._boolRaise(apply , methodName)
        self._boolRaise(maintainOffset  , methodName)

        data = {
            "orientConstraint" : apply ,
            "orientConstraint_maintainOffset" : maintainOffset
        }

        if ctrl:
            self.defineCtrl(ctrl , Jnt)
        self.workPlan[Jnt].update(data)

    def define_scaleConstraint(self , Jnt , apply = True , maintainOffset = True , ctrl = None):
        methodName = "define_scaleConstraint"
        self._jointRaise(Jnt , methodName , True)
        
        self._boolRaise(apply , methodName)
        self._boolRaise(maintainOffset  , methodName)

        data = {
            "scaleConstraint" : apply ,
            "scaleConstraint_maintainOffset" : maintainOffset
        }

        if ctrl:
            self.defineCtrl(ctrl , Jnt)
        self.workPlan[Jnt].update(data)

    def set_source_connectData(self , Jnt , inputConnects):
        '''
        inputConnects = [
        ("object.scaleX"  , "scaleX" )
        
        ]
        '''

        methodName = "set_source_connectData"
        self._jointRaise(Jnt , methodName , True)

        if not isinstance(inputConnects , list):
            raise ValueError(u"> fkManager.{} : inputConnects 는 list이어야합니다.".format(methodName) .format(methodName))

        check_tupleElement = all(isinstance(element , tuple) and len(element) == 2 for element in inputConnects )
        if check_tupleElement is False:
            raise ValueError(u"> fkManager.{} : inputConnects 의 tuple element는 tuple 이어야하며 , 크기는 2이어야합니다.".format(methodName))
        
        check_elementString_in_tuple = all( isinstance(element , self.string_type) for tupleData in inputConnects for element in  tupleData )
        if check_elementString_in_tuple is False:
            raise ValueError(u"> fkManager.{} : inputConnects의 최종 element는 string 타입이여야합니다.".format(methodName))


        self.workPlan[Jnt]["source_connectData"] = inputConnects
        

    def check_plan(self):
        methodName = "check_plan"
        check_attrs = [".translate" , ".rotate" , ".scale"]

        if not self.workPlan:
            raise ValueError(u"> fkManager.{} : 작업계획이 없습니다. ".format(methodName))

        for Jnt , data in self.workPlan.items():
            existJnt = cmds.objExists(data.get("joint"))
            existCtrl = cmds.objExists(data.get("ctrl"))

            isParent = data.get("parentConstraint")
            isPoint = data.get("pointConstraint")
            isOrient = data.get("orientConstraint" )
            isScale = data.get("scaleConstraint")

            if existJnt is False:
                raise ValueError(u"> fkManager.{} : {} 지정된 조인트 가 없습니다.".format(methodName ,data.get("joint") ))
            if existCtrl is False:
                raise ValueError(u"> fkManager.{} : {} 지정된 오브젝트가 없습니다.".format(methodName ,data.get("ctrl") ))

            source_data = cmds.listConnections(data.get("joint")  , s =1 ,d =0 , p=1)
            source_attrs = [source_data[x] for x in range(1, len(source_data) , 2) if source_data[x] if check_attrs  ]

            




















    #--------------------------------------------helper


    def _createDatailPlan(self ):
        detailPlan = {
                    "joint" : None,
                    "ctrl" : None,
                    "index" : None,
                    "parentConstraint" : None,
                    "pointConstraint" : None,
                    "orientConstraint" : None,
                    "scaleConstraint" : None,
                    "parentConstraint_maintainOffset" : None,
                    "pointConstraint_maintainOffset" : None,
                    "orientConstraint_maintainOffset" : None,
                    "scaleConstraint_maintainOffset" : None,
                    "source_connectData" : []
                }

        return detailPlan

    def _queryIndex(self):
        used_indices ={ data.get("index") for data in self.workPlan.values() if data.get("index") is not None}
        index = 0
        while index in used_indices:
            index += 1
        return index



    def _boolRaise(self , names , methodName):
        if not isinstance(names , bool):
            raise ValueError(u"> fkManager.{} : {} 입력은 True , False 만 가능합니다." .format(methodName , names))

        

    def _jointRaise(self , joint , methodName , checkRegistered=True):
        """Joint 존재 여부, 노드 타입과 등록 상태를 검증한다.

        Args:
            joint (str): 검사할 Maya 노드 이름.
            methodName (str): 오류 메시지에 표시할 호출 메서드 이름.
            checkRegistered (bool): True이면 ``workJoints`` 등록 여부도 확인한다.

        Raises:
            ValueError: 노드가 없거나 Joint가 아니거나 등록되지 않은 경우.
        """
        if not cmds.objExists(joint ):
            raise ValueError(u"> fkManager.{} : {} 는 존재하지않습니다." .format(methodName,joint))
        if not cmds.objectType(joint) == "joint":
            raise ValueError(u"> fkManager.{} : {} 는 joint 타입이 아닙니다." .format(methodName,joint))
        if checkRegistered and joint not in self.workPlan:
            raise ValueError(u"> fkManager.{} : {} 는 workJoints 변수에 등록되지않았습니다. defineJoint메서드를 통해 먼저 정의하십시오.".format(methodName , joint))

    def _existObjectRaise(self , item,  methodName , checkExist = True , checkStr = True):
        """입력값의 문자열 여부와 Maya 객체 존재 여부를 선택적으로 검증한다.

        Args:
            item (object): 검사할 노드 이름, Plug 또는 일반 문자열.
            methodName (str): 오류 메시지에 표시할 호출 메서드 이름.
            checkExist (bool): True이면 ``cmds.objExists`` 검사를 수행한다.
            checkStr (bool): True이면 문자열 자료형인지 확인한다.

        Raises:
            ValueError: 활성화된 검사 조건을 만족하지 못한 경우.
        """

        if checkStr:
            if not isinstance(item, self.string_type):
                raise ValueError(u"> fkManager.{} : {} 는 문자열 이어야합니다.."  .format(methodName,item))
        if checkExist:
            if not cmds.objExists(item ):
                raise ValueError(u"> fkManager.{} : {} 는 존재하지않습니다." .format(methodName,item))
        