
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
        ``work_plan``과 관절 등록 순서를 보존하는 ``work_joints``를 만든다.
        이 단계에서는 Maya 노드를 생성하거나 씬을 변경하지 않는다.
        """
        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str

        self.axis = ["X" , "Y" , "Z"]
        self.data = {}
        self.work_plan = {
            "joints" : {},
            "curve" : None,
            "scale_default" : None,
            "ik_handle_data" : None , 
            
            "attr_target" : None,
            "stretch_switch_attr" : {
                "object" : None,
                "attr_name" : None,
                "min" : None,
                "max" :  None,
                "node_name" : None
                
            },
            "volume_switch_attr" : {
                "object" : None,
                "attr_name" : None,
                "min" : None,
                "max" :  None,
                "node_name" : None
                
            },
            "volume_offset_attr" : {
                "object" : None,
                "attr_name" : None,
                "min" : None,
                "max" :  None
        
            },
        }
        self.detail_plan = {
            "primary_axis" : None,
            "other_axis" : [],
            "default_length" : None,
            "minus_value" : None,
            "distance_node" : None,
            "scaling_node" : None,
            "ratio_node" : None,
            "point_on_curve_info" : None,
            "parameter" : None,
            "stretch_switch_node" : None,
            "stretch_output_node" : None,
            "volume_switch_node" : None,
            "volume_divide_node" : None,
            "volume_power_node" : None,
            "volume_output_node" : None
        }
        self.detail_ik_plan = {
            "ik_name" : None,
            "ik_type" : None,
            "start_joint" : None,
            "end_joint" : None , 
            "twist_enable" : False,
            "world_up_type" : None,
            "forward_axis" : None,
            "up_axis" : None,
            "up_vector1" : None,
            "up_vector2" : None,
            "world_up_object1" : None,
            "world_up_object2" : None
            #"efc_data" : None


        }


        self.work_joints = []
        self.curve = None
        self.scale_default = None

    def define_curve(self , curve):
        """Bend 계산에 사용할 NURBS 커브를 등록한다.

        Args:
            curve (str): NURBS curve Transform 또는 Shape 노드 이름.

        Returns:
            str: 확인된 NURBS curve Shape 노드 이름.

        Raises:
            ValueError: 대상이 없거나 NURBS curve Shape을 찾을 수 없을 때.

        등록된 Shape은 POCI 생성과 최근접 파라미터 계산에 사용된다.
        """
        if self._define_shape(curve) is None:
            raise ValueError(u"> bendManager.define_curve : {} 는 존재하지 않거나 curve가 아닙니다.")
        shape = self._define_shape(curve)
        self.work_plan["curve"] = shape

        return shape
        

    def define_joint(self , joint):
        """Bend 작업 대상 Joint를 순서대로 등록한다.

        Args:
            joint (str): 씬에 존재하는 Joint 노드 이름.

        Returns:
            list: 현재까지 등록된 Joint의 복사본. 등록 순서가 유지된다.

        같은 Joint를 다시 전달해도 중복으로 추가하지 않는다. 이 순서는
        인접한 POCI 사이의 Distance 노드를 만들 때 체인 순서로 사용된다.
        """
        self._joint_raise(joint , "define_joint" ,False)
        self.work_plan["joints"].update({joint : self.detail_plan.copy()})

        if joint not in self.work_joints:
            self.work_joints.append(joint)

        return list(self.work_joints)

    def set_ik_handle(self , names , start_joint , end_joint ,  type = None):
        """IK Handle 생성에 필요한 이름, Joint 체인과 Solver를 등록한다.

        Args:
            names (str): build 단계에서 생성할 IK Handle 이름.
            start_joint (str): IK 체인의 시작 Joint.
            end_joint (str): 시작 Joint의 하위에 있는 종료 Joint.
            type (str, optional): ikRPsolver, ikSCsolver 또는 ikSplineSolver.
                생략하거나 지원하지 않는 값이면 ikSplineSolver를 사용한다.

        시작과 종료 Joint는 ``define_joint``로 먼저 등록되어 있어야 하며,
        검증된 설정은 ``work_plan['ik_handle_data']``에 저장된다.
        """
        method_name = "set_ik_handle"
        self._exist_object_raise(names , method_name , False , True)
        self._joint_raise(start_joint , method_name , True )
        self._joint_raise(end_joint , method_name , True )
        if type:
            self._exist_object_raise(type , method_name, False , True)

        start_long = cmds.ls(start_joint,long=True)[0]
        end_long = cmds.ls( end_joint, long=True)[0]

        descendants = cmds.listRelatives(start_long, allDescendents=True, type="joint", fullPath=True) or []

        if end_long not in descendants:
            raise ValueError(u"> bendManager.{} : {}는 {}의 하위 조인트가 아닙니다.".format(method_name,end_joint,start_joint))
        
        ik_type = [ "ikRPsolver", "ikSCsolver" , "ikSplineSolver"]
        check_type = True if type in ik_type else False
        if check_type is False:
            type = "ikSplineSolver"

        data = self.detail_ik_plan.copy()
        data["ik_name"] = names
        data["ik_type"] = type
        data["start_joint"] = start_joint
        data["end_joint"] = end_joint


        self.work_plan["ik_handle_data"] = data


    def set_ik_handle_twist_axis(self , forward_axis , up_axis , world_type , enable = True ):
        """Spline IK의 Advanced Twist 축과 World Up 방식을 등록한다.

        Args:
            forward_axis (str or int): IK 체인의 진행 축. 문자열 별칭 또는 0~5.
            up_axis (str or int): IK Handle의 Up 축. 문자열 별칭 또는 0~8.
            world_type (str or int): World Up 방식의 이름 또는 0~7.
            enable (bool): Advanced Twist 사용 여부.

        ``set_ik_handle``을 먼저 실행해야 하며, Maya IK Handle 속성에 사용할
        enum 번호로 변환한 뒤 ``work_plan['ik_handle_data']``에 저장한다.
        """
        method_name = "set_ik_handle_twist_axis"
        ik_data = self.work_plan.get("ik_handle_data")


        if not ik_data or not ik_data.get("ik_name"):
            raise ValueError(u"> bendManager.{} : 작업계획에 ik_handle_data 지정되어있지않습니다. set_ik_handle 메서드를 먼저 실행해주십시오" .format(method_name))

        forward_axis_types = {
            0 : ("positiveX" , "PositiveX" , "+X", "X" , "+x" , "x"),
            1 : ("negativeX" , "NegativeX" , "-X" , "-x"),
            2 : ("positiveY" , "PositiveY" , "Y" , "+Y" , "y" , "+y"),
            3 : ("negativeY" , "NegativeY" , "-Y" , "-y"),
            4 : ("positiveZ" , "PositiveZ" , "+Z" , "Z" , "+z" , "z"),
            5 : ("negativeZ" , "NegativeZ" , "-Z" , "-z")
        }
        
        up_axis_types = {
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

        set_forward_axis = None
        set_up_axis = None
        set_world_axis = None

        if not isinstance(enable , bool):
            raise ValueError(u"> bendManager.{} : enable 입력에는 True , False 인 bool 자료형 이어야합니다.".format(method_name))

        if not isinstance(forward_axis , (self.string_type , int)):
            raise ValueError (u"> bendManager.{} : forward_axis 입력에는 int , str 타입만 가능합니다. \n ex) {}" .format(method_name ,pprint.pformat(forward_axis_types , width= 80)) )
        if not isinstance(up_axis , (self.string_type , int )):
            raise ValueError (u"> bendManager.{} : up_axis 입력에는 int , str 타입만 가능합니다. \n ex) {}" .format(method_name ,pprint.pformat(up_axis_types , width= 80)) )
        if not isinstance( world_type , (self.string_type , int)):
            raise ValueError (u"> bendManager.{} : world_type 입력에는 int , str 타입만 가능합니다. \n ex) {}" .format(method_name  ,pprint.pformat(world_types , width= 80)) )

        if isinstance(forward_axis , bool):
            raise ValueError(u"> bendManager.{} : forward_axis 는 bool 자료형을 사용할수 없습니다.".format(method_name))
        if isinstance(up_axis , bool):
            raise ValueError(u"> bendManager.{} : up_axis 는 bool 자료형을 사용할수 없습니다.".format(method_name))
        if isinstance(world_type , bool):
            raise ValueError(u"> bendManager.{} : world_type 는 bool 자료형을 사용할수 없습니다.".format(method_name))

        if isinstance(forward_axis , self.string_type ):
            for num , data in forward_axis_types.items():
                if forward_axis  in data:
                    set_forward_axis = num
                    break
            if set_forward_axis is None:
                raise ValueError(u"> bendManager.{} : 유효하지 않은 forward_axis 입니다. {}" .format(method_name , forward_axis))
        elif isinstance(forward_axis , int ):
            if forward_axis not in forward_axis_types:
                raise ValueError(u"> bendManager.{} : forward_axis 정수 범위는 0~5입니다 {}" .format(method_name , forward_axis))
            set_forward_axis = forward_axis


        if isinstance(up_axis , self.string_type ):
            for num , data in up_axis_types.items():
                if up_axis in data:
                    set_up_axis = num
                    break
            if set_up_axis is None:
                raise ValueError(u"> bendManager.{} : 유효하지 않은 up_axis 입니다. {}" .format(method_name , up_axis))
            
        elif isinstance(up_axis , int):
            if up_axis not in  up_axis_types:
                raise ValueError(u"> bendManager.{} : up_axis 정수 범위는 0~8입니다 {}" .format(method_name , up_axis))
            set_up_axis = up_axis
        
        if isinstance(world_type , self.string_type ):
            for num , data in world_types.items():
                if world_type ==  data:
                    set_world_axis = num
                    break
            if set_world_axis is None:
                raise ValueError(u"> bendManager.{} : 유효하지 않은 world_type 입니다. {}" .format(method_name , world_type))
            
        elif isinstance(world_type  , int):
            if world_type not in world_types:
                raise ValueError(u"> bendManager.{} : world_type 정수 범위는 0~7입니다 {}" .format(method_name , world_type))
            set_world_axis = world_type
            

        data = {
            "twist_enable" : enable,
            "world_up_type" : set_world_axis,
            "forward_axis" : set_forward_axis,
            "up_axis" : set_up_axis
        }
        self.work_plan["ik_handle_data"].update(data)




    def set_ik_handle_twist_vector(self , up_vector1 , up_vector2 , world_up_object1 = None , world_up_object2 = None):
        """Advanced Twist의 시작·종료 Up Vector와 World Up 객체를 등록한다.

        Args:
            up_vector1 (list or tuple): 시작 지점의 3개 축 Up Vector.
            up_vector2 (list or tuple): 종료 지점의 3개 축 Up Vector.
            world_up_object1 (str, optional): 시작 World Up 기준 객체.
            world_up_object2 (str, optional): 종료 World Up 기준 객체.

        World Up 타입 1~4는 첫 번째 객체가 필요하고, 타입 2와 4는 두 번째
        객체도 필요하다. 객체를 사용하지 않는 타입에서는 생략할 수 있다.
        """
        method_name = "set_ik_handle_twist_vector"

        ik_data = self.work_plan.get("ik_handle_data")
        if not ik_data or not ik_data.get("ik_name"):
            raise ValueError(u"> bendManager.{} : set_ik_handle 메서드를 먼저 실행해주십시오.".format(method_name))

        world_up_type = ik_data.get("world_up_type")
        if world_up_type is None:
            raise ValueError(u"> bendManager.{} : set_ik_handle_twist_axis 메서드를 먼저 실행해주십시오.".format(method_name))

        self._validate_vector(up_vector1 ,method_name , "up_vector1" )
        self._validate_vector(up_vector2 , method_name , "up_vector2")

        if world_up_type in (1 , 2 , 3 , 4):
            self._exist_object_raise(world_up_object1 ,method_name , True , True )
        if world_up_type in (2 , 4):
            self._exist_object_raise(world_up_object2 ,method_name , True , True )

        if isinstance(up_vector1 ,list):
            up_vector1 = tuple(up_vector1)
        if isinstance(up_vector2 , list):
            up_vector2 = tuple(up_vector2)

        data = {
            "up_vector1" : up_vector1,
            "up_vector2" : up_vector2,
            "world_up_object1" : world_up_object1,
            "world_up_object2" : world_up_object2,
        }
        self.work_plan["ik_handle_data"].update(data)




    
    def set_stretch_attr(self , item , stretch_attr , node_name , min = 0 , max = 10):
        """Stretch On/Off 제어 속성과 setRange 노드 계획을 등록한다.

        Args:
            item (str): 사용자 속성을 추가할 Maya 노드.
            stretch_attr (str): 생성하거나 갱신할 double 속성 이름.
            node_name (str): Stretch 값을 0~1로 변환할 setRange 노드 이름.
            min (float): 사용자 속성의 최솟값.
            max (float): 사용자 속성의 최댓값.

        속성은 즉시 Maya 노드에 추가되고, 노드 이름과 범위는 build 단계에서
        사용할 ``work_plan['stretch_switch_attr']``에 저장된다.
        """
        self._exist_object_raise(node_name ,"set_stretch_attr" , False , True )
        self._set_custom_attr(item ,stretch_attr ,"set_stretch_attr" ,min , max , dict_paths = "stretch_switch_attr" )
        
        self.work_plan["stretch_switch_attr"]["node_name"] = node_name

    def set_volume_attr(self , item , volume_attr, node_name , min =0 , max = 10):
        """Volume On/Off 제어 속성과 setRange 노드 계획을 등록한다.

        Args:
            item (str): 사용자 속성을 추가할 Maya 노드.
            volume_attr (str): 생성하거나 갱신할 double 속성 이름.
            node_name (str): Volume 값을 0~1로 변환할 setRange 노드 이름.
            min (float): 사용자 속성의 최솟값.
            max (float): 사용자 속성의 최댓값.

        생성된 정규화 값은 각 관절의 Volume blendColors.blender에 연결된다.
        """
        self._exist_object_raise(node_name ,"set_volume_attr" , False , True )
        self._set_custom_attr(item ,volume_attr , "set_stretch_attr",min , max , dict_paths = "volume_switch_attr" )

        self.work_plan["volume_switch_attr"]["node_name"] = node_name

    def set_volume_offset_attr(self , item , volume_offset_attr ):
        """계산된 Volume 값에 더할 사용자 Offset 속성을 등록한다.

        Args:
            item (str): Offset 속성을 추가할 Maya 노드.
            volume_offset_attr (str): 생성하거나 갱신할 double 속성 이름.

        이 속성에는 최소/최대 제한을 두지 않으며, build 단계에서 최종
        addDoubleLinear.input2에 연결된다.
        """
        self._set_custom_attr(item ,volume_offset_attr, "set_volume_offset_attr"  , None , None , dict_paths = "volume_offset_attr" )



    def set_joint_axis_plan(self , joint , primary_axis , other_axis = None ):
        """등록된 Joint의 Primary 축과 Volume 적용 축을 지정한다.

        Args:
            joint (str): ``define_joint``로 먼저 등록한 Joint.
            primary_axis (str): 길이와 Stretch를 적용할 축. X, Y, Z 중 하나.
            other_axis (list or tuple, optional): Volume Scale을 적용할 축 목록.
                생략하면 Primary 축을 제외한 두 축을 자동으로 사용한다.

        중복된 보조 축은 제거되며, Primary 축을 보조 축으로 지정할 수 없다.
        아직 관절 계획이 없으면 ``detail_plan``을 복사해 새 계획을 만든다.
        """
        self._joint_raise(joint , "set_joint_axis_plan")

        #for x in [primary_axis , other_axis]:
        self._exist_object_raise( primary_axis ,"set_joint_axis_plan" , False , True )
        if not primary_axis in self.axis:
            raise ValueError (u"> bendManager.set_joint_axis_plan : {} 는 문자열 XYZ이 아닙니다." .format( primary_axis))

        except_axis = [x for x in self.axis if not x == primary_axis]
        set_other_axis = []

        if other_axis is None:
            set_other_axis = list(except_axis)
        else:
            if not isinstance(other_axis, (list, tuple)):
                raise ValueError(
                    u"> bendManager.set_joint_axis_plan : {} 는 list, tuple 이어야합니다.".format(other_axis)
                )

            set_other_axis = []

            for x in other_axis:
                if not isinstance(x, self.string_type) or x not in except_axis:
                    raise ValueError(
                        u"> bendManager.set_joint_axis_plan : {} 는 유효한 Other Axis가 아닙니다.".format(x)
                    )
                if x not in set_other_axis:
                    set_other_axis.append(x)

    
        detail_plan = {
            "primary_axis" : primary_axis,
            "other_axis" : set_other_axis,
        }
        is_joint_data = self.work_plan["joints"].get( joint )
        if is_joint_data:
            self.work_plan["joints"][joint].update(detail_plan )
        else:
            copy_data = self.detail_plan.copy()
            copy_data.update(detail_plan)

            self.work_plan["joints"][joint] = copy_data


    def set_joint_length_plan(self , joint ,  round_range = 5):
        """Joint의 현재 Translate를 기본 길이와 방향 부호로 저장한다.

        Args:
            joint (str): 축 계획이 설정된 등록 Joint.
            round_range (int): 기본 길이를 반올림할 소수 자릿수.

        Primary 축의 Translate 절댓값은 ``default_length``에, 원래 방향은
        1 또는 -1 값인 ``minus_value``에 저장한다. 씬의 Transform은 바꾸지 않는다.
        """
        self._joint_raise(joint , "set_joint_length_plan")
        joint_plan = self.work_plan["joints"].get(joint)


        if joint_plan is None:
            raise ValueError(u"> bendManager.set_joint_length_plan : {} 는 작업 계획이 없습니다. setJointAxisPlan 메서드를 먼저 실행하십시오.".format(joint))

        is_axis = joint_plan.get("primary_axis")

        if is_axis is None:
            raise ValueError( u"> bendManager.set_joint_length_plan : {} 는 primary_axis가 지정되지않았습니다.".format(joint))
        get_value = cmds.getAttr(joint + ".translate{}" .format( is_axis))
        get_minus = self._get_minus_axis( get_value)

        self.work_plan["joints"][joint]["default_length"] = round(abs(get_value), round_range)
        self.work_plan["joints"][joint]["minus_value"] = get_minus


    def set_joint_point_on_curve_info_plan(self , joint , node_name ):
        """Joint의 정규화 커브 파라미터와 POCI 노드 이름을 계획한다.

        Args:
            joint (str): 축 계획이 설정된 등록 Joint.
            node_name (str): build 단계에서 만들 pointOnCurveInfo 노드 이름.

        Joint의 월드 위치에서 커브의 최근접 지점을 구하고 파라미터를 0~1로
        정규화하여 관절 계획에 저장한다. 커브는 ``define_curve``로 먼저 등록한다.
        """
        method_name = "set_joint_point_on_curve_info_plan"
        self._joint_raise(joint , method_name)
        self._exist_object_raise(node_name , method_name , False , True)
        joint_plan = self.work_plan["joints"].get(joint)
        is_curve = self.work_plan.get("curve")

        
        
        if joint_plan is None:
            raise ValueError(u"> bendManager.{} : {} 는 작업 계획이 없습니다. setJointAxisPlan 메서드를 먼저 실행하십시오.".format(method_name , joint))
        if not is_curve :
            raise ValueError(u"> bendManger.{} : 작업계획에 curve 데이터가 없습니다. define_curve 메서드를 먼저 실행하십시오." .format(method_name) )
        if not cmds.objExists(is_curve):
            raise ValueError(u"> bendManger.{} : curve {}가 씬안에 없습니다." .format(method_name , is_curve))

        parameter = self._get_param(joint ,is_curve , True )
        self._input_dict_value(self.work_plan , parameter , ["joints" , joint ,"parameter"])
        self._input_dict_value(self.work_plan , node_name , ["joints" , joint , "point_on_curve_info"])





    def set_joint_ratio_plan(self , joint , scaling_name , ratio_name , output_name ,distance_name  = None , switch_name = None):
        """Joint의 Stretch Ratio 계산에 필요한 노드 이름을 등록한다.

        Args:
            joint (str): 작업 계획이 존재하는 등록 Joint.
            scaling_name (str): 기본 길이와 전역 Scale을 곱할 multiplyDivide 이름.
            ratio_name (str): 현재 거리/기본 거리 비율을 구할 multiplyDivide 이름.
            output_name (str): Ratio를 Joint Translate로 변환할 출력 노드 이름.
            distance_name (str, optional): 이전 POCI와 현재 POCI 사이의 거리 노드 이름.
            switch_name (str, optional): Stretch On/Off용 blendColors 노드 이름.

        Returns:
            dict: 갱신된 해당 Joint의 작업 계획.
        """
        self._joint_raise(joint , "set_joint_ratio_plan")
        joint_plan = self.work_plan["joints"].get(joint)

        if joint_plan is None:
            raise ValueError(u"> bendManager.set_joint_ratio_plan : {} 는 작업 계획이 없습니다. setJointAxisPlan 메서드를 먼저 실행하십시오.".format(joint))
        
        task = [("distance_node" ,distance_name ),
                ("scaling_node" ,scaling_name ),
                ("ratio_node" ,ratio_name ),
                ("stretch_output_node" , output_name),
                ("stretch_switch_node" , switch_name)
                ]

        for _ , x in  task:
            if x is None:
                continue
            self._exist_object_raise(x , "set_joint_ratio_plan" , False , True)

        for path , value_name in  task:
            paths = ["joints" , joint , path]

            self._input_dict_value(self.work_plan ,value_name , paths )

        
        return joint_plan

    def set_joint_volume_plan(self ,joint , divide_name , power_name , output_name , switch_name = None  ):
        """Joint의 Volume 보정 네트워크에 필요한 노드 이름을 등록한다.

        Args:
            joint (str): 작업 계획이 존재하는 등록 Joint.
            divide_name (str): Stretch Ratio의 역수를 구할 multiplyDivide 이름.
            power_name (str): 역수의 제곱근을 구할 multiplyDivide 이름.
            output_name (str): Offset을 합산할 addDoubleLinear 이름.
            switch_name (str, optional): Volume On/Off용 blendColors 노드 이름.

        Returns:
            dict: 갱신된 해당 Joint의 작업 계획.

        ``switch_name``을 생략하면 Volume 계산값을 항상 Joint Scale에 적용한다.
        """

        method_name = "set_joint_volume_plan"
        self._joint_raise(joint , method_name)
        joint_plan = self.work_plan["joints"].get(joint)

        if joint_plan is None:
            raise ValueError(u"> bendManager.{} : {} 는 작업 계획이 없습니다. setJointAxisPlan 메서드를 먼저 실행하십시오.".format(method_name, joint))
        task = [("volume_divide_node",divide_name ),
                ("volume_power_node" , power_name ),
                ("volume_output_node" ,output_name ),
                ("volume_switch_node", switch_name)
                ]
        
        for _ , x in  task:
            if x is None:
                continue
            self._exist_object_raise(x , method_name , False , True)


        for path , value_name in  task:
            paths = ["joints" , joint , path]

            self._input_dict_value(self.work_plan ,value_name , paths )

        return joint_plan
        

    def check_data(self):
        """build 전에 필수 작업 계획과 Maya 객체 상태를 검증한다.

        커브, 전역 Scale Plug, Joint, 사용자 속성 Plug와 관절별 축/길이/POCI
        데이터를 확인한다. 검증 실패 시 어떤 관절 또는 데이터가 잘못되었는지
        설명하는 ``ValueError``를 발생시킨다. Maya 노드는 생성하지 않는다.
        """
        method_name = "check_data"
        is_curve = self.work_plan.get("curve")
        is_scale_default = self.work_plan.get("scale_default")
        is_joints = self.work_plan.get("joints")


        is_attr_object = self.work_plan.get("attr_target")
        #__
        is_stretch_attr = self.work_plan["stretch_switch_attr"].get("attr_name")
        is_volume_attr = self.work_plan["volume_switch_attr"].get("attr_name")
        is_volume_offset_attr = self.work_plan["volume_offset_attr"].get("attr_name")

        stretch_object = self.work_plan["stretch_switch_attr"].get("object")
        volume_object = self.work_plan["volume_switch_attr"].get("object") 
        volume_offset_object = self.work_plan["volume_offset_attr"].get("object")    

        stretch_plug = "{}.{}" .format(
            stretch_object,
            is_stretch_attr
        )

        volume_plug = "{}.{}" .format(
            volume_object,
            is_volume_attr
        )
        volume_offset_plug = "{}.{}".format(
            volume_offset_object,
            is_volume_offset_attr
        )



        #__check

        if not is_curve:
            raise ValueError("> bend.Manager.{} : 작업계획에 curve가 지정되지않습니다." .format(method_name) )
        if not is_scale_default:
            raise ValueError("> bend.Manager.{} : 작업계획에 scale_default가 지정되지않습니다." .format(method_name) )
        if not is_joints:
            raise ValueError("> bend.Manager.{} : 작업계획을 할 joint 데이터가 없습니다." .format(method_name) )

        if not cmds.objExists(is_curve):
            raise ValueError("> bend.Manager.{} : 작업계획에 curve가 씬안에 없습니다." .format(method_name) )
        if not cmds.objExists(is_scale_default):
            raise ValueError("> bend.Manager.{} : 작업계획에 scale_default가 씬안에 없습니다." .format(method_name) )
        for x in is_joints.keys():
            self._joint_raise(x , method_name , False )

        if (stretch_object and is_stretch_attr and not cmds.objExists(stretch_plug)):
            raise ValueError("> bend.Manager.{} : 씬안에 {} 가 없습니다." .format(method_name , stretch_plug) )
        if (volume_object and is_volume_attr and not cmds.objExists(volume_plug)):
            raise ValueError("> bend.Manager.{} : 씬안에 {} 가 없습니다." .format(method_name , volume_plug) )
        if (volume_offset_object and is_volume_offset_attr and not cmds.objExists(volume_offset_plug)):
            raise ValueError("> bend.Manager.{} : 씬안에 {} 가 없습니다." .format(method_name , volume_offset_plug ) )

        for work_jnt , joint_data in is_joints.items():
            task = [
                ("primary_axis" , joint_data.get("primary_axis")),
                ("other_axis" , joint_data.get("other_axis")),
                ("default_length" , joint_data.get("default_length")),
                ("minus_value" , joint_data.get("minus_value")),
                ("point_on_curve_info" , joint_data.get("point_on_curve_info")),
                ("parameter", joint_data.get("parameter"))
            ]
            for joint_key_name , value in task:
                
                if joint_key_name in ("parameter", "default_length", "minus_value"):
                    is_invalid = not isinstance(value, (int, float))
                else:
                    is_invalid = not value

                if is_invalid:
                    raise ValueError(
                        u"> bendManager.{method} : {joint}의 "
                        u"{key} 값이 유효하지 않습니다. value={value}".format(
                            method=method_name,
                            joint=work_jnt,
                            key=joint_key_name,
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
        is_curve = self.work_plan.get("curve")
        is_scale_default = self.work_plan.get("scale_default")
        is_joints = self.work_plan.get("joints")


        is_attr_object = self.work_plan.get("attr_target")
        #__
        is_stretch_attr = self.work_plan["stretch_switch_attr"].get("attr_name")
        is_stretch_attr_object = self.work_plan["stretch_switch_attr"].get("object")

        is_volume_attr = self.work_plan["volume_switch_attr"].get("attr_name")
        is_volume_attr_object = self.work_plan["volume_switch_attr"].get("object")

        is_volume_offset_attr = self.work_plan["volume_offset_attr"].get("attr_name")
        is_volume_offset_attr_object = self.work_plan["volume_offset_attr"].get("object")

        is_scale_default = self.work_plan.get("scale_default")


        is_stretch_all_elements = False
        is_volume_all_elements = False
        stretch_set_range = None
        volume_set_range = None
        is_stretch_node_name = None
        is_stretch_min = None
        is_stretch_max = None
        is_volume_node_name = None
        is_volume_min = None
        is_volume_max = None

        if is_stretch_attr_object  and is_stretch_attr:
            is_stretch_node_name = self.work_plan["stretch_switch_attr"].get("node_name")
            is_stretch_min = self.work_plan["stretch_switch_attr"].get("min")
            is_stretch_max = self.work_plan["stretch_switch_attr"].get("max")
            is_stretch_all_elements =  all([
                is_stretch_node_name is not None,
                is_stretch_min is not None,
                is_stretch_max is not None
            ])

        if is_volume_attr_object  and is_volume_attr:
            is_volume_node_name = self.work_plan["volume_switch_attr"].get("node_name")
            is_volume_min = self.work_plan["volume_switch_attr"].get("min")
            is_volume_max = self.work_plan["volume_switch_attr"].get("max")
            is_volume_all_elements = all([
                is_volume_node_name is not None ,
                is_volume_min  is not None, 
                is_volume_max is not None 
            ])

        if is_stretch_all_elements:
            stretch_set_range , _ = self._create_node(
                names = is_stretch_node_name ,
                node_type = "setRange" ,
                method_name = method_name ,
                set_value_dict = {
                    "minX" : {"value" : 0},
                    "maxX" : {"value" : 1},
                    "oldMinX" : {"value" : is_stretch_min},
                    "oldMaxX" : {"value" : is_stretch_max}
                    },
                cnt_source_dict = {
                    "{}.{}".format(is_stretch_attr_object, is_stretch_attr) : "valueX"
                }
            )
        if is_volume_all_elements:
            volume_set_range , _ = self._create_node(
                names = is_volume_node_name ,
                node_type = "setRange" ,
                method_name = method_name ,
                set_value_dict = {
                    "minX" : {"value" : 0},
                    "maxX" : {"value" : 1},
                    "oldMinX" : {"value" : is_volume_min},
                    "oldMaxX" : {"value" : is_volume_max}
                    },
                cnt_source_dict = {
                    "{}.{}".format(is_volume_attr_object, is_volume_attr) : "valueX"
                }
            )
        
        old_pocif = None
        ordered_joints = list(self.work_joints)
        for work_jnt in ordered_joints:
            joint_data = is_joints.get(work_jnt)
            if joint_data is None:
                raise ValueError(
                    u"> bendManager.build : {}의 작업 계획이 없습니다.".format(
                        work_jnt
                    )
                )

            pocif_name = joint_data.get("point_on_curve_info")
            parameter_data = joint_data.get("parameter")
            distance_name = joint_data.get("distance_node")

            pocif = self._create_pocif(
                names=pocif_name,
                target_object=work_jnt,
                curve_object=is_curve,
                parameter=parameter_data,
                turn_on_percentage=True
            )

            if old_pocif and distance_name:
                self._create_distance(
                    names=distance_name,
                    start_object_n_attr="{}.position".format(old_pocif),
                    end_object_n_attr="{}.position".format(pocif)
                )

            old_pocif = pocif

        for work_jnt in ordered_joints:
            joint_data = is_joints.get(work_jnt)

            if joint_data is None:
                raise ValueError(
                    u"> bendManager.build : {}의 작업 계획이 없습니다.".format(
                        work_jnt
                    )
                )
            is_scaling_node = joint_data.get("scaling_node")
            is_ratio_node = joint_data.get("ratio_node")
            
            is_distance = joint_data.get("distance_node")
            is_stretch_blend = joint_data.get("stretch_switch_node")
            is_output_node = joint_data.get("stretch_output_node")
            is_volume_blend = joint_data.get("volume_switch_node")
            is_volume_divide_node = joint_data.get("volume_divide_node")
            is_volume_power_node = joint_data.get("volume_power_node")
            is_volume_output_node = joint_data.get("volume_output_node")

            joint_length = joint_data.get("default_length")
            joint_length_minus = joint_data.get("minus_value")
            primary_axis = joint_data.get("primary_axis")
            other_axis = joint_data.get("other_axis")


            scaling_node = None
            ratio_node = None
            stretch_blend_node = None 
            output_node = None
            volume_blend_node= None
            volume_divide_node = None
            volume_power_node = None
            volume_output_node = None

            if not is_distance:
                continue
            
            if is_scaling_node and is_scale_default:
                scaling_node , _ = self._create_node(
                        names = is_scaling_node,
                        node_type = "multiplyDivide",
                        method_name = method_name ,
                        set_value_dict = {
                            "input1X" : {"value" : joint_length },
                            "operation" : {"value" : 1}
                        },
                        cnt_source_dict = {
                            is_scale_default : "input2X"
                        }
                    )
            if is_ratio_node and scaling_node:
                ratio_node , _ = self._create_node(
                        names = is_ratio_node,
                        node_type = "multiplyDivide",
                        method_name = method_name ,
                        set_value_dict = { "operation" : {"value" : 2}},
                        cnt_source_dict= { 
                            "{}.distance" .format(joint_data.get("distance_node")) :  "input1X",
                            "{}.outputX" .format(scaling_node) : "input2X"
                            }
                )
            if is_stretch_blend and ratio_node:
                stretch_cnt_data = {
                }
                if stretch_set_range:
                    add_data = { "{}.outValueX" .format(stretch_set_range) : "blender"}
                    stretch_cnt_data.update(add_data)
                ratio_cnt_data = {"{}.outputX" .format(ratio_node) : "color1R"  }
                stretch_cnt_data.update(ratio_cnt_data)

                stretch_blend_node , _ = self._create_node(
                    names =  is_stretch_blend,
                    node_type = "blendColors",
                    method_name = method_name ,
                    set_value_dict = { "color2R" : {"value" : 1}  },
                    cnt_source_dict = stretch_cnt_data
                )
            if is_output_node:
                output_cnt_data = {}
                if stretch_blend_node:
                    output_cnt_data.update({
                        "{}.outputR" .format(stretch_blend_node) : "input1"
                    })
                else:
                    output_cnt_data.update({
                        "{}.outputX" .format(ratio_node) : "input1"
                    })
                output_node , _ = self._create_node(
                    names =is_output_node,
                    node_type = "multDoubleLinear",
                    method_name = method_name ,
                    set_value_dict = { "input2" : {"value" : joint_length * joint_length_minus}},
                    cnt_source_dict = output_cnt_data,
                    cut_destination_dict = { "output" :work_jnt + ".translate{}" .format(primary_axis)}
                )

            if (
                    is_volume_divide_node
                    and is_volume_power_node
                    and is_volume_output_node
                    and ratio_node
                ):
                volume_divide_node, _ = self._create_node(
                    names=is_volume_divide_node,
                    node_type="multiplyDivide",
                    method_name=method_name,
                    set_value_dict={
                        "input1X": {"value": 1},
                        "operation": {"value": 2}
                    },
                    cnt_source_dict={
                        "{}.outputX".format(ratio_node): "input2X"
                    }
                )
                volume_power_node, _ = self._create_node(
                    names=is_volume_power_node,
                    node_type="multiplyDivide",
                    method_name=method_name,
                    set_value_dict={
                        "input2X": {"value": 0.5},
                        "operation": {"value": 3}
                    },
                    cnt_source_dict={
                        "{}.outputX".format(
                            volume_divide_node
                        ): "input1X"
                    }
                )
                volume_source = "{}.outputX".format(volume_power_node)
                if is_volume_blend:
                    volume_cnt_data = {volume_source: "color1R"}

                    volume_set_data = {"color2R": {"value": 1}}
                    if volume_set_range:
                        volume_cnt_data["{}.outValueX".format( volume_set_range)] = "blender"
                    else:
                        volume_set_data["blender"] = {"value": 1}

                    volume_blend_node, _ = self._create_node(
                        names=is_volume_blend,
                        node_type="blendColors",
                        method_name=method_name,
                        set_value_dict=volume_set_data,
                        cnt_source_dict=volume_cnt_data
                    )
                    volume_source = "{}.outputR".format(volume_blend_node)

                output_input_cnt_data = {volume_source: "input1"}
                if (is_volume_offset_attr_object and is_volume_offset_attr):
                    volume_offset_attr = "{}.{}".format(is_volume_offset_attr_object,is_volume_offset_attr)

                    if cmds.objExists(volume_offset_attr):
                        output_input_cnt_data[volume_offset_attr] = "input2"

                volume_output_node, _ = self._create_node(
                    names=is_volume_output_node,
                    node_type="addDoubleLinear",
                    method_name=method_name,
                    cnt_source_dict=output_input_cnt_data
                )
                for axis in other_axis:
                    cmds.connectAttr("{}.output".format( volume_output_node),"{}.scale{}".format(work_jnt,axis),f=True)

        ik_handle = None

        ik_data = self.work_plan.get("ik_handle_data")
        

        if ik_data:

            is_ik_handle_name = ik_data.get("ik_name")
            is_ik_handle_type = ik_data.get("ik_type")
            is_start_joint = ik_data.get("start_joint")
            is_end_joint = ik_data.get("end_joint")
            is_twist_enable = ik_data.get("twist_enable")
            is_world_up_type = ik_data.get("world_up_type")
            is_forward_axis = ik_data.get("forward_axis")
            is_up_axis = ik_data.get("up_axis")

            is_up_vector1 = ik_data.get("up_vector1")
            is_up_vector2 = ik_data.get("up_vector2")

            is_world_up_object1 = ik_data.get("world_up_object1")
            is_world_up_object2 = ik_data.get("world_up_object2")

            if is_ik_handle_name and is_start_joint and is_end_joint:


                flag = {
                    "n" :  is_ik_handle_name,
                    "sj" : is_start_joint,
                    "ee" : is_end_joint,
                    "sol" : is_ik_handle_type,
                }
                if is_ik_handle_type == "ikSplineSolver":
                    flag.update({
                    "c": is_curve,
                    "ccv": False
                })

                ik_handle = cmds.ikHandle(**flag)
                ik_handle = ik_handle[0]

            if ik_handle and is_ik_handle_type == "ikSplineSolver" and is_twist_enable:
                if is_twist_enable:
                    cmds.setAttr(ik_handle + ".dTwistControlEnable" , is_twist_enable )
                if is_world_up_type is not None:
                    cmds.setAttr(ik_handle + ".dWorldUpType" , is_world_up_type )
                if is_forward_axis is not None:
                    cmds.setAttr(ik_handle + ".dForwardAxis" , is_forward_axis )
                if is_up_axis is not None:
                    cmds.setAttr(ik_handle + ".dWorldUpAxis" , is_up_axis )

                if is_up_vector1:
                    cmds.setAttr(ik_handle + ".dWorldUpVector" , *is_up_vector1  , type = "double3")
                if is_up_vector2:
                    cmds.setAttr(ik_handle + ".dWorldUpVectorEnd" , *is_up_vector2  , type = "double3")
                if is_world_up_object1:
                    cmds.connectAttr("{}.worldMatrix[0]" .format(is_world_up_object1) , "{}.dWorldUpMatrix" .format(ik_handle) ,f =1 )
                if is_world_up_object2:
                    cmds.connectAttr("{}.worldMatrix[0]" .format(is_world_up_object2) , "{}.dWorldUpMatrixEnd" .format(ik_handle) ,f =1 )

    def set_scale_default(self , names = None , scale_attr = ".scaleX", default_name = "scale_default"):
        """Stretch 기준 길이에 곱할 전역 Scale Plug를 등록한다.

        Args:
            names (str, optional): Scale 속성을 가진 Transform 노드 이름.
            scale_attr (str): 노드 이름 뒤에 붙일 Scale 속성 경로. 기본값은 .scaleX.
            default_name (str): 별도 기준 Transform을 생성할 때 사용할 이름.

        Returns:
            str or None: 사용한 Transform 노드 이름. 현재 구현에서는 ``names``를
            생략하면 새 노드를 만들지 않고 None을 반환한다.

        지정한 Plug가 없으면 ``default_name``의 Transform을 생성하고 그 Scale
        속성을 ``work_plan['scale_default']``에 저장한다.
        """

        scale_default = None
        if names and cmds.objExists(names + scale_attr):
            self._exist_object_raise(names , "set_scale_default" , False , True)
            scale_default = names
        else:
            scale_default = cmds.createNode("transform" , n =default_name  )

        self.work_plan["scale_default"] = scale_default + scale_attr
        return scale_default

    #------------------------------------------------------------------ helper method


    def _create_node(self , names , node_type , method_name  , set_value_dict = None , cnt_source_dict = None , cut_destination_dict = None):
        """Utility 노드를 생성하고 값 설정 및 입출력 연결을 일괄 처리한다.

        Args:
            names (str): 생성할 Maya 노드 이름.
            node_type (str): ``cmds.createNode``에 전달할 노드 타입.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            set_value_dict (dict, optional): ``속성: {'value': 값, 'type': 타입}``
                형식의 set_attr 계획. compound 값은 sequence로 전달한다.
            cnt_source_dict (dict, optional): ``외부 Source Plug: 새 노드 입력 속성``
                형식의 연결 계획.
            cut_destination_dict (dict, optional): ``새 노드 출력 속성: 외부
                Destination Plug`` 형식의 연결 계획.

        Returns:
            tuple: 생성된 노드 이름과 작업 결과 dictionary. 노드 생성 자체가
            실패하면 None을 반환한다.

        set_attr/connectAttr 실패는 결과의 ``error`` 목록에 기록하고 가능한 나머지
        작업을 계속한다. 연결에는 force 옵션을 사용하므로 기존 연결을 바꿀 수 있다.
        """
        node = None
        print_result = {
            "name" : None,
            "node_type" : None,
            "set_attr" : {},
            "sources" : {},
            "destinations" : {},
            "error" : []
        }

        self._exist_object_raise(names , method_name  , False , True)
        self._exist_object_raise(node_type , method_name , False , True)

        if set_value_dict and not isinstance( set_value_dict , dict ):
            raise ValueError(u"> bendManager.{} : set_value_dict {}는 dict 자료형이어야합니다. " )
        if cnt_source_dict and not isinstance( cnt_source_dict , dict ):
            raise ValueError(u"> bendManager.{} : cnt_source_dict {}는 dict 자료형이어야합니다. " )
        if cut_destination_dict and not isinstance( cut_destination_dict, dict ):
            raise ValueError(u"> bendManager.{} : cut_destination_dict {}는 dict 자료형이어야합니다. " )
        try:
            node = cmds.createNode( node_type , n =  names ) 
            print_result["name"] = node
            print_result["node_type"] = node_type

        except:
            node = None

        if node is None:
            return None

        compound_types = (
                "double2", "double3",
                "float2", "float3",
                "long2", "long3",
                "short2", "short3"
            )

        if set_value_dict:
            set_dict = {}
            for input_attr, attr_data in set_value_dict.items():
                try:
                    flags = {}
                    if not isinstance(attr_data, dict):
                        raise ValueError(
                            u"{} : dict 자료형이어야 합니다.".format(input_attr)
                        )
                    if "value" not in attr_data:
                        raise ValueError(
                            u"{} : set_value가 정의되지 않았습니다.".format(input_attr)
                        )

                    set_value = attr_data.get("value")
                    set_type = attr_data.get("type")

                    if set_type:
                        flags = {"type" : set_type}
                    key_data = "{}.{}".format(node, input_attr)

                    if set_type in compound_types:
                        cmds.setAttr(key_data, *set_value, **flags)
                    else:
                        cmds.setAttr(key_data, set_value, **flags)


                    set_dict[key_data] = set_value


                except Exception as e:
                    print ("> bendManager.{} : 오류 내용 {}" .format(method_name , e))
                    print_result["error"].append("> bendManager.{} : 오류 내용 {}\n".format(method_name, e) )
            print_result["set_attr"] = set_dict
            

        if cnt_source_dict:
            source_data = {}
            for source_obj_attr , node_attr in cnt_source_dict.items():
                try:
                    value_data = "{}.{}" .format(node, node_attr)
                    cmds.connectAttr(source_obj_attr , value_data ,f =1)
                    source_data[source_obj_attr ] = value_data
                except Exception as e:
                    print ("> bendManager.{} : 오류 내용 {}" .format(method_name , e))
                    print_result["error"].append("> bendManager.{} : 오류 내용 {}\n".format(method_name, e))
            print_result["sources"] = source_data

        if cut_destination_dict:
            destination_data = {}
            for output_attr , destination in cut_destination_dict.items():
                try:
                    key_out_data = "{}.{}".format(node , output_attr)
                    cmds.connectAttr(key_out_data , destination ,f =1)
                    destination_data[key_out_data] = destination
                except Exception as e:
                    print ("> bendManager.{} : 오류 내용 {}" .format(method_name , e))
                    print_result["error"].append("> bendManager.{} : 오류 내용 {}\n".format(method_name, e))
            print_result["destinations"] = destination_data

        return node , print_result


    def _set_custom_attr(self , item , attr_name, method_name  , min =0 , max = 10 , dict_paths = None):
        """사용자 double 속성을 생성 또는 편집하고 작업 계획에 기록한다.

        Args:
            item (str): 속성을 소유할 Maya 노드.
            attr_name (str): 속성 이름.
            method_name (str): 검증 오류에 표시할 호출 메서드 이름.
            min (float or None): 최소 제한. None이면 제한을 제거한다.
            max (float or None): 최대 제한. None이면 제한을 제거한다.
            dict_paths (str): ``work_plan``에서 값을 저장할 상위 키.

        기존 속성은 범위만 편집하며, 새 속성은 keyable double로 생성한다.
        """
            
        self._exist_object_raise(item , method_name)
        self._exist_object_raise( attr_name , method_name , False , True)
        is_dict_paths = dict_paths  in self.work_plan
        if not is_dict_paths:
            ref_data = self.work_plan.copy()
            ref_print = pprint.pformat(ref_data ,width=80)
            raise ValueError(u"> bendManager._set_custom_attr : {} 는 work_plan 데이터에 없습니다.\n> 참고 {}".format(dict_paths , ref_print) )

        if min and not isinstance(min ,(int , float)):
            raise ValueError(u"> bendManager._set_custom_attr : {} 는 min은 int, float 에 해당해야 합니다.")
        if max and not isinstance(max ,(int , float)):
            raise ValueError(u"> bendManager._set_custom_attr : {} 는 max은 int, float 에 해당해야 합니다.")

        
        if min is not None and max is not None:
            if min > max:
                raise ValueError(
                    u"> bendManager._set_custom_attr : min {} 이 max {} 보다 큽니다.".format(min, max)
                )


        is_attr = cmds.attributeQuery( attr_name ,node = item , ex =1 )
        #objectAttr = "{}.{}" .format(item , attr_name)
        edit_flag = {}


        if min is None:
            edit_flag.update({"hasMinValue" : False  })
        else:
            edit_flag.update({"hasMinValue" : True  , "min" : min})
        if max is None:
            edit_flag.update({"hasMaxValue" : False  })
        else:
            edit_flag.update({"hasMaxValue" : True  , "max" : max})
        if is_attr:
            edit_flag.update({"e" : True})
            cmds.addAttr( "{}.{}".format(item, attr_name) ,**edit_flag )

        else:
            edit_flag.update({ "ln" : attr_name , "at" :"double" , "k" : True })
            cmds.addAttr( item , **edit_flag)

        self._input_dict_value(self.work_plan , item , paths = [dict_paths , "object"])
        self._input_dict_value(self.work_plan , attr_name , paths = [dict_paths , "attr_name"])
        self._input_dict_value(self.work_plan , min , paths = [dict_paths , "min"])
        self._input_dict_value(self.work_plan , max , paths = [dict_paths , "max"])



    def _get_dict_value(self , dict_data  , paths=None):
        """중첩 dictionary에서 경로를 따라 값을 안전하게 조회한다.

        Args:
            dict_data (dict): 조회할 최상위 dictionary.
            paths (list or tuple): 순서대로 따라갈 키 목록.

        Returns:
            object or None: 찾은 값. 자료형이 잘못되거나 경로가 없으면 None.
            빈 경로를 전달하면 입력 dictionary 자체를 반환한다.
        """
        if not isinstance(dict_data, dict):
            return None
        if paths is None:
            paths = []
        if not isinstance(paths, (tuple, list)):
            return None

        dict_value = dict_data
        for path in paths:
            if not isinstance(dict_value, dict):
                return None
            if path not in dict_value:
                return None
            dict_value = dict_value[path]

        return dict_value   

    def _input_dict_value(self , dict_data , item , paths = None):
        """중첩 dictionary 경로를 만들고 마지막 키에 값을 저장한다.

        Args:
            dict_data (dict): 수정할 최상위 dictionary.
            item (object): 마지막 키에 저장할 값.
            paths (list or tuple): 하나 이상의 키로 구성된 저장 경로.

        Returns:
            dict or None: 수정된 dictionary. 입력 자료형이 잘못되면 None.

        중간 키가 없으면 dictionary를 생성하며, 기존 중간 값이 dictionary가
        아니면 데이터 구조를 덮어쓰지 않고 ``ValueError``를 발생시킨다.
        """
        if not isinstance(dict_data, dict):
            return None
        if paths is None:
            paths = []
        if not isinstance(paths, (tuple, list)):
            return None

        dict_path = dict_data
        for path in paths[:-1]:
            if path not in dict_path:
                dict_path[path] = {}

            if not isinstance(dict_path[path], dict):
                raise ValueError(
                    u"> bendManager._input_dict_value : {} 는 dict 타입이 아닙니다.".format(path)
                )

            dict_path = dict_path[path]


        dict_path[paths[-1]] = item
        if not paths:
            return None
        return dict_data
        


    def _get_minus_axis(self , value):
        """숫자의 방향을 1 또는 -1 부호 값으로 변환한다.

        Args:
            value (int or float): 방향을 판별할 숫자.

        Returns:
            int: 음수이면 -1, 0 또는 양수이면 1.

        Raises:
            ValueError: 숫자가 아닌 값이 전달된 경우.
        """
        if not isinstance(value , (int,float)):
            raise ValueError(u"> bendManager._get_minus_axis : {} 는 float , int 타입만 가능합니다.".format(value)) 
        return_value = 1
        if value < 0:
            return_value = -1

        return return_value

    def _validate_vector(self , value , method_name , names):
        """입력값이 숫자 세 개로 구성된 Vector인지 검증한다.

        Args:
            value (list or tuple): 검사할 Vector 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            names (str): 오류 메시지에 표시할 인자 이름.

        Raises:
            ValueError: list 또는 tuple이 아니거나, 길이가 3이 아니거나,
                bool을 제외한 숫자가 아닌 요소를 포함한 경우.
        """

        if not isinstance(value , (list , tuple)):
            raise ValueError(u"> bendManager.{} : {} 는 list, tuple 이어야합니다." .format(method_name , names))

        if not len(value) == 3:
            raise ValueError(u"> bendManager.{} : {} 는 자료형 길이가 3이어야합니다. 현재 길이 {}.".format(method_name , names , len(value))  )

        if not all(isinstance(element , (int , float)) and not isinstance(element , bool) for element in value  ):
            raise ValueError(u"> bendManager.{} : {} 에 있는 모든 요소는 int , float 이어야합니다.".format(method_name , names))
        
        
        

    

    def _joint_raise(self , joint , method_name , check_registered=True):
        """Joint 존재 여부, 노드 타입과 등록 상태를 검증한다.

        Args:
            joint (str): 검사할 Maya 노드 이름.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            check_registered (bool): True이면 ``work_joints`` 등록 여부도 확인한다.

        Raises:
            ValueError: 노드가 없거나 Joint가 아니거나 등록되지 않은 경우.
        """
        if not cmds.objExists(joint ):
            raise ValueError(u"> bendManager.{} : {} 는 존재하지않습니다." .format(method_name,joint))
        if not cmds.objectType(joint) == "joint":
            raise ValueError(u"> bendManager.{} : {} 는 joint 타입이 아닙니다." .format(method_name,joint))
        if check_registered and joint not in self.work_joints:
            raise ValueError(u"> bendManager.{} : {} 는 work_joints 변수에 등록되지않았습니다. define_joint메서드를 통해 먼저 정의하십시오.".format(method_name , joint))

    def _exist_object_raise(self , item,  method_name , check_exist = True , check_str = True):
        """입력값의 문자열 여부와 Maya 객체 존재 여부를 선택적으로 검증한다.

        Args:
            item (object): 검사할 노드 이름, Plug 또는 일반 문자열.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            check_exist (bool): True이면 ``cmds.objExists`` 검사를 수행한다.
            check_str (bool): True이면 문자열 자료형인지 확인한다.

        Raises:
            ValueError: 활성화된 검사 조건을 만족하지 못한 경우.
        """

        if check_str:
            if not isinstance(item, self.string_type):
                raise ValueError(u"> bendManager.{} : {} 는 문자열 이어야합니다.."  .format(method_name,item))
        if check_exist:
            if not cmds.objExists(item ):
                raise ValueError(u"> bendManager.{} : {} 는 존재하지않습니다." .format(method_name,item))
        


    def _create_distance(self, names ,  start_object_n_attr , end_object_n_attr):
        """두 position Plug 사이의 거리를 측정하는 노드를 생성한다.

        Args:
            names (str): 생성할 distanceBetween 노드 이름.
            start_object_n_attr (str): point1에 연결할 시작 Plug.
            end_object_n_attr (str): point2에 연결할 종료 Plug.

        Returns:
            str: 생성된 distanceBetween 노드 이름.

        두 Plug는 생성 전에 존재 여부를 검사하며 연결에는 force 옵션을 사용한다.
        """
        self._exist_object_raise(names , "_create_distance" , False , True)
        for x in [start_object_n_attr , end_object_n_attr ]:
            if not cmds.objExists(x):
                raise ValueError(u"> bendManager._create_distance : {} 는 존재하지않습니다." .format(x))

        node_flag = {}
        if isinstance(names, self.string_type):
            node_flag["n"] = names
        node = cmds.createNode("distanceBetween" , **node_flag)
        cmds.connectAttr(start_object_n_attr , node + ".point1" ,f =1)
        cmds.connectAttr(end_object_n_attr , node + ".point2" ,f =1)

        return node



    def _create_pocif(self , names, target_object , parameter , curve_object , turn_on_percentage=True ):
        """커브의 지정 파라미터 위치를 출력하는 POCI 노드를 생성한다.

        Args:
            names (str): 생성할 pointOnCurveInfo 노드 이름.
            target_object (str): 존재 여부를 검증할 대상 객체.
            parameter (float): 설정할 커브 파라미터.
            curve_object (str): NURBS curve Transform 또는 Shape.
            turn_on_percentage (bool): True이면 0~1 정규화 파라미터를 사용한다.

        Returns:
            str: 생성된 pointOnCurveInfo 노드 이름.
        """
        self._exist_object_raise(names , "_create_pocif" , False , True)
        self._exist_object_raise(target_object , "_create_pocif")
        if not isinstance(parameter , (int , float)):
            raise ValueError(u"> bendManager._create_pocif : parameter {} 는 int , float 타입이 아닙니다.")
        if self._define_shape(curve_object) is None:
            raise ValueError(u"> bendManager._create_pocif : curve_object {} 는 존재하지 않거나 curve가 아닙니다.")

        
        pocif_dict = {}
        if isinstance(names, self.string_type):
            pocif_dict["n"] = names
        #parameter = self._get_param(target_object , curve_object , turn_on_percentage)
        node = cmds.createNode('pointOnCurveInfo', **pocif_dict)
        
        cmds.setAttr(node + ".turnOnPercentage" , turn_on_percentage )
        cmds.setAttr(node + ".parameter" , parameter)

        cmds.connectAttr(self._define_shape(curve_object) + ".worldSpace[0]" , node + ".inputCurve" , f=1 )
        return node


    def _get_param(self ,target_object , curve_object , normalized= False ):
        """객체 월드 위치에 가장 가까운 커브 파라미터를 계산한다.

        Args:
            target_object (str): 위치를 조회할 Maya 객체.
            curve_object (str): 검색할 NURBS curve Transform 또는 Shape.
            normalized (bool): True이면 커브의 min/max 범위를 0~1로 정규화한다.

        Returns:
            float: 최근접 커브 파라미터.

        계산용 nearestPointOnCurve 노드는 임시로 생성하며 성공 또는 실패와
        관계없이 finally 블록에서 삭제한다.
        """
        self._exist_object_raise(target_object , "_get_param")
        if self._define_shape(curve_object) is None:
            raise ValueError(u"> bendManager._get_param : {} 는 존재하지 않거나 curve가 아닙니다.".format(curve_object))
        
        get_parameter = None
        curve = self._define_shape(curve_object)
        

        
        get_pos = cmds.xform(target_object , ws =1 , q =1 , t =1)
        nearest_node = cmds.createNode("nearestPointOnCurve" )
        try:
            
            cmds.setAttr(nearest_node + ".inPosition", get_pos[0], get_pos[1], get_pos[2], type="double3")
            cmds.connectAttr( curve + ".worldSpace[0]" ,nearest_node + ".inputCurve" , f=1 )
            get_parameter = cmds.getAttr(nearest_node + ".parameter")
            if normalized:
                min_parameter = cmds.getAttr( curve +   ".minValue")
                max_parameter = cmds.getAttr( curve +   ".maxValue")
                param_range = max_parameter -min_parameter
                if abs(param_range) < 1e-10: #1e-10 =  0.0000000001
                        raise ValueError(u"> bendManager._get_param : 유효하지 않은 커브 파라미터 범위입니다.")

                get_parameter = (get_parameter - min_parameter) / param_range

        finally:
            if cmds.objExists(nearest_node):
                cmds.delete(nearest_node)

        return get_parameter


    def _define_shape(self , item , obj_type ="nurbsCurve" ):
        """입력 노드에서 지정 타입의 non-intermediate Shape을 찾는다.

        Args:
            item (str): Shape 자체 또는 Shape을 소유한 Transform 이름.
            obj_type (str): 찾을 Maya 노드 타입. 기본값은 nurbsCurve.

        Returns:
            str or None: 조건에 맞는 첫 번째 Shape의 전체 경로 또는 None.
        """
        if not cmds.objExists(item):
            return None

        # item 자체가 nurbsCurve shape인 경우
        if cmds.nodeType(item) == obj_type:
            return item
        shapes = cmds.listRelatives(item, s=True, ni=True, f=True) or []
        
        for shape in shapes:
            if cmds.nodeType(shape) == obj_type:
                return shape

        return None


    def _create_curve(self , cv_list, degree=3, curve_name=None, keep_range=False):
        """3차원 좌표 목록으로 NURBS 커브를 만들고 지정 차수로 리빌드한다.

        Args:
            cv_list (list): ``[(x, y, z), ...]`` 형식의 CV 좌표 목록.
            degree (int): 최종 커브 차수. CV 수는 최소 ``degree + 1``이어야 한다.
            curve_name (str, optional): 생성할 커브 Transform 이름.
            keep_range (bool): 리빌드할 때 기존 파라미터 범위를 유지할지 여부.

        Returns:
            str: 생성된 NURBS curve Transform 이름.

        생성된 커브 Shape은 즉시 ``work_plan['curve']``에 등록된다. degree가
        1 이하인 경우 Control Point를 유지하고, 그보다 크면 리빌드한다.
        """
        if len(cv_list) < degree + 1:
            raise ValueError( u"> bendManager._create_curve : CV 개수가 degree에 비해 부족합니다.")
        



        attrs_dict = {"n": curve_name} if curve_name else {}
        spans = len(cv_list) - degree
        curve_itrm = cmds.curve(p=cv_list, d=1, **attrs_dict)
        keep_control_points = (degree <= 1)
        curve = cmds.rebuildCurve(curve_itrm, d=degree, s=spans, kcp=keep_control_points, kr=keep_range, rpo=1, ch=0)[0]
        self.work_plan["curve"] = self._define_shape(curve)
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
curves = bendManager._create_curve(pos ,3 , None )

bendManager.define_curve(curves)

bendManager.set_scale_default("L_hip_scaleDefault")
bendManager.set_stretch_attr(first_joint , "stretch" , "L_stretchAttr_bend_setRange" , 0 , 1)
bendManager.set_volume_attr(first_joint , "volume" , "L_volumeAttr_bend_setRenge" , 0 ,1 )
bendManager.set_volume_offset_attr(first_joint , "volumeOffset")

for i, jnt in enumerate(selects):
    matchs = None
    search = pattern.search(jnt)
    if search:
        matchs = search.group()
        print (matchs)

    if matchs is None:
        continue

    bendManager.define_joint(jnt)
    bendManager.set_joint_axis_plan(jnt , "Y" , [ "X" , "Z"])
    bendManager.set_joint_length_plan(jnt )
    bendManager.set_joint_point_on_curve_info_plan(jnt , matchs + "_pointOnCurveinfo")
    if not i == 0:
            bendManager.set_joint_ratio_plan(
                jnt , 
                matchs + "_scaling_multiplyDivide",
                matchs + "_ratio_multiplyDivide",
                matchs + "_output_multDoubleLinear",
                matchs + "_distance",
                matchs + "_stretch_blendColor"
            )
    
    if 0 <  i < len(selects)-1:
        bendManager.set_joint_volume_plan(
            jnt ,
            matchs + "_volume_div_multiplyDivide",
            matchs + "_volume_power_multiplyDivide",
            matchs + "_volume_output_addDoubleLinear",
            matchs + "_volume_blendColor"
        )

bendManager.check_data()
bendManager.build()





'''
