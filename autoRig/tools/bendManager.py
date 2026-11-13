
# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import maya.api.OpenMaya as om
import maya.cmds as cmds
import os,sys , pprint

class bendManager():
    """Bend 리그용 Stretch와 Volume 네트워크를 계획하고 생성한다.

    일반적인 사용 순서는 커브와 Joint 등록, 관절별 축/길이/노드 계획 설정,
    전역 Scale과 사용자 속성 등록, ``check_data`` 검증, ``build`` 실행이다.
    클래스는 계획 데이터를 먼저 수집한 뒤 Maya DG 노드를 한 번에 생성하며,
    등록된 Joint 순서를 사용해 인접한 커브 지점 사이의 거리를 계산한다.
    """
    def __init__(self):
        """작업 계획에 사용할 기본 데이터 구조를 초기화한다.

        관절별 축, 길이, POCI, Stretch 및 Volume 노드 이름을 저장할
        ``workPlan``과 관절 등록 순서를 보존하는 ``workJoints``를 만든다.
        이 단계에서는 Maya 노드를 생성하거나 씬을 변경하지 않는다.
        """
        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str

        self.axis = ["X" , "Y" , "Z"]
        self.data = {}
        self.workPlan = {
            "joints" : {},
            "curve" : None,
            "scaleDefault" : None,
            "ikhandleData" : None , 
            
            "attrTarget" : None,
            "stretchSwitchAttr" : {
                "object" : None,
                "attrName" : None,
                "min" : None,
                "max" :  None,
                "nodeName" : None
                
            },
            "volumeSwitchAttr" : {
                "object" : None,
                "attrName" : None,
                "min" : None,
                "max" :  None,
                "nodeName" : None
                
            },
            "volumeOffsetAttr" : {
                "object" : None,
                "attrName" : None,
                "min" : None,
                "max" :  None
        
            },
        }
        self.detailPlan = {
            "primaryAxis" : None,
            "otherAxis" : [],
            "defaultLength" : None,
            "minusValue" : None,
            "distanceNode" : None,
            "scalingNode" : None,
            "ratioNode" : None,
            "pointOnCurveinfo" : None,
            "parameter" : None,
            "stretchSwitchNode" : None,
            "stretchOutputNode" : None,
            "volumeSwitchNode" : None,
            "volumeDivideNode" : None,
            "volumePowerNode" : None,
            "volumeOutputNode" : None
        }
        self.detail_ik_Plan = {
            "ik_name" : None,
            "ik_type" : None,
            "start_joint" : None,
            "end_joint" : None , 
            "twist_enable" : False,
            "world_upType" : None,
            "forward_axis" : None,
            "upAxis" : None,
            "up_vector1" : None,
            "up_vector2" : None,
            "world_upObject1" : None,
            "world_upObject2" : None
            #"efc_data" : None


        }


        self.workJoints = []
        self.curve = None
        self.scaleDefault = None

    def defineCurve(self , curve):
        """Bend 계산에 사용할 NURBS 커브를 등록한다.

        Args:
            curve (str): NURBS curve Transform 또는 Shape 노드 이름.

        Returns:
            str: 확인된 NURBS curve Shape 노드 이름.

        Raises:
            ValueError: 대상이 없거나 NURBS curve Shape을 찾을 수 없을 때.

        등록된 Shape은 POCI 생성과 최근접 파라미터 계산에 사용된다.
        """
        if self._defineShape(curve) is None:
            raise ValueError(u"> bendManager.defineCurve : {} 는 존재하지 않거나 curve가 아닙니다.")
        shape = self._defineShape(curve)
        self.workPlan["curve"] = shape

        return shape
        

    def defineJoint(self , joint):
        """Bend 작업 대상 Joint를 순서대로 등록한다.

        Args:
            joint (str): 씬에 존재하는 Joint 노드 이름.

        Returns:
            list: 현재까지 등록된 Joint의 복사본. 등록 순서가 유지된다.

        같은 Joint를 다시 전달해도 중복으로 추가하지 않는다. 이 순서는
        인접한 POCI 사이의 Distance 노드를 만들 때 체인 순서로 사용된다.
        """
        self._jointRaise(joint , "defineJoint" ,False)
        self.workPlan["joints"].update({joint : self.detailPlan.copy()})

        if joint not in self.workJoints:
            self.workJoints.append(joint)

        return list(self.workJoints)

    def setIkHandle(self , names , start_joint , end_joint ,  type = None):
        """IK Handle 생성에 필요한 이름, Joint 체인과 Solver를 등록한다.

        Args:
            names (str): build 단계에서 생성할 IK Handle 이름.
            start_joint (str): IK 체인의 시작 Joint.
            end_joint (str): 시작 Joint의 하위에 있는 종료 Joint.
            type (str, optional): ikRPsolver, ikSCsolver 또는 ikSplineSolver.
                생략하거나 지원하지 않는 값이면 ikSplineSolver를 사용한다.

        시작과 종료 Joint는 ``defineJoint``로 먼저 등록되어 있어야 하며,
        검증된 설정은 ``workPlan['ikhandleData']``에 저장된다.
        """
        methodName = "setIkHandle"
        self._existObjectRaise(names , methodName , False , True)
        self._jointRaise(start_joint , methodName , True )
        self._jointRaise(end_joint , methodName , True )
        if type:
            self._existObjectRaise(type , methodName, False , True)

        start_long = cmds.ls(start_joint,long=True)[0]
        end_long = cmds.ls( end_joint, long=True)[0]

        descendants = cmds.listRelatives(start_long, allDescendents=True, type="joint", fullPath=True) or []

        if end_long not in descendants:
            raise ValueError(u"> bendManager.{} : {}는 {}의 하위 조인트가 아닙니다.".format(methodName,end_joint,start_joint))
        
        ikType = [ "ikRPsolver", "ikSCsolver" , "ikSplineSolver"]
        check_type = True if type in ikType else False
        if check_type is False:
            type = "ikSplineSolver"

        data = self.detail_ik_Plan.copy()
        data["ik_name"] = names
        data["ik_type"] = type
        data["start_joint"] = start_joint
        data["end_joint"] = end_joint


        self.workPlan["ikhandleData"] = data


    def setIkHandle_twistAxis(self , forward_axis , upAxis , world_type , enable = True ):
        """Spline IK의 Advanced Twist 축과 World Up 방식을 등록한다.

        Args:
            forward_axis (str or int): IK 체인의 진행 축. 문자열 별칭 또는 0~5.
            upAxis (str or int): IK Handle의 Up 축. 문자열 별칭 또는 0~8.
            world_type (str or int): World Up 방식의 이름 또는 0~7.
            enable (bool): Advanced Twist 사용 여부.

        ``setIkHandle``을 먼저 실행해야 하며, Maya IK Handle 속성에 사용할
        enum 번호로 변환한 뒤 ``workPlan['ikhandleData']``에 저장한다.
        """
        methodName = "setIkHandle_twistAxis"
        ik_data = self.workPlan.get("ikhandleData")


        if not ik_data or not ik_data.get("ik_name"):
            raise ValueError(u"> bendManager.{} : 작업계획에 ikhandleData 지정되어있지않습니다. setIkHandle 메서드를 먼저 실행해주십시오" .format(methodName))

        forward_axisTypes = {
            0 : ("positiveX" , "PositiveX" , "+X", "X" , "+x" , "x"),
            1 : ("negativeX" , "NegativeX" , "-X" , "-x"),
            2 : ("positiveY" , "PositiveY" , "Y" , "+Y" , "y" , "+y"),
            3 : ("negativeY" , "NegativeY" , "-Y" , "-y"),
            4 : ("positiveZ" , "PositiveZ" , "+Z" , "Z" , "+z" , "z"),
            5 : ("negativeZ" , "NegativeZ" , "-Z" , "-z")
        }
        
        up_axisTypes = {
            0 : ("positiveY" , "PositiveY"),
            1 : ("negativeY" , "NegativeY"),
            2 : ("closestY" , "ClosestY"),
            3 : ("positiveZ" , "PositiveZ"),
            4 : ("negativeZ" , "NegativeZ"),
            5 : ("closestZ" , "ClosestZ"),
            6 : ("positiveX" , "PositiveX"),
            7 : ("negativeX" , "NegativeX"),
            8 : ("closestX" , "ClosestX")
        } 
        world_types = {
            0 : "Scene Up",
            1 : "Object Up",
            2 : "Object Up (Start/End)",
            3 : "Object Rotation Up",
            4 : "Object Rotation Up (Start/End)",
            5 : "Vector",
            6 : "Vector (Start/End)",
            7 : "Relative"
        }

        setForwardAxis = None
        setUpAxis = None
        setWorldAxis = None

        if not isinstance(enable , bool):
            raise ValueError(u"> bendManager.{} : enable 입력에는 True , False 인 bool 자료형 이어야합니다.".format(methodName))

        if not isinstance(forward_axis , (self.string_type , int)):
            raise ValueError (u"> bendManager.{} : forward_axis 입력에는 int , str 타입만 가능합니다. \n ex) {}" .format(methodName ,pprint.pformat(forward_axisTypes , width= 80)) )
        if not isinstance(upAxis , (self.string_type , int )):
            raise ValueError (u"> bendManager.{} : upAxis 입력에는 int , str 타입만 가능합니다. \n ex) {}" .format(methodName ,pprint.pformat(up_axisTypes , width= 80)) )
        if not isinstance( world_type , (self.string_type , int)):
            raise ValueError (u"> bendManager.{} : world_type 입력에는 int , str 타입만 가능합니다. \n ex) {}" .format(methodName  ,pprint.pformat(world_types , width= 80)) )

        if isinstance(forward_axis , bool):
            raise ValueError(u"> bendManager.{} : forward_axis 는 bool 자료형을 사용할수 없습니다.".format(methodName))
        if isinstance(upAxis , bool):
            raise ValueError(u"> bendManager.{} : upAxis 는 bool 자료형을 사용할수 없습니다.".format(methodName))
        if isinstance(world_type , bool):
            raise ValueError(u"> bendManager.{} : world_type 는 bool 자료형을 사용할수 없습니다.".format(methodName))

        if isinstance(forward_axis , self.string_type ):
            for num , data in forward_axisTypes.items():
                if forward_axis  in data:
                    setForwardAxis = num
                    break
            if setForwardAxis is None:
                raise ValueError(u"> bendManager.{} : 유효하지 않은 forward_axis 입니다. {}" .format(methodName , forward_axis))
        elif isinstance(forward_axis , int ):
            if forward_axis not in forward_axisTypes:
                raise ValueError(u"> bendManager.{} : forward_axis 정수 범위는 0~5입니다 {}" .format(methodName , forward_axis))
            setForwardAxis = forward_axis


        if isinstance(upAxis , self.string_type ):
            for num , data in up_axisTypes.items():
                if upAxis in data:
                    setUpAxis = num
                    break
            if setUpAxis is None:
                raise ValueError(u"> bendManager.{} : 유효하지 않은 upAxis 입니다. {}" .format(methodName , upAxis))
            
        elif isinstance(upAxis , int):
            if upAxis not in  up_axisTypes:
                raise ValueError(u"> bendManager.{} : upAxis 정수 범위는 0~8입니다 {}" .format(methodName , upAxis))
            setUpAxis = upAxis
        
        if isinstance(world_type , self.string_type ):
            for num , data in world_types.items():
                if world_type ==  data:
                    setWorldAxis = num
                    break
            if setWorldAxis is None:
                raise ValueError(u"> bendManager.{} : 유효하지 않은 world_type 입니다. {}" .format(methodName , world_type))
            
        elif isinstance(world_type  , int):
            if world_type not in world_types:
                raise ValueError(u"> bendManager.{} : world_type 정수 범위는 0~7입니다 {}" .format(methodName , world_type))
            setWorldAxis = world_type
            

        data = {
            "twist_enable" : enable,
            "world_upType" : setWorldAxis,
            "forward_axis" : setForwardAxis,
            "upAxis" : setUpAxis
        }
        self.workPlan["ikhandleData"].update(data)




    def setIkHandle_twistVector(self , upVector1 , upVector2 , world_upObject1 = None , world_upObject2 = None):
        """Advanced Twist의 시작·종료 Up Vector와 World Up 객체를 등록한다.

        Args:
            upVector1 (list or tuple): 시작 지점의 3개 축 Up Vector.
            upVector2 (list or tuple): 종료 지점의 3개 축 Up Vector.
            world_upObject1 (str, optional): 시작 World Up 기준 객체.
            world_upObject2 (str, optional): 종료 World Up 기준 객체.

        World Up 타입 1~4는 첫 번째 객체가 필요하고, 타입 2와 4는 두 번째
        객체도 필요하다. 객체를 사용하지 않는 타입에서는 생략할 수 있다.
        """
        methodName = "setIkHandle_twistVector"

        ik_data = self.workPlan.get("ikhandleData")
        if not ik_data or not ik_data.get("ik_name"):
            raise ValueError(u"> bendManager.{} : setIkHandle 메서드를 먼저 실행해주십시오.".format(methodName))

        world_upType = ik_data.get("world_upType")
        if world_upType is None:
            raise ValueError(u"> bendManager.{} : setIkHandle_twistAxis 메서드를 먼저 실행해주십시오.".format(methodName))

        self._validate_vector(upVector1 ,methodName , "upVector1" )
        self._validate_vector(upVector2 , methodName , "upVector2")

        if world_upType in (1 , 2 , 3 , 4):
            self._existObjectRaise(world_upObject1 ,methodName , True , True )
        if world_upType in (2 , 4):
            self._existObjectRaise(world_upObject2 ,methodName , True , True )

        if isinstance(upVector1 ,list):
            upVector1 = tuple(upVector1)
        if isinstance(upVector2 , list):
            upVector2 = tuple(upVector2)

        data = {
            "up_vector1" : upVector1,
            "up_vector2" : upVector2,
            "world_upObject1" : world_upObject1,
            "world_upObject2" : world_upObject2,
        }
        self.workPlan["ikhandleData"].update(data)




    
    def setStretchAttr(self , item , stretchAttr , nodeName , min = 0 , max = 10):
        """Stretch On/Off 제어 속성과 setRange 노드 계획을 등록한다.

        Args:
            item (str): 사용자 속성을 추가할 Maya 노드.
            stretchAttr (str): 생성하거나 갱신할 double 속성 이름.
            nodeName (str): Stretch 값을 0~1로 변환할 setRange 노드 이름.
            min (float): 사용자 속성의 최솟값.
            max (float): 사용자 속성의 최댓값.

        속성은 즉시 Maya 노드에 추가되고, 노드 이름과 범위는 build 단계에서
        사용할 ``workPlan['stretchSwitchAttr']``에 저장된다.
        """
        self._existObjectRaise(nodeName ,"setStretchAttr" , False , True )
        self._setCustomAttr(item ,stretchAttr ,"setStretchAttr" ,min , max , dictPaths = "stretchSwitchAttr" )
        
        self.workPlan["stretchSwitchAttr"]["nodeName"] = nodeName

    def setVolumeAttr(self , item , volumeAttr, nodeName , min =0 , max = 10):
        """Volume On/Off 제어 속성과 setRange 노드 계획을 등록한다.

        Args:
            item (str): 사용자 속성을 추가할 Maya 노드.
            volumeAttr (str): 생성하거나 갱신할 double 속성 이름.
            nodeName (str): Volume 값을 0~1로 변환할 setRange 노드 이름.
            min (float): 사용자 속성의 최솟값.
            max (float): 사용자 속성의 최댓값.

        생성된 정규화 값은 각 관절의 Volume blendColors.blender에 연결된다.
        """
        self._existObjectRaise(nodeName ,"setVolumeAttr" , False , True )
        self._setCustomAttr(item ,volumeAttr , "setStretchAttr",min , max , dictPaths = "volumeSwitchAttr" )

        self.workPlan["volumeSwitchAttr"]["nodeName"] = nodeName

    def setVolumeOffsetAttr(self , item , volumeOffsetAttr ):
        """계산된 Volume 값에 더할 사용자 Offset 속성을 등록한다.

        Args:
            item (str): Offset 속성을 추가할 Maya 노드.
            volumeOffsetAttr (str): 생성하거나 갱신할 double 속성 이름.

        이 속성에는 최소/최대 제한을 두지 않으며, build 단계에서 최종
        addDoubleLinear.input2에 연결된다.
        """
        self._setCustomAttr(item ,volumeOffsetAttr, "setVolumeOffsetAttr"  , None , None , dictPaths = "volumeOffsetAttr" )



    def setJoint_axisPlan(self , joint , primaryAxis , otherAxis = None ):
        """등록된 Joint의 Primary 축과 Volume 적용 축을 지정한다.

        Args:
            joint (str): ``defineJoint``로 먼저 등록한 Joint.
            primaryAxis (str): 길이와 Stretch를 적용할 축. X, Y, Z 중 하나.
            otherAxis (list or tuple, optional): Volume Scale을 적용할 축 목록.
                생략하면 Primary 축을 제외한 두 축을 자동으로 사용한다.

        중복된 보조 축은 제거되며, Primary 축을 보조 축으로 지정할 수 없다.
        아직 관절 계획이 없으면 ``detailPlan``을 복사해 새 계획을 만든다.
        """
        self._jointRaise(joint , "setJoint_axisPlan")

        #for x in [primaryAxis , otherAxis]:
        self._existObjectRaise( primaryAxis ,"setJoint_axisPlan" , False , True )
        if not primaryAxis in self.axis:
            raise ValueError (u"> bendManager.setJoint_axisPlan : {} 는 문자열 XYZ이 아닙니다." .format( primaryAxis))

        exceptAxis = [x for x in self.axis if not x == primaryAxis]
        set_otherAxis = []

        if otherAxis is None:
            set_otherAxis = list(exceptAxis)
        else:
            if not isinstance(otherAxis, (list, tuple)):
                raise ValueError(
                    u"> bendManager.setJoint_axisPlan : {} 는 list, tuple 이어야합니다.".format(otherAxis)
                )

            set_otherAxis = []

            for x in otherAxis:
                if not isinstance(x, self.string_type) or x not in exceptAxis:
                    raise ValueError(
                        u"> bendManager.setJoint_axisPlan : {} 는 유효한 Other Axis가 아닙니다.".format(x)
                    )
                if x not in set_otherAxis:
                    set_otherAxis.append(x)

    
        detailPlan = {
            "primaryAxis" : primaryAxis,
            "otherAxis" : set_otherAxis,
        }
        isJointData = self.workPlan["joints"].get( joint )
        if isJointData:
            self.workPlan["joints"][joint].update(detailPlan )
        else:
            copyData = self.detailPlan.copy()
            copyData.update(detailPlan)

            self.workPlan["joints"][joint] = copyData


    def setJoint_lengthPlan(self , joint ,  roundRange = 5):
        """Joint의 현재 Translate를 기본 길이와 방향 부호로 저장한다.

        Args:
            joint (str): 축 계획이 설정된 등록 Joint.
            roundRange (int): 기본 길이를 반올림할 소수 자릿수.

        Primary 축의 Translate 절댓값은 ``defaultLength``에, 원래 방향은
        1 또는 -1 값인 ``minusValue``에 저장한다. 씬의 Transform은 바꾸지 않는다.
        """
        self._jointRaise(joint , "setJoint_lengthPlan")
        jointPlan = self.workPlan["joints"].get(joint)


        if jointPlan is None:
            raise ValueError(u"> bendManager.setJoint_lengthPlan : {} 는 작업 계획이 없습니다. setJointAxisPlan 메서드를 먼저 실행하십시오.".format(joint))

        isAxis = jointPlan.get("primaryAxis")

        if isAxis is None:
            raise ValueError( u"> bendManager.setJoint_lengthPlan : {} 는 primaryAxis가 지정되지않았습니다.".format(joint))
        getValue = cmds.getAttr(joint + ".translate{}" .format( isAxis))
        getMinus = self._getMinusAxis( getValue)

        self.workPlan["joints"][joint]["defaultLength"] = round(abs(getValue), roundRange)
        self.workPlan["joints"][joint]["minusValue"] = getMinus


    def setJoint_pointOnCurveinfoPlan(self , joint , nodeName ):
        """Joint의 정규화 커브 파라미터와 POCI 노드 이름을 계획한다.

        Args:
            joint (str): 축 계획이 설정된 등록 Joint.
            nodeName (str): build 단계에서 만들 pointOnCurveInfo 노드 이름.

        Joint의 월드 위치에서 커브의 최근접 지점을 구하고 파라미터를 0~1로
        정규화하여 관절 계획에 저장한다. 커브는 ``defineCurve``로 먼저 등록한다.
        """
        methodName = "setJoint_pointOnCurveinfoPlan"
        self._jointRaise(joint , methodName)
        self._existObjectRaise(nodeName , methodName , False , True)
        jointPlan = self.workPlan["joints"].get(joint)
        isCurve = self.workPlan.get("curve")

        
        
        if jointPlan is None:
            raise ValueError(u"> bendManager.{} : {} 는 작업 계획이 없습니다. setJointAxisPlan 메서드를 먼저 실행하십시오.".format(methodName , joint))
        if not isCurve :
            raise ValueError(u"> bendManger.{} : 작업계획에 curve 데이터가 없습니다. defineCurve 메서드를 먼저 실행하십시오." .format(methodName) )
        if not cmds.objExists(isCurve):
            raise ValueError(u"> bendManger.{} : curve {}가 씬안에 없습니다." .format(methodName , isCurve))

        parameter = self._getParam(joint ,isCurve , True )
        self._inputDictValue(self.workPlan , parameter , ["joints" , joint ,"parameter"])
        self._inputDictValue(self.workPlan , nodeName , ["joints" , joint , "pointOnCurveinfo"])





    def setJoint_ratioPlan(self , joint , scalingName , ratioName , outPutName ,distanceName  = None , switchName = None):
        """Joint의 Stretch Ratio 계산에 필요한 노드 이름을 등록한다.

        Args:
            joint (str): 작업 계획이 존재하는 등록 Joint.
            scalingName (str): 기본 길이와 전역 Scale을 곱할 multiplyDivide 이름.
            ratioName (str): 현재 거리/기본 거리 비율을 구할 multiplyDivide 이름.
            outPutName (str): Ratio를 Joint Translate로 변환할 출력 노드 이름.
            distanceName (str, optional): 이전 POCI와 현재 POCI 사이의 거리 노드 이름.
            switchName (str, optional): Stretch On/Off용 blendColors 노드 이름.

        Returns:
            dict: 갱신된 해당 Joint의 작업 계획.
        """
        self._jointRaise(joint , "setJoint_ratioPlan")
        jointPlan = self.workPlan["joints"].get(joint)

        if jointPlan is None:
            raise ValueError(u"> bendManager.setJoint_ratioPlan : {} 는 작업 계획이 없습니다. setJointAxisPlan 메서드를 먼저 실행하십시오.".format(joint))
        
        task = [("distanceNode" ,distanceName ),
                ("scalingNode" ,scalingName ),
                ("ratioNode" ,ratioName ),
                ("stretchOutputNode" , outPutName),
                ("stretchSwitchNode" , switchName)
                ]

        for _ , x in  task:
            if x is None:
                continue
            self._existObjectRaise(x , "setJoint_ratioPlan" , False , True)

        for path , valueName in  task:
            paths = ["joints" , joint , path]

            self._inputDictValue(self.workPlan ,valueName , paths )

        
        return jointPlan

    def setJoint_volumePlan(self ,joint , divideName , powerName , outPutName , switchName = None  ):
        """Joint의 Volume 보정 네트워크에 필요한 노드 이름을 등록한다.

        Args:
            joint (str): 작업 계획이 존재하는 등록 Joint.
            divideName (str): Stretch Ratio의 역수를 구할 multiplyDivide 이름.
            powerName (str): 역수의 제곱근을 구할 multiplyDivide 이름.
            outPutName (str): Offset을 합산할 addDoubleLinear 이름.
            switchName (str, optional): Volume On/Off용 blendColors 노드 이름.

        Returns:
            dict: 갱신된 해당 Joint의 작업 계획.

        ``switchName``을 생략하면 Volume 계산값을 항상 Joint Scale에 적용한다.
        """

        methodName = "setJoint_volumePlan"
        self._jointRaise(joint , methodName)
        jointPlan = self.workPlan["joints"].get(joint)

        if jointPlan is None:
            raise ValueError(u"> bendManager.{} : {} 는 작업 계획이 없습니다. setJointAxisPlan 메서드를 먼저 실행하십시오.".format(methodName, joint))
        task = [("volumeDivideNode",divideName ),
                ("volumePowerNode" , powerName ),
                ("volumeOutputNode" ,outPutName ),
                ("volumeSwitchNode", switchName)
                ]
        
        for _ , x in  task:
            if x is None:
                continue
            self._existObjectRaise(x , methodName , False , True)


        for path , valueName in  task:
            paths = ["joints" , joint , path]

            self._inputDictValue(self.workPlan ,valueName , paths )

        return jointPlan
        

    def check_data(self):
        """build 전에 필수 작업 계획과 Maya 객체 상태를 검증한다.

        커브, 전역 Scale Plug, Joint, 사용자 속성 Plug와 관절별 축/길이/POCI
        데이터를 확인한다. 검증 실패 시 어떤 관절 또는 데이터가 잘못되었는지
        설명하는 ``ValueError``를 발생시킨다. Maya 노드는 생성하지 않는다.
        """
        method_name = "check_data"
        isCurve = self.workPlan.get("curve")
        isScaleDefault = self.workPlan.get("scaleDefault")
        isJoints = self.workPlan.get("joints")


        isAttrObject = self.workPlan.get("attrTarget")
        #__
        isStretchAttr = self.workPlan["stretchSwitchAttr"].get("attrName")
        isVolumeAttr = self.workPlan["volumeSwitchAttr"].get("attrName")
        isVolumeOffsetAttr = self.workPlan["volumeOffsetAttr"].get("attrName")

        stretchObject = self.workPlan["stretchSwitchAttr"].get("object")
        volumeObject = self.workPlan["volumeSwitchAttr"].get("object") 
        volumeOffsetObject = self.workPlan["volumeOffsetAttr"].get("object")    

        stretch_plug = "{}.{}" .format(
            stretchObject,
            isStretchAttr
        )

        volume_plug = "{}.{}" .format(
            volumeObject,
            isVolumeAttr
        )
        volumeOffset_plug = "{}.{}".format(
            volumeOffsetObject,
            isVolumeOffsetAttr
        )



        #__check

        if not isCurve:
            raise ValueError("> bend.Manager.{} : 작업계획에 curve가 지정되지않습니다." .format(method_name) )
        if not isScaleDefault:
            raise ValueError("> bend.Manager.{} : 작업계획에 scaleDefault가 지정되지않습니다." .format(method_name) )
        if not isJoints:
            raise ValueError("> bend.Manager.{} : 작업계획을 할 joint 데이터가 없습니다." .format(method_name) )

        if not cmds.objExists(isCurve):
            raise ValueError("> bend.Manager.{} : 작업계획에 curve가 씬안에 없습니다." .format(method_name) )
        if not cmds.objExists(isScaleDefault):
            raise ValueError("> bend.Manager.{} : 작업계획에 scaleDefault가 씬안에 없습니다." .format(method_name) )
        for x in isJoints.keys():
            self._jointRaise(x , method_name , False )

        if (stretchObject and isStretchAttr and not cmds.objExists(stretch_plug)):
            raise ValueError("> bend.Manager.{} : 씬안에 {} 가 없습니다." .format(method_name , stretch_plug) )
        if (volumeObject and isVolumeAttr and not cmds.objExists(volume_plug)):
            raise ValueError("> bend.Manager.{} : 씬안에 {} 가 없습니다." .format(method_name , volume_plug) )
        if (volumeOffsetObject and isVolumeOffsetAttr and not cmds.objExists(volumeOffset_plug)):
            raise ValueError("> bend.Manager.{} : 씬안에 {} 가 없습니다." .format(method_name , volumeOffset_plug ) )

        for workJnt , jointData in isJoints.items():
            task = [
                ("primaryAxis" , jointData.get("primaryAxis")),
                ("otherAxis" , jointData.get("otherAxis")),
                ("defaultLength" , jointData.get("defaultLength")),
                ("minusValue" , jointData.get("minusValue")),
                ("pointOnCurveinfo" , jointData.get("pointOnCurveinfo")),
                ("parameter", jointData.get("parameter"))
            ]
            for jointKeyName , value in task:
                
                if jointKeyName in ("parameter", "defaultLength", "minusValue"):
                    isInvalid = not isinstance(value, (int, float))
                else:
                    isInvalid = not value

                if isInvalid:
                    raise ValueError(
                        u"> bendManager.{method} : {joint}의 "
                        u"{key} 값이 유효하지 않습니다. value={value}".format(
                            method=method_name,
                            joint=workJnt,
                            key=jointKeyName,
                            value=value
                        )
                    )

    def build(self):
        """등록된 계획을 바탕으로 Stretch와 Volume DG 네트워크를 생성한다.

        처리 순서:
            1. Stretch/Volume 사용자 속성을 0~1 범위로 변환한다.
            2. 등록 순서대로 pointOnCurveInfo와 Distance 노드를 생성한다.
            3. 현재 거리와 기본 길이로 Stretch Ratio를 계산한다.
            4. Ratio를 Primary 축 Translate에 연결한다.
            5. 선택적으로 Volume 보정과 Offset을 보조 Scale 축에 연결한다.

        이 메서드는 Maya 씬에 Dependency 노드를 생성하고 기존 Joint 속성에
        강제 연결한다. 자동 롤백을 제공하지 않으므로 호출 전에 ``check_data``로
        계획을 검증하는 것이 권장된다.

        Returns:
            None
        """
        method_name = "build"
        isCurve = self.workPlan.get("curve")
        isScaleDefault = self.workPlan.get("scaleDefault")
        isJoints = self.workPlan.get("joints")


        isAttrObject = self.workPlan.get("attrTarget")
        #__
        isStretchAttr = self.workPlan["stretchSwitchAttr"].get("attrName")
        isStretchAttr_object = self.workPlan["stretchSwitchAttr"].get("object")

        isVolumeAttr = self.workPlan["volumeSwitchAttr"].get("attrName")
        isVolumeAttr_object = self.workPlan["volumeSwitchAttr"].get("object")

        isVolumeOffsetAttr = self.workPlan["volumeOffsetAttr"].get("attrName")
        isVolumeOffsetAttr_object = self.workPlan["volumeOffsetAttr"].get("object")

        isScaleDefault = self.workPlan.get("scaleDefault")


        isStretch_all_elements = False
        isVolume_all_elements = False
        stretch_setRange = None
        volume_setRange = None
        isStretchNode_name = None
        isStretchMin = None
        isStretchMax = None
        isVolumeNode_name = None
        isVolumeMin = None
        isVolumeMax = None

        if isStretchAttr_object  and isStretchAttr:
            isStretchNode_name = self.workPlan["stretchSwitchAttr"].get("nodeName")
            isStretchMin = self.workPlan["stretchSwitchAttr"].get("min")
            isStretchMax = self.workPlan["stretchSwitchAttr"].get("max")
            isStretch_all_elements =  all([
                isStretchNode_name is not None,
                isStretchMin is not None,
                isStretchMax is not None
            ])

        if isVolumeAttr_object  and isVolumeAttr:
            isVolumeNode_name = self.workPlan["volumeSwitchAttr"].get("nodeName")
            isVolumeMin = self.workPlan["volumeSwitchAttr"].get("min")
            isVolumeMax = self.workPlan["volumeSwitchAttr"].get("max")
            isVolume_all_elements = all([
                isVolumeNode_name is not None ,
                isVolumeMin  is not None, 
                isVolumeMax is not None 
            ])

        if isStretch_all_elements:
            stretch_setRange , _ = self._createNode(
                names = isStretchNode_name ,
                nodeType = "setRange" ,
                methodName = method_name ,
                setValueDict = {
                    "minX" : {"value" : 0},
                    "maxX" : {"value" : 1},
                    "oldMinX" : {"value" : isStretchMin},
                    "oldMaxX" : {"value" : isStretchMax}
                    },
                cnt_sourceDict = {
                    "{}.{}".format(isStretchAttr_object, isStretchAttr) : "valueX"
                }
            )
        if isVolume_all_elements:
            volume_setRange , _ = self._createNode(
                names = isVolumeNode_name ,
                nodeType = "setRange" ,
                methodName = method_name ,
                setValueDict = {
                    "minX" : {"value" : 0},
                    "maxX" : {"value" : 1},
                    "oldMinX" : {"value" : isVolumeMin},
                    "oldMaxX" : {"value" : isVolumeMax}
                    },
                cnt_sourceDict = {
                    "{}.{}".format(isVolumeAttr_object, isVolumeAttr) : "valueX"
                }
            )
        
        old_pocif = None
        orderedJoints = list(self.workJoints)
        for workJnt in orderedJoints:
            jointData = isJoints.get(workJnt)
            if jointData is None:
                raise ValueError(
                    u"> bendManager.build : {}의 작업 계획이 없습니다.".format(
                        workJnt
                    )
                )

            pocifName = jointData.get("pointOnCurveinfo")
            parameter_data = jointData.get("parameter")
            distance_name = jointData.get("distanceNode")

            pocif = self._createPocif(
                names=pocifName,
                targetObject=workJnt,
                curveObject=isCurve,
                parameter=parameter_data,
                TurnOnPercentage=True
            )

            if old_pocif and distance_name:
                self._createDistance(
                    names=distance_name,
                    startObject_n_attr="{}.position".format(old_pocif),
                    endObject_n_attr="{}.position".format(pocif)
                )

            old_pocif = pocif

        for workJnt in orderedJoints:
            jointData = isJoints.get(workJnt)

            if jointData is None:
                raise ValueError(
                    u"> bendManager.build : {}의 작업 계획이 없습니다.".format(
                        workJnt
                    )
                )
            isScalingNode = jointData.get("scalingNode")
            isRatioNode = jointData.get("ratioNode")
            
            isDistance = jointData.get("distanceNode")
            isStretchBlend = jointData.get("stretchSwitchNode")
            isOutputNode = jointData.get("stretchOutputNode")
            isVolumeBlend = jointData.get("volumeSwitchNode")
            isVolumeDivideNode = jointData.get("volumeDivideNode")
            isVolumePowerNode = jointData.get("volumePowerNode")
            isVolumeOutputNode = jointData.get("volumeOutputNode")

            jointLength = jointData.get("defaultLength")
            jointLengthMinus = jointData.get("minusValue")
            primaryAxis = jointData.get("primaryAxis")
            otherAxis = jointData.get("otherAxis")


            scalingNode = None
            ratioNode = None
            stretchBlendNode = None 
            outputNode = None
            volumeBlendNode= None
            volumeDivideNode = None
            volumePowerNode = None
            volumeOutputNode = None

            if not isDistance:
                continue
            
            if isScalingNode and isScaleDefault:
                scalingNode , _ = self._createNode(
                        names = isScalingNode,
                        nodeType = "multiplyDivide",
                        methodName = method_name ,
                        setValueDict = {
                            "input1X" : {"value" : jointLength },
                            "operation" : {"value" : 1}
                        },
                        cnt_sourceDict = {
                            isScaleDefault : "input2X"
                        }
                    )
            if isRatioNode and scalingNode:
                ratioNode , _ = self._createNode(
                        names = isRatioNode,
                        nodeType = "multiplyDivide",
                        methodName = method_name ,
                        setValueDict = { "operation" : {"value" : 2}},
                        cnt_sourceDict= { 
                            "{}.distance" .format(jointData.get("distanceNode")) :  "input1X",
                            "{}.outputX" .format(scalingNode) : "input2X"
                            }
                )
            if isStretchBlend and ratioNode:
                stretch_cnt_data = {
                }
                if stretch_setRange:
                    add_data = { "{}.outValueX" .format(stretch_setRange) : "blender"}
                    stretch_cnt_data.update(add_data)
                ratio_cnt_data = {"{}.outputX" .format(ratioNode) : "color1R"  }
                stretch_cnt_data.update(ratio_cnt_data)

                stretchBlendNode , _ = self._createNode(
                    names =  isStretchBlend,
                    nodeType = "blendColors",
                    methodName = method_name ,
                    setValueDict = { "color2R" : {"value" : 1}  },
                    cnt_sourceDict = stretch_cnt_data
                )
            if isOutputNode:
                output_cnt_data = {}
                if stretchBlendNode:
                    output_cnt_data.update({
                        "{}.outputR" .format(stretchBlendNode) : "input1"
                    })
                else:
                    output_cnt_data.update({
                        "{}.outputX" .format(ratioNode) : "input1"
                    })
                outputNode , _ = self._createNode(
                    names =isOutputNode,
                    nodeType = "multDoubleLinear",
                    methodName = method_name ,
                    setValueDict = { "input2" : {"value" : jointLength * jointLengthMinus}},
                    cnt_sourceDict = output_cnt_data,
                    cut_destinationDict = { "output" :workJnt + ".translate{}" .format(primaryAxis)}
                )

            if (
                    isVolumeDivideNode
                    and isVolumePowerNode
                    and isVolumeOutputNode
                    and ratioNode
                ):
                volumeDivideNode, _ = self._createNode(
                    names=isVolumeDivideNode,
                    nodeType="multiplyDivide",
                    methodName=method_name,
                    setValueDict={
                        "input1X": {"value": 1},
                        "operation": {"value": 2}
                    },
                    cnt_sourceDict={
                        "{}.outputX".format(ratioNode): "input2X"
                    }
                )
                volumePowerNode, _ = self._createNode(
                    names=isVolumePowerNode,
                    nodeType="multiplyDivide",
                    methodName=method_name,
                    setValueDict={
                        "input2X": {"value": 0.5},
                        "operation": {"value": 3}
                    },
                    cnt_sourceDict={
                        "{}.outputX".format(
                            volumeDivideNode
                        ): "input1X"
                    }
                )
                volumeSource = "{}.outputX".format(volumePowerNode)
                if isVolumeBlend:
                    volume_cnt_data = {volumeSource: "color1R"}

                    volume_set_data = {"color2R": {"value": 1}}
                    if volume_setRange:
                        volume_cnt_data["{}.outValueX".format( volume_setRange)] = "blender"
                    else:
                        volume_set_data["blender"] = {"value": 1}

                    volumeBlendNode, _ = self._createNode(
                        names=isVolumeBlend,
                        nodeType="blendColors",
                        methodName=method_name,
                        setValueDict=volume_set_data,
                        cnt_sourceDict=volume_cnt_data
                    )
                    volumeSource = "{}.outputR".format(volumeBlendNode)

                outputInput_cnt_data = {volumeSource: "input1"}
                if (isVolumeOffsetAttr_object and isVolumeOffsetAttr):
                    volume_offset_attr = "{}.{}".format(isVolumeOffsetAttr_object,isVolumeOffsetAttr)

                    if cmds.objExists(volume_offset_attr):
                        outputInput_cnt_data[volume_offset_attr] = "input2"

                volumeOutputNode, _ = self._createNode(
                    names=isVolumeOutputNode,
                    nodeType="addDoubleLinear",
                    methodName=method_name,
                    cnt_sourceDict=outputInput_cnt_data
                )
                for axis in otherAxis:
                    cmds.connectAttr("{}.output".format( volumeOutputNode),"{}.scale{}".format(workJnt,axis),f=True)

        ikHandle = None

        ik_data = self.workPlan.get("ikhandleData")
        

        if ik_data:

            isIkhandle_name = ik_data.get("ik_name")
            isIkhandle_type = ik_data.get("ik_type")
            isStart_joint = ik_data.get("start_joint")
            isEnd_joint = ik_data.get("end_joint")
            isTwist_enable = ik_data.get("twist_enable")
            isWorld_upType = ik_data.get("world_upType")
            isForward_axis = ik_data.get("forward_axis")
            isUp_axis = ik_data.get("upAxis")

            isUp_vector1 = ik_data.get("up_vector1")
            isUp_vector2 = ik_data.get("up_vector2")

            isWorld_upObject1 = ik_data.get("world_upObject1")
            isWorld_upObject2 = ik_data.get("world_upObject2")

            if isIkhandle_name and isStart_joint and isEnd_joint:


                flag = {
                    "n" :  isIkhandle_name,
                    "sj" : isStart_joint,
                    "ee" : isEnd_joint,
                    "sol" : isIkhandle_type,
                }
                if isIkhandle_type == "ikSplineSolver":
                    flag.update({
                    "c": isCurve,
                    "ccv": False
                })

                ikHandle = cmds.ikHandle(**flag)
                ikHandle = ikHandle[0]

            if ikHandle and isIkhandle_type == "ikSplineSolver" and isTwist_enable:
                if isTwist_enable:
                    cmds.setAttr(ikHandle + ".dTwistControlEnable" , isTwist_enable )
                if isWorld_upType is not None:
                    cmds.setAttr(ikHandle + ".dWorldUpType" , isWorld_upType )
                if isForward_axis is not None:
                    cmds.setAttr(ikHandle + ".dForwardAxis" , isForward_axis )
                if isUp_axis is not None:
                    cmds.setAttr(ikHandle + ".dWorldUpAxis" , isUp_axis )

                if isUp_vector1:
                    cmds.setAttr(ikHandle + ".dWorldUpVector" , *isUp_vector1  , type = "double3")
                if isUp_vector2:
                    cmds.setAttr(ikHandle + ".dWorldUpVectorEnd" , *isUp_vector2  , type = "double3")
                if isWorld_upObject1:
                    cmds.connectAttr("{}.worldMatrix[0]" .format(isWorld_upObject1) , "{}.dWorldUpMatrix" .format(ikHandle) ,f =1 )
                if isWorld_upObject2:
                    cmds.connectAttr("{}.worldMatrix[0]" .format(isWorld_upObject2) , "{}.dWorldUpMatrixEnd" .format(ikHandle) ,f =1 )

    def setScaleDefault(self , names = None , scaleAttr = ".scaleX", defaultName = "scaleDefault"):
        """Stretch 기준 길이에 곱할 전역 Scale Plug를 등록한다.

        Args:
            names (str, optional): Scale 속성을 가진 Transform 노드 이름.
            scaleAttr (str): 노드 이름 뒤에 붙일 Scale 속성 경로. 기본값은 .scaleX.
            defaultName (str): 별도 기준 Transform을 생성할 때 사용할 이름.

        Returns:
            str or None: 사용한 Transform 노드 이름. 현재 구현에서는 ``names``를
            생략하면 새 노드를 만들지 않고 None을 반환한다.

        지정한 Plug가 없으면 ``defaultName``의 Transform을 생성하고 그 Scale
        속성을 ``workPlan['scaleDefault']``에 저장한다.
        """

        scaleDefault = None
        if names and cmds.objExists(names + scaleAttr):
            self._existObjectRaise(names , "setScaleDefault" , False , True)
            scaleDefault = names
        else:
            scaleDefault = cmds.createNode("transform" , n =defaultName  )

        self.workPlan["scaleDefault"] = scaleDefault + scaleAttr
        return scaleDefault

    #------------------------------------------------------------------ helper method


    def _createNode(self , names , nodeType , methodName  , setValueDict = None , cnt_sourceDict = None , cut_destinationDict = None):
        """Utility 노드를 생성하고 값 설정 및 입출력 연결을 일괄 처리한다.

        Args:
            names (str): 생성할 Maya 노드 이름.
            nodeType (str): ``cmds.createNode``에 전달할 노드 타입.
            methodName (str): 오류 메시지에 표시할 호출 메서드 이름.
            setValueDict (dict, optional): ``속성: {'value': 값, 'type': 타입}``
                형식의 setAttr 계획. compound 값은 sequence로 전달한다.
            cnt_sourceDict (dict, optional): ``외부 Source Plug: 새 노드 입력 속성``
                형식의 연결 계획.
            cut_destinationDict (dict, optional): ``새 노드 출력 속성: 외부
                Destination Plug`` 형식의 연결 계획.

        Returns:
            tuple: 생성된 노드 이름과 작업 결과 dictionary. 노드 생성 자체가
            실패하면 None을 반환한다.

        setAttr/connectAttr 실패는 결과의 ``error`` 목록에 기록하고 가능한 나머지
        작업을 계속한다. 연결에는 force 옵션을 사용하므로 기존 연결을 바꿀 수 있다.
        """
        node = None
        printResult = {
            "name" : None,
            "nodeType" : None,
            "setAttr" : {},
            "sources" : {},
            "destinations" : {},
            "error" : []
        }

        self._existObjectRaise(names , methodName  , False , True)
        self._existObjectRaise(nodeType , methodName , False , True)

        if setValueDict and not isinstance( setValueDict , dict ):
            raise ValueError(u"> bendManager.{} : setValueDict {}는 dict 자료형이어야합니다. " )
        if cnt_sourceDict and not isinstance( cnt_sourceDict , dict ):
            raise ValueError(u"> bendManager.{} : cnt_sourceDict {}는 dict 자료형이어야합니다. " )
        if cut_destinationDict and not isinstance( cut_destinationDict, dict ):
            raise ValueError(u"> bendManager.{} : cut_destinationDict {}는 dict 자료형이어야합니다. " )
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
                            u"{} : dict 자료형이어야 합니다.".format(inputAttr)
                        )
                    if "value" not in attrData:
                        raise ValueError(
                            u"{} : setValue가 정의되지 않았습니다.".format(inputAttr)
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
                    print ("> bendManager.{} : 오류 내용 {}" .format(methodName , e))
                    printResult["error"].append("> bendManager.{} : 오류 내용 {}\n".format(methodName, e) )
            printResult["setAttr"] = setDict
            

        if cnt_sourceDict:
            sourceData = {}
            for sourceObjAttr , nodeAttr in cnt_sourceDict.items():
                try:
                    valueData = "{}.{}" .format(node, nodeAttr)
                    cmds.connectAttr(sourceObjAttr , valueData ,f =1)
                    sourceData[sourceObjAttr ] = valueData
                except Exception as e:
                    print ("> bendManager.{} : 오류 내용 {}" .format(methodName , e))
                    printResult["error"].append("> bendManager.{} : 오류 내용 {}\n".format(methodName, e))
            printResult["sources"] = sourceData

        if cut_destinationDict:
            destinationData = {}
            for outputAttr , destination in cut_destinationDict.items():
                try:
                    key_outData = "{}.{}".format(node , outputAttr)
                    cmds.connectAttr(key_outData , destination ,f =1)
                    destinationData[key_outData] = destination
                except Exception as e:
                    print ("> bendManager.{} : 오류 내용 {}" .format(methodName , e))
                    printResult["error"].append("> bendManager.{} : 오류 내용 {}\n".format(methodName, e))
            printResult["destinations"] = destinationData

        return node , printResult


    def _setCustomAttr(self , item , attrName, methodName  , min =0 , max = 10 , dictPaths = None):
        """사용자 double 속성을 생성 또는 편집하고 작업 계획에 기록한다.

        Args:
            item (str): 속성을 소유할 Maya 노드.
            attrName (str): 속성 이름.
            methodName (str): 검증 오류에 표시할 호출 메서드 이름.
            min (float or None): 최소 제한. None이면 제한을 제거한다.
            max (float or None): 최대 제한. None이면 제한을 제거한다.
            dictPaths (str): ``workPlan``에서 값을 저장할 상위 키.

        기존 속성은 범위만 편집하며, 새 속성은 keyable double로 생성한다.
        """
            
        self._existObjectRaise(item , methodName)
        self._existObjectRaise( attrName , methodName , False , True)
        isDictPaths = dictPaths  in self.workPlan
        if not isDictPaths:
            refData = self.workPlan.copy()
            refPrint = pprint.pformat(refData ,width=80)
            raise ValueError(u"> bendManager._setCustomAttr : {} 는 workPlan 데이터에 없습니다.\n> 참고 {}".format(dictPaths , refPrint) )

        if min and not isinstance(min ,(int , float)):
            raise ValueError(u"> bendManager._setCustomAttr : {} 는 min은 int, float 에 해당해야 합니다.")
        if max and not isinstance(max ,(int , float)):
            raise ValueError(u"> bendManager._setCustomAttr : {} 는 max은 int, float 에 해당해야 합니다.")

        
        if min is not None and max is not None:
            if min > max:
                raise ValueError(
                    u"> bendManager._setCustomAttr : min {} 이 max {} 보다 큽니다.".format(min, max)
                )


        isAttr = cmds.attributeQuery( attrName ,node = item , ex =1 )
        #objectAttr = "{}.{}" .format(item , attrName)
        editFlag = {}


        if min is None:
            editFlag.update({"hasMinValue" : False  })
        else:
            editFlag.update({"hasMinValue" : True  , "min" : min})
        if max is None:
            editFlag.update({"hasMaxValue" : False  })
        else:
            editFlag.update({"hasMaxValue" : True  , "max" : max})
        if isAttr:
            editFlag.update({"e" : True})
            cmds.addAttr( "{}.{}".format(item, attrName) ,**editFlag )

        else:
            editFlag.update({ "ln" : attrName , "at" :"double" , "k" : True })
            cmds.addAttr( item , **editFlag)

        self._inputDictValue(self.workPlan , item , paths = [dictPaths , "object"])
        self._inputDictValue(self.workPlan , attrName , paths = [dictPaths , "attrName"])
        self._inputDictValue(self.workPlan , min , paths = [dictPaths , "min"])
        self._inputDictValue(self.workPlan , max , paths = [dictPaths , "max"])



    def _getDictValue(self , dictData  , paths=None):
        """중첩 dictionary에서 경로를 따라 값을 안전하게 조회한다.

        Args:
            dictData (dict): 조회할 최상위 dictionary.
            paths (list or tuple): 순서대로 따라갈 키 목록.

        Returns:
            object or None: 찾은 값. 자료형이 잘못되거나 경로가 없으면 None.
            빈 경로를 전달하면 입력 dictionary 자체를 반환한다.
        """
        if not isinstance(dictData, dict):
            return None
        if paths is None:
            paths = []
        if not isinstance(paths, (tuple, list)):
            return None

        dictValue = dictData
        for path in paths:
            if not isinstance(dictValue, dict):
                return None
            if path not in dictValue:
                return None
            dictValue = dictValue[path]

        return dictValue   

    def _inputDictValue(self , dictData , item , paths = None):
        """중첩 dictionary 경로를 만들고 마지막 키에 값을 저장한다.

        Args:
            dictData (dict): 수정할 최상위 dictionary.
            item (object): 마지막 키에 저장할 값.
            paths (list or tuple): 하나 이상의 키로 구성된 저장 경로.

        Returns:
            dict or None: 수정된 dictionary. 입력 자료형이 잘못되면 None.

        중간 키가 없으면 dictionary를 생성하며, 기존 중간 값이 dictionary가
        아니면 데이터 구조를 덮어쓰지 않고 ``ValueError``를 발생시킨다.
        """
        if not isinstance(dictData, dict):
            return None
        if paths is None:
            paths = []
        if not isinstance(paths, (tuple, list)):
            return None

        dictPath = dictData
        for path in paths[:-1]:
            if path not in dictPath:
                dictPath[path] = {}

            if not isinstance(dictPath[path], dict):
                raise ValueError(
                    u"> bendManager._inputDictValue : {} 는 dict 타입이 아닙니다.".format(path)
                )

            dictPath = dictPath[path]


        dictPath[paths[-1]] = item
        if not paths:
            return None
        return dictData
        


    def _getMinusAxis(self , value):
        """숫자의 방향을 1 또는 -1 부호 값으로 변환한다.

        Args:
            value (int or float): 방향을 판별할 숫자.

        Returns:
            int: 음수이면 -1, 0 또는 양수이면 1.

        Raises:
            ValueError: 숫자가 아닌 값이 전달된 경우.
        """
        if not isinstance(value , (int,float)):
            raise ValueError(u"> bendManager._getMinusAxis : {} 는 float , int 타입만 가능합니다.".format(value)) 
        returnValue = 1
        if value < 0:
            returnValue = -1

        return returnValue

    def _validate_vector(self , value , methodName , names):
        """입력값이 숫자 세 개로 구성된 Vector인지 검증한다.

        Args:
            value (list or tuple): 검사할 Vector 값.
            methodName (str): 오류 메시지에 표시할 호출 메서드 이름.
            names (str): 오류 메시지에 표시할 인자 이름.

        Raises:
            ValueError: list 또는 tuple이 아니거나, 길이가 3이 아니거나,
                bool을 제외한 숫자가 아닌 요소를 포함한 경우.
        """

        if not isinstance(value , (list , tuple)):
            raise ValueError(u"> bendManager.{} : {} 는 list, tuple 이어야합니다." .format(methodName , names))

        if not len(value) == 3:
            raise ValueError(u"> bendManager.{} : {} 는 자료형 길이가 3이어야합니다. 현재 길이 {}.".format(methodName , names , len(value))  )

        if not all(isinstance(element , (int , float)) and not isinstance(element , bool) for element in value  ):
            raise ValueError(u"> bendManager.{} : {} 에 있는 모든 요소는 int , float 이어야합니다.".format(methodName , names))
        
        
        

    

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
            raise ValueError(u"> bendManager.{} : {} 는 존재하지않습니다." .format(methodName,joint))
        if not cmds.objectType(joint) == "joint":
            raise ValueError(u"> bendManager.{} : {} 는 joint 타입이 아닙니다." .format(methodName,joint))
        if checkRegistered and joint not in self.workJoints:
            raise ValueError(u"> bendManager.{} : {} 는 workJoints 변수에 등록되지않았습니다. defineJoint메서드를 통해 먼저 정의하십시오.".format(methodName , joint))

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
                raise ValueError(u"> bendManager.{} : {} 는 문자열 이어야합니다.."  .format(methodName,item))
        if checkExist:
            if not cmds.objExists(item ):
                raise ValueError(u"> bendManager.{} : {} 는 존재하지않습니다." .format(methodName,item))
        


    def _createDistance(self, names ,  startObject_n_attr , endObject_n_attr):
        """두 position Plug 사이의 거리를 측정하는 노드를 생성한다.

        Args:
            names (str): 생성할 distanceBetween 노드 이름.
            startObject_n_attr (str): point1에 연결할 시작 Plug.
            endObject_n_attr (str): point2에 연결할 종료 Plug.

        Returns:
            str: 생성된 distanceBetween 노드 이름.

        두 Plug는 생성 전에 존재 여부를 검사하며 연결에는 force 옵션을 사용한다.
        """
        self._existObjectRaise(names , "_createDistance" , False , True)
        for x in [startObject_n_attr , endObject_n_attr ]:
            if not cmds.objExists(x):
                raise ValueError(u"> bendManager._createDistance : {} 는 존재하지않습니다." .format(x))

        nodeFlag = {}
        if isinstance(names, self.string_type):
            nodeFlag["n"] = names
        node = cmds.createNode("distanceBetween" , **nodeFlag)
        cmds.connectAttr(startObject_n_attr , node + ".point1" ,f =1)
        cmds.connectAttr(endObject_n_attr , node + ".point2" ,f =1)

        return node



    def _createPocif(self , names, targetObject , parameter , curveObject , TurnOnPercentage=True ):
        """커브의 지정 파라미터 위치를 출력하는 POCI 노드를 생성한다.

        Args:
            names (str): 생성할 pointOnCurveInfo 노드 이름.
            targetObject (str): 존재 여부를 검증할 대상 객체.
            parameter (float): 설정할 커브 파라미터.
            curveObject (str): NURBS curve Transform 또는 Shape.
            TurnOnPercentage (bool): True이면 0~1 정규화 파라미터를 사용한다.

        Returns:
            str: 생성된 pointOnCurveInfo 노드 이름.
        """
        self._existObjectRaise(names , "_createPocif" , False , True)
        self._existObjectRaise(targetObject , "_createPocif")
        if not isinstance(parameter , (int , float)):
            raise ValueError(u"> bendManager._createPocif : parameter {} 는 int , float 타입이 아닙니다.")
        if self._defineShape(curveObject) is None:
            raise ValueError(u"> bendManager._createPocif : curveObject {} 는 존재하지 않거나 curve가 아닙니다.")

        
        pocifDict = {}
        if isinstance(names, self.string_type):
            pocifDict["n"] = names
        #parameter = self._getParam(targetObject , curveObject , TurnOnPercentage)
        node = cmds.createNode('pointOnCurveInfo', **pocifDict)
        
        cmds.setAttr(node + ".turnOnPercentage" , TurnOnPercentage )
        cmds.setAttr(node + ".parameter" , parameter)

        cmds.connectAttr(self._defineShape(curveObject) + ".worldSpace[0]" , node + ".inputCurve" , f=1 )
        return node


    def _getParam(self ,targetObject , curveObject , normalized= False ):
        """객체 월드 위치에 가장 가까운 커브 파라미터를 계산한다.

        Args:
            targetObject (str): 위치를 조회할 Maya 객체.
            curveObject (str): 검색할 NURBS curve Transform 또는 Shape.
            normalized (bool): True이면 커브의 min/max 범위를 0~1로 정규화한다.

        Returns:
            float: 최근접 커브 파라미터.

        계산용 nearestPointOnCurve 노드는 임시로 생성하며 성공 또는 실패와
        관계없이 finally 블록에서 삭제한다.
        """
        self._existObjectRaise(targetObject , "_getParam")
        if self._defineShape(curveObject) is None:
            raise ValueError(u"> bendManager._getParam : {} 는 존재하지 않거나 curve가 아닙니다.".format(curveObject))
        
        getParameter = None
        curve = self._defineShape(curveObject)
        

        
        getPos = cmds.xform(targetObject , ws =1 , q =1 , t =1)
        nearestNode = cmds.createNode("nearestPointOnCurve" )
        try:
            
            cmds.setAttr(nearestNode + ".inPosition", getPos[0], getPos[1], getPos[2], type="double3")
            cmds.connectAttr( curve + ".worldSpace[0]" ,nearestNode + ".inputCurve" , f=1 )
            getParameter = cmds.getAttr(nearestNode + ".parameter")
            if normalized:
                minParameter = cmds.getAttr( curve +   ".minValue")
                maxParameter = cmds.getAttr( curve +   ".maxValue")
                paramRange = maxParameter -minParameter
                if abs(paramRange) < 1e-10: #1e-10 =  0.0000000001
                        raise ValueError(u"> bendManager._getParam : 유효하지 않은 커브 파라미터 범위입니다.")

                getParameter = (getParameter - minParameter) / paramRange

        finally:
            if cmds.objExists(nearestNode):
                cmds.delete(nearestNode)

        return getParameter


    def _defineShape(self , item , objType ="nurbsCurve" ):
        """입력 노드에서 지정 타입의 non-intermediate Shape을 찾는다.

        Args:
            item (str): Shape 자체 또는 Shape을 소유한 Transform 이름.
            objType (str): 찾을 Maya 노드 타입. 기본값은 nurbsCurve.

        Returns:
            str or None: 조건에 맞는 첫 번째 Shape의 전체 경로 또는 None.
        """
        if not cmds.objExists(item):
            return None

        # item 자체가 nurbsCurve shape인 경우
        if cmds.nodeType(item) == objType:
            return item
        shapes = cmds.listRelatives(item, s=True, ni=True, f=True) or []
        
        for shape in shapes:
            if cmds.nodeType(shape) == objType:
                return shape

        return None


    def _createCurve(self , cvList, degree=3, curveName=None, keepRange=False):
        """3차원 좌표 목록으로 NURBS 커브를 만들고 지정 차수로 리빌드한다.

        Args:
            cvList (list): ``[(x, y, z), ...]`` 형식의 CV 좌표 목록.
            degree (int): 최종 커브 차수. CV 수는 최소 ``degree + 1``이어야 한다.
            curveName (str, optional): 생성할 커브 Transform 이름.
            keepRange (bool): 리빌드할 때 기존 파라미터 범위를 유지할지 여부.

        Returns:
            str: 생성된 NURBS curve Transform 이름.

        생성된 커브 Shape은 즉시 ``workPlan['curve']``에 등록된다. degree가
        1 이하인 경우 Control Point를 유지하고, 그보다 크면 리빌드한다.
        """
        if len(cvList) < degree + 1:
            raise ValueError( u"> bendManager._createCurve : CV 개수가 degree에 비해 부족합니다.")
        



        attrsDict = {"n": curveName} if curveName else {}
        spans = len(cvList) - degree
        curveItrm = cmds.curve(p=cvList, d=1, **attrsDict)
        keepControlPoints = (degree <= 1)
        curve = cmds.rebuildCurve(curveItrm, d=degree, s=spans, kcp=keepControlPoints, kr=keepRange, rpo=1, ch=0)[0]
        self.workPlan["curve"] = self._defineShape(curve)
        return curve


#사용방법
'''
import re, pprint 
curves = None
selects = cmds.ls(sl =1 , type = "joint")
pos = [ tuple(cmds.xform(x , ws =1 , q =1 , t =1)[:3]) for x in selects ]

pattern = re.compile(r"([L:R]_)([a-zA-Z]+)([0-9_]+)(_Bend)")


first_joint = selects[0]

bendManager = bendManager()
curves = bendManager._createCurve(pos ,3 , None )

bendManager.defineCurve(curves)

bendManager.setScaleDefault("L_hip_scaleDefault")
bendManager.setStretchAttr(first_joint , "stretch" , "L_stretchAttr_bend_setRange" , 0 , 1)
bendManager.setVolumeAttr(first_joint , "volume" , "L_volumeAttr_bend_setRenge" , 0 ,1 )
bendManager.setVolumeOffsetAttr(first_joint , "volumeOffset")

for i, jnt in enumerate(selects):
    matchs = None
    search = pattern.search(jnt)
    if search:
        matchs = search.group()
        print (matchs)

    if matchs is None:
        continue

    bendManager.defineJoint(jnt)
    bendManager.setJoint_axisPlan(jnt , "Y" , [ "X" , "Z"])
    bendManager.setJoint_lengthPlan(jnt )
    bendManager.setJoint_pointOnCurveinfoPlan(jnt , matchs + "_pointOnCurveinfo")
    if not i == 0:
            bendManager.setJoint_ratioPlan(
                jnt , 
                matchs + "_scaling_multiplyDivide",
                matchs + "_ratio_multiplyDivide",
                matchs + "_output_multDoubleLinear",
                matchs + "_distance",
                matchs + "_stretch_blendColor"
            )
    
    if 0 <  i < len(selects)-1:
        bendManager.setJoint_volumePlan(
            jnt ,
            matchs + "_volume_div_multiplyDivide",
            matchs + "_volume_power_multiplyDivide",
            matchs + "_volume_output_addDoubleLinear",
            matchs + "_volume_blendColor"
        )

bendManager.check_data()
bendManager.build()





'''
