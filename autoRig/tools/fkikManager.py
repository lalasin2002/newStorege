
# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import maya.api.OpenMaya as om
import maya.cmds as cmds
import os,sys , pprint , copy


class fkManager():
    """FK 조인트의 컨트롤, constraint, attribute 연결을 계획하고 생성한다.

    각 설정 메서드는 Maya 씬을 즉시 수정하지 않고 ``work_plan``에 작업 내용을
    기록한다. 모든 설정이 끝난 뒤 :meth:`build`를 호출하면 계획을 검증하고
    constraint와 attribute 연결을 생성한다.

    Example:
        기본 parent_constraint FK 구성::

            manager = fkManager()
            manager.define_joint("L_arm_JNT")
            manager.define_ctrl("L_arm_CTRL", "L_arm_JNT")
            manager.define_parent_constraint("L_arm_JNT")
            manager.build()

        constraint 대신 직접 attribute를 연결할 수도 있다::

            manager = fkManager()
            manager.define_joint("L_arm_JNT")
            manager.define_ctrl("L_arm_CTRL", "L_arm_JNT")
            manager.set_source_connect_data(
                "L_arm_JNT",
                [("L_arm_CTRL.scaleX", "scaleX")]
            )
            manager.build()
    """

    def __init__(self):
        """빈 FK 작업 계획과 Python 버전별 문자열 타입 정보를 초기화한다."""

        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str

        self.work_plan = {}
        self.detail_plan = {
            "joint" : None,
            "ctrl" : None,
            # "index" : None,  #un_used
            "parent_constraint" : None,
            "point_constraint" : None,
            "orient_constraint" : None,
            "scale_constraint" : None,
            "parent_constraint_maintain_offset" : None,
            "point_constraint_maintain_offset" : None,
            "orient_constraint_maintain_offset" : None,
            "scale_constraint_maintain_offset" : None,
            "source_connect_data" : []
        }

    def define_joint(self , jnt , index = None):  #un_used: index
        """작업 대상 joint를 ``work_plan``에 등록한다.

        이미 등록된 joint를 다시 전달하면 해당 joint의 기본 데이터는 유지되고
        joint 정보만 갱신된다.

        Args:
            jnt (str): 등록할 Maya joint 이름.
            index (int, optional): 현재 사용하지 않는 인자. 기존 호출 호환성을
                위해 남겨 두었다.

        Raises:
            ValueError: ``jnt``가 존재하지 않거나 joint 타입이 아닌 경우.

        Example:
            >>> manager.define_joint("L_arm_JNT")
        """

        method_name = "define_joint"
        self._joint_raise(jnt , method_name , False)

        #un_used
        # if index is not None:
        #     if isinstance(index, bool) or not isinstance(index, int):
        #         raise ValueError(u"> fkManager.{} : index 입력에는 int만 적용됩니다.".format(method_name))
        #     if index < 0:
        #         raise ValueError(u"> fkManager.{} : index는 0 이상이어야 합니다." .format(method_name))

        exist_jnt_in_plan = self.work_plan.get(jnt)
        #un_used
        # if index is None:
        #     index = self._query_index()
    
        data = {
            "joint" : jnt,
            # "index" : index  #un_used
        }
        

        if exist_jnt_in_plan:
            self.work_plan[jnt].update(data)
        else:
            copy_data = self._create_detail_plan()
            copy_data.update(data)
            self.work_plan[jnt] = copy_data

    def define_ctrl(self , ctrl , jnt ):
        """등록된 joint에 사용할 FK control을 지정한다.

        Args:
            ctrl (str): joint를 구동할 Maya 오브젝트 이름.
            jnt (str): :meth:`define_joint`로 먼저 등록한 joint 이름.

        Raises:
            ValueError: joint가 등록되지 않았거나 ``ctrl``이 존재하지 않는 경우.

        Example:
            >>> manager.define_joint("L_arm_JNT")
            >>> manager.define_ctrl("L_arm_CTRL", "L_arm_JNT")
        """

        method_name = "define_ctrl"

        self._joint_raise(jnt , method_name , True)
        self._exist_object_raise(ctrl , method_name , True , True)
        exist_jnt_in_plan = self.work_plan.get(jnt)

        data = {
            "ctrl" : ctrl
        }

        self.work_plan[jnt].update(data)

    def define_parent_constraint(self , jnt ,apply = True , maintain_offset = True , ctrl = None):
        """joint에 parent_constraint를 생성하도록 계획한다.

        parent_constraint는 translate와 rotate를 함께 구동한다. 같은 joint에
        point_constraint 또는 orient_constraint를 함께 계획하면
        :meth:`check_plan`에서 충돌로 처리된다.

        Args:
            jnt (str): 등록된 joint 이름.
            apply (bool): True이면 build 시 constraint를 생성한다.
            maintain_offset (bool): constraint의 maintain offset(``mo``) 값.
            ctrl (str, optional): 사용할 control. 전달하면 ``define_ctrl``도 함께
                실행한다.

        Raises:
            ValueError: joint가 등록되지 않았거나 bool 인자가 잘못된 경우.

        Example:
            >>> manager.define_parent_constraint(
            ...     "L_arm_JNT", maintain_offset=True, ctrl="L_arm_CTRL"
            ... )
        """

        method_name = "define_parent_constraint"
        self._joint_raise(jnt , method_name , True)

        self._bool_raise(apply , method_name)
        self._bool_raise(maintain_offset  , method_name)

        data = {
            "parent_constraint" : apply ,
            "parent_constraint_maintain_offset" : maintain_offset
        }

        if ctrl:
            self.define_ctrl(ctrl , jnt)
        self.work_plan[jnt].update(data)


    def define_point_constraint(self , jnt , apply = True , maintain_offset = True , ctrl = None):
        """joint에 point_constraint를 생성하도록 계획한다.

        Args:
            jnt (str): 등록된 joint 이름.
            apply (bool): True이면 build 시 constraint를 생성한다.
            maintain_offset (bool): constraint의 maintain offset(``mo``) 값.
            ctrl (str, optional): 사용할 control. 전달하면 ``define_ctrl``도 함께
                실행한다.

        Raises:
            ValueError: joint가 등록되지 않았거나 bool 인자가 잘못된 경우.

        Example:
            >>> manager.define_point_constraint("L_arm_JNT", ctrl="L_arm_CTRL")
        """

        method_name = "define_point_constraint"
        self._joint_raise(jnt , method_name , True)
        
        self._bool_raise(apply , method_name)
        self._bool_raise(maintain_offset  , method_name)

        data = {
            "point_constraint" : apply ,
            "point_constraint_maintain_offset" : maintain_offset
        }

        if ctrl:
            self.define_ctrl(ctrl , jnt)
        self.work_plan[jnt].update(data)

    def define_orient_constraint(self , jnt , apply = True , maintain_offset = True , ctrl = None):
        """joint에 orient_constraint를 생성하도록 계획한다.

        Args:
            jnt (str): 등록된 joint 이름.
            apply (bool): True이면 build 시 constraint를 생성한다.
            maintain_offset (bool): constraint의 maintain offset(``mo``) 값.
            ctrl (str, optional): 사용할 control. 전달하면 ``define_ctrl``도 함께
                실행한다.

        Raises:
            ValueError: joint가 등록되지 않았거나 bool 인자가 잘못된 경우.

        Example:
            >>> manager.define_orient_constraint("L_arm_JNT", ctrl="L_arm_CTRL")
        """

        method_name = "define_orient_constraint"
        self._joint_raise(jnt , method_name , True)
        
        self._bool_raise(apply , method_name)
        self._bool_raise(maintain_offset  , method_name)

        data = {
            "orient_constraint" : apply ,
            "orient_constraint_maintain_offset" : maintain_offset
        }

        if ctrl:
            self.define_ctrl(ctrl , jnt)
        self.work_plan[jnt].update(data)

    def define_scale_constraint(self , jnt , apply = True , maintain_offset = True , ctrl = None):
        """joint에 scale_constraint를 생성하도록 계획한다.

        Args:
            jnt (str): 등록된 joint 이름.
            apply (bool): True이면 build 시 constraint를 생성한다.
            maintain_offset (bool): constraint의 maintain offset(``mo``) 값.
            ctrl (str, optional): 사용할 control. 전달하면 ``define_ctrl``도 함께
                실행한다.

        Raises:
            ValueError: joint가 등록되지 않았거나 bool 인자가 잘못된 경우.

        Example:
            >>> manager.define_scale_constraint("L_arm_JNT", ctrl="L_arm_CTRL")
        """

        method_name = "define_scale_constraint"
        self._joint_raise(jnt , method_name , True)
        
        self._bool_raise(apply , method_name)
        self._bool_raise(maintain_offset  , method_name)

        data = {
            "scale_constraint" : apply ,
            "scale_constraint_maintain_offset" : maintain_offset
        }

        if ctrl:
            self.define_ctrl(ctrl , jnt)
        self.work_plan[jnt].update(data)

    def set_source_connect_data(self , jnt , input_connects):
        """source plug와 joint attribute의 직접 연결 계획을 등록한다.

        ``input_connects``의 각 튜플은 ``(source_plug, destination_attr)`` 형식이다.
        destination은 전체 plug가 아니라 ``jnt``에 속한 attribute 이름만 받는다.
        build 시 ``jnt.destination_attr`` 형태로 조합하여 ``connectAttr``한다.

        Args:
            jnt (str): :meth:`define_joint`로 등록한 joint 이름.
            input_connects (list[tuple[str, str]]): source plug와 destination attribute
                이름의 튜플 목록.

        Raises:
            ValueError: joint가 등록되지 않았거나 입력 구조가 올바르지 않은 경우.
                실제 plug의 존재 여부와 기존 연결 충돌은 :meth:`check_plan`에서
                검증한다.

        Example:
            >>> manager.set_source_connect_data(
            ...     "L_arm_JNT",
            ...     [
            ...         ("L_arm_CTRL.scaleX", "scaleX"),
            ...         ("L_arm_CTRL.scaleY", "scaleY"),
            ...     ]
            ... )
        """

        method_name = "set_source_connect_data"
        self._joint_raise(jnt , method_name , True)

        if not isinstance(input_connects , list):
            raise ValueError(u"> fkManager.{} : input_connects 는 list이어야합니다.".format(method_name) .format(method_name))

        check_tuple_element = all(isinstance(element , tuple) and len(element) == 2 for element in input_connects )
        if check_tuple_element is False:
            raise ValueError(u"> fkManager.{} : input_connects 의 tuple element는 tuple 이어야하며 , 크기는 2이어야합니다.".format(method_name))
        
        check_element_string_in_tuple = all( isinstance(element , self.string_type) for tuple_data in input_connects for element in  tuple_data )
        if check_element_string_in_tuple is False:
            raise ValueError(u"> fkManager.{} : input_connects의 최종 element는 string 타입이여야합니다.".format(method_name))


        self.work_plan[jnt]["source_connect_data"] = input_connects
        

    def check_plan(self):
        """현재 ``work_plan``이 안전하게 build 가능한지 검사한다.

        다음 항목을 검사한다.

        * 작업 계획과 등록된 joint/control의 존재 여부
        * 기존 translate, rotate, scale 입력 연결과 constraint의 충돌
        * parent_constraint와 point/orient_constraint의 중복 계획
        * 직접 연결할 source/destination plug의 존재 여부
        * 직접 연결 destination의 중복과 기존 입력 연결
        * 직접 연결과 constraint가 같은 채널을 구동하는지 여부

        Returns:
            None: 모든 검사를 통과하면 예외 없이 종료한다.

        Raises:
            ValueError: 작업 계획이 없거나 위 검사 중 하나라도 실패한 경우.

        Example:
            >>> manager.check_plan()
        """

        method_name = "check_plan"
        # check_attrs = [".translate" , ".rotate" , ".scale"]

        if not self.work_plan:
            raise ValueError(u"> fkManager.{} : 작업계획이 없습니다. ".format(method_name))

        for jnt , data in self.work_plan.items():
            joint = data.get("joint")
            ctrl = data.get("ctrl")
            exist_jnt = bool(joint) and cmds.objExists(joint)
            exist_ctrl = bool(ctrl) and cmds.objExists(ctrl)

            is_parent = data.get("parent_constraint")
            is_point = data.get("point_constraint")
            is_orient = data.get("orient_constraint" )
            is_scale = data.get("scale_constraint")
            is_connects = data.get("source_connect_data")

            if exist_jnt is False:
                raise ValueError(u"> fkManager.{} : {} 지정된 조인트 가 없습니다.".format(method_name ,data.get("joint") ))
            if exist_ctrl is False:
                raise ValueError(u"> fkManager.{} : {} - {} 지정된 오브젝트가 없습니다.".format(method_name ,jnt , data.get("ctrl") ))

            # source_data = cmds.listConnections(joint, s=1, d=0, p=1, c=1)

            check_translate = self._has_incoming_connection(joint , ["translate" , "translateX" , "translateY" , "translateZ"])
            check_rotate = self._has_incoming_connection(joint , ["rotate" , "rotateX" , "rotateY" , "rotateZ"])
            check_scale = self._has_incoming_connection(joint , ["scale" , "scaleX" , "scaleY" , "scaleZ"])

            # connect_check
            if is_parent and (check_translate or check_rotate):
                raise ValueError(
                    u"> fkManager.{} : {} - parent_constraint 작업에 충돌이 있습니다. \n     > source_translate : {}\n>      >source_rotate : {}" .format(method_name , jnt , check_translate , check_rotate) )
            if is_point and check_translate:
                raise ValueError(
                    u"> fkManager.{} : {} - point_constraint 작업에 충돌이 있습니다. \n     > source_translate : {}" .format(method_name , jnt ,check_translate )
                )
            if is_orient and check_rotate:
                raise ValueError(
                    u"> fkManager.{} : {} - orient_constraint 작업에 충돌이 있습니다.\n      > source_rotate : {}" .format(method_name , jnt , check_rotate)
                )
            if is_scale and check_scale:
                raise ValueError(
                    u"> fkManager.{} : {} - scale_constraint 작업에 충돌이 있습니다.\n      > source_scale : {}" .format(method_name , jnt , check_scale)
                )

            # constraint_check
            if is_parent and (is_orient or is_point):
                raise ValueError(
                    u"> fkManager.{} : {} - parent_constraint 작업에 point/orient_constraint 과 같이 사용할수 없습니다."
                    u"\n      > point_constraint : {}"
                    u"\n      > orient_constraint : {}".format(method_name , jnt , is_point , is_orient)
                )

            if is_connects:
                translate_attrs = {"translate", "translateX", "translateY", "translateZ", "t", "tx", "ty", "tz"}
                rotate_attrs = {"rotate", "rotateX", "rotateY", "rotateZ", "r", "rx", "ry", "rz"}
                scale_attrs = {"scale", "scaleX", "scaleY", "scaleZ", "s", "sx", "sy", "sz"}
                planned_destinations = set()

                for input_source , destination_attr in is_connects:

                    jnt_attr = "{}.{}" .format(joint , destination_attr)
                    is_source_plug = isinstance(input_source, self.string_type) and "." in input_source
                    exist_source = is_source_plug and cmds.objExists(input_source)
                    exist_jnt_attr = cmds.objExists(jnt_attr  )

                    if exist_source == False:
                        raise ValueError("> fkManager.{} : {} - source plug {} 가 존재하지 않습니다." .format(method_name , joint , input_source ))
                    if exist_jnt_attr == False:
                        raise ValueError("> fkManager.{} : {} - destination의 {} 가 존재하지 않습니다." .format(method_name , joint , jnt_attr  ))

                    if jnt_attr in planned_destinations:
                        raise ValueError("> fkManager.{} : {} - destination {} 에 중복된 연결 계획이 있습니다.".format(method_name, joint, jnt_attr))
                    planned_destinations.add(jnt_attr)

                    incoming_source = cmds.listConnections(jnt_attr, source=True, destination=False, plugs=True) or []
                    if incoming_source:
                        raise ValueError("> fkManager.{} : {} - destination {} 에 이미 연결이 있습니다. {}".format(method_name, joint, jnt_attr, incoming_source))

                    destination_leaf = destination_attr.rsplit(".", 1)[-1]
                    if is_parent and (destination_leaf in translate_attrs or destination_leaf in rotate_attrs):
                        raise ValueError("> fkManager.{} : {} - {} 연결이 parent_constraint 작업과 충돌합니다.".format(method_name, joint, jnt_attr))
                    if is_point and destination_leaf in translate_attrs:
                        raise ValueError("> fkManager.{} : {} - {} 연결이 point_constraint 작업과 충돌합니다.".format(method_name, joint, jnt_attr))
                    if is_orient and destination_leaf in rotate_attrs:
                        raise ValueError("> fkManager.{} : {} - {} 연결이 orient_constraint 작업과 충돌합니다.".format(method_name, joint, jnt_attr))
                    if is_scale and destination_leaf in scale_attrs:
                        raise ValueError("> fkManager.{} : {} - {} 연결이 scale_constraint 작업과 충돌합니다.".format(method_name, joint, jnt_attr))

    def build(self):
        """작업 계획을 검증하고 Maya 씬에 FK 구동 관계를 생성한다.

        먼저 :meth:`check_plan`을 호출한다. 검증을 통과하면 각 joint에 설정된
        parent/point/orient/scale constraint를 생성하고, ``source_connect_data``의
        attribute 연결을 수행한다.

        Returns:
            None

        Raises:
            ValueError: 계획 검증에 실패하거나 ``connectAttr`` 실행 중 오류가
                발생한 경우.

        Example:
            >>> manager = fkManager()
            >>> manager.define_joint("L_arm_JNT")
            >>> manager.define_parent_constraint(
            ...     "L_arm_JNT", ctrl="L_arm_CTRL"
            ... )
            >>> manager.build()
        """

        method_name = "build"
        self.check_plan()

        for jnt , detail_plan in self.work_plan.items():

            ctrl = detail_plan.get("ctrl")

            is_parent = detail_plan.get("parent_constraint")
            is_point = detail_plan.get("point_constraint")
            is_orient = detail_plan.get("orient_constraint" )
            is_scale = detail_plan.get("scale_constraint")
            is_connects = detail_plan.get("source_connect_data")

            parent_maintain_offset = detail_plan.get("parent_constraint_maintain_offset")
            point_maintain_offset = detail_plan.get("point_constraint_maintain_offset" )
            rotate_maintain_offset = detail_plan.get("orient_constraint_maintain_offset")
            scale_maintain_offset = detail_plan.get("scale_constraint_maintain_offset")

            if is_parent:
                cmds.parentConstraint(ctrl , jnt , mo = parent_maintain_offset)
            if is_point:
                cmds.pointConstraint(ctrl , jnt , mo =  point_maintain_offset)
            if is_orient:
                cmds.orientConstraint(ctrl , jnt , mo = rotate_maintain_offset)
            if is_scale:
                cmds.scaleConstraint(ctrl , jnt , mo = scale_maintain_offset)

            if is_connects:
                for source , attr in is_connects:
                    detination = "{}.{}" .format(jnt, attr)

                    try:
                        cmds.connectAttr(source , detination , f= 1)
                    except Exception as e:
                        raise ValueError (u"> fkManager.{} : {} - 오류 내용 \n     > {}" .format(method_name , jnt , e))
                        

    #--------------------------------------------helper

    def _has_incoming_connection(self, node, attrs):
        """지정 attribute 중 하나에 들어오는 연결이 있는지 반환한다.

        Args:
            node (str): 검사할 Maya 노드 이름.
            attrs (list[str]): 노드에서 검사할 attribute 이름 목록.

        Returns:
            bool: 하나 이상의 incoming connection이 있으면 True.
        """

        return any(cmds.listConnections("{}.{}".format(node, attr),source=True, destination=False)for attr in attrs)
    def _create_detail_plan(self ):
        """joint 하나에 사용할 기본 작업 계획 딕셔너리를 생성한다.

        Returns:
            dict: constraint와 직접 연결 설정이 초기화된 새 계획 데이터.
        """

        detail_plan = {
                    "joint" : None,
                    "ctrl" : None,
                    # "index" : None,  #un_used
                    "parent_constraint" : None,
                    "point_constraint" : None,
                    "orient_constraint" : None,
                    "scale_constraint" : None,
                    "parent_constraint_maintain_offset" : None,
                    "point_constraint_maintain_offset" : None,
                    "orient_constraint_maintain_offset" : None,
                    "scale_constraint_maintain_offset" : None,
                    "source_connect_data" : []
                }

        return detail_plan

    #un_used
    def _query_index(self):
        """사용하지 않는 인덱스 중 가장 작은 값을 찾는다.

        Note:
            현재 인덱스 기능은 ``#un_used`` 상태이며 이 메서드는 호출되지 않는다.

        Returns:
            int: 사용되지 않은 최소 인덱스.
        """

        used_indices ={ data.get("index") for data in self.work_plan.values() if data.get("index") is not None}
        index = 0
        while index in used_indices:
            index += 1
        return index



    def _bool_raise(self , names , method_name):
        """입력값이 정확한 bool 타입인지 검사한다.

        Args:
            names (object): 검사할 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Raises:
            ValueError: 입력값이 bool 타입이 아닌 경우.
        """

        if not isinstance(names , bool):
            raise ValueError(u"> fkManager.{} : {} 입력은 True , False 만 가능합니다." .format(method_name , names))

        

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
            raise ValueError(u"> fkManager.{} : {} 는 존재하지않습니다." .format(method_name,joint))
        if not cmds.objectType(joint) == "joint":
            raise ValueError(u"> fkManager.{} : {} 는 joint 타입이 아닙니다." .format(method_name,joint))
        if check_registered and joint not in self.work_plan:
            raise ValueError(u"> fkManager.{} : {} 는 work_joints 변수에 등록되지않았습니다. define_joint메서드를 통해 먼저 정의하십시오.".format(method_name , joint))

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
                raise ValueError(u"> fkManager.{} : {} 는 문자열 이어야합니다.."  .format(method_name,item))
        if check_exist:
            if not cmds.objExists(item ):
                raise ValueError(u"> fkManager.{} : {} 는 존재하지않습니다." .format(method_name,item))
        


class ikManager():
    def __init__(self):
        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str


        self.axis = ["X" , "Y" , "Z" , "x" , "y" , "z"]
        self.work_plan = {
            "scale_default" : None,
            "pv_point" : {
                "name" : None,
                "pv_constraint" : None
            },
            "ctrl" : None ,
            "ik_handles" : {},
            "joints" : {},
            "stretch_switch_attr" : {
                "object" : None,
                "attr_name" : None,
                "min" : None,
                "max" :  None,
                "set_range_node" : None
                
            },
            "volume_switch_attr" : {
                "object" : None,
                "attr_name" : None,
                "min" : None,
                "max" :  None,
                "set_range_node" : None
            },
            "volume_offset_attr" : {
                "object" : None,
                "attr_name" : None,
                "min" : None,
                "max" :  None,
                "set_ratio" :None,
                "set_range_node" : None
            },
            "pv_stretch_attr" : {
                "object" : None,
                "attr_name" : None,
                "min" : None,
                "max" :  None,
                "set_range_node" : None
            },
            "slider_attr_plan" : {
            },

            "core_node" : {
                "scaling_node" : None,
                "ratio_node" : None,

                "condition_node" : {
                    "name" : None,
                    "operation" : None
                },
                "stretch_blend_node" : None,
                "pv_stretch_blend_node" : None,
                "volume_blend_node" : None,

                "volume_divide_node" : None,
                "volume_power_node" : None,
                "volume_offset_node" :None

            },
            "distance" : {
                    "stretch_distance" : {
                        "name" : None,
                        "transform" : None,
                        "start_locator" : None,
                        "start_transform" : None,
                        "end_locator" : None,
                        "end_transform" : None
                    },
                    "start_pv_distance" : {
                        "name" : None,
                        "transform" : None,
                        "start_locator" : None,
                        "start_transform" : None,
                        "end_locator" : None,
                        "end_transform" : None
                        },

                    "end_pv_distance" : {
                        "name" : None,
                        "transform" : None,
                        "start_locator" : None,
                        "start_transform" : None,
                        "end_locator" : None,
                        "end_transform" : None
                        },
                    "joint_total_length" : None,
            
                    }
            
        }

        self.slider_attr_plan = {
            "object" : None,
            "attr_name" : None,
            "min" : None,
            "max" :  None,
            "set_range_node" : None,
            "set_ratio" : None,
            "destination_joint" : []

        }
        self.joint_plan = {
            "name" : None,
            "primary_axis" : None,
            "other_axis" : [],

            "default_length" : None,
            "minus_value" : None,
            "output_node" : None,

            "slider_add_node" : None,
            "connect_slider" : False,
            "connect_stretch" : False,
            "connect_volume" : False
        }

        self.ik_plan = {
            "name" : None,
            "effector" : None,
            "type" : None,
            "start_joint" : None,
            "end_joint" : None
        }
        self.ikType = ["ikRPsolver" , "ikSCsolver"]

    #-------------------------------------define
    def define_ctrl(self, name):
        method_name = "define_ctrl"
        self._exist_object_raise(name , method_name, True , True)
        self.work_plan["ctrl"] = name




    def define_joint(self, joint_object , primary_axis , other_axis = None):
        method_name = "define_joint"
        self._joint_raise(joint_object , method_name , False)

        joint_plan_data = self._copy_data(self.joint_plan)

        joint_plan_data.update(
            { "name"  : joint_object}
        )
        previous_joint_plan = self.work_plan["joints"].get(joint_object)
        self.work_plan["joints"][joint_object] = joint_plan_data

        try:
            self.set_joint_axis(joint_object, primary_axis, other_axis)
            self.set_joint_length(joint_object)
        except Exception:
            if previous_joint_plan is None:
                del self.work_plan["joints"][joint_object]
            else:
                self.work_plan["joints"][joint_object] = previous_joint_plan
            raise


    def define_total_joint_length(self, start_joint=None, end_joint=None, set_length=None):
        method_name = "define_total_joint_length"

        if set_length is not None:
            self._float_raise(set_length, method_name)
            if set_length < 0:
                raise ValueError(
                    u">ikManager.{} : set_length는 0 이상이어야 합니다.".format(method_name)
                )
            return_length = set_length
        else:
            if (start_joint is None) != (end_joint is None):
                raise ValueError(
                    u">ikManager.{} : start_joint와 end_joint를 함께 지정해야 합니다."
                    .format(method_name)
                )

            if start_joint is None:
                ik_handles = self.work_plan["ik_handles"]
                if len(ik_handles) != 1:
                    raise ValueError(
                        u">ikManager.{} : start_joint와 end_joint를 직접 지정해야 합니다."
                        .format(method_name)
                    )
                ik_work_plan = next(iter(ik_handles.values()))
                define_start = ik_work_plan["start_joint"]
                define_end = ik_work_plan["end_joint"]
            else:
                define_start = start_joint
                define_end = end_joint

            for joint in (define_start, define_end):
                self._joint_raise(joint, method_name, True)

            work_joints = self._get_joint_chains(method_name, define_start, define_end)
            return_length = sum(
                self._get_distance_between_objects(old_joint, work_joint, method_name)
                for old_joint, work_joint in zip(work_joints, work_joints[1:])
            )

        self.work_plan["distance"]["joint_total_length"] = return_length
        return return_length

    def define_stretchScaling_node(self , node_name ):
        method_name = "define_stretchScaling_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["scaling_node"] = node_name

    def define_stretchRatio_node(self , node_name ):
        method_name = "define_stretchRatio_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["ratio_node"] = node_name



    def define_stretchBlend_node(self , node_name ):
        method_name = "define_stretchBlend_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["stretch_blend_node"] = node_name

    def define_pvStretchBlend_node(self , node_name ):
        method_name = "define_pvStretchBlend_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["pv_stretch_blend_node"] = node_name

    def define_volumeBlend_node(self , node_name ):
        method_name = "define_volumeBlend_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["volume_blend_node"] = node_name


    def define_volumeDivide_node(self , node_name ):
        method_name = "define_volumeDivide_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["volume_divide_node"] = node_name

    def define_volumePower_node(self , node_name ):
        method_name = "define_volumePower_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["volume_power_node"] = node_name


    def define_volumeOffset_node(self , node_name ):
        method_name = "define_volumeOffset_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["volume_offset_node"] = node_name
        

    def define_stretchCondition_node(self , node_name ,operation  =3):
        method_name = "define_stretchCondition_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        if not isinstance(operation , int):
            raise ValueError(u"u>ikManager.{} : operation는 int만 입력가능합니다.".format( method_name))

        self.work_plan["core_node"]["volume_offset_node"]["name"] = node_name
        self.work_plan["core_node"]["volume_offset_node"]["operation"] = node_name

    def define_shape(self , item , obj_type ="locator" ):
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

    #-------------------------------------set
    def set_joint_axis(self , joint_object , primary_axis , other_axis = None , auto_set_other = True):
        pre_method_name = "set_joint_axis"


        self._joint_raise(joint_object , pre_method_name , True)
        if not isinstance(primary_axis , self.string_type):
            raise ValueError(u"> ikManager.{} : {}는 문자열이어야합니다." .format(pre_method_name , primary_axis))
        if not primary_axis in self.axis:
            # self.axis = ["X" , "Y" , "Z" , "x" , "y" , "z"]
            raise ValueError(u"> ikManager.{} : {}는 {} 중 하나여야만 합니다.".format(pre_method_name , primary_axis , self.axis)) 


        
        if other_axis and not isinstance(other_axis , (list, tuple)):
            raise ValueError(u"> ikManager.{} : other_axis는 list 혹은, tuple 이어야합니다." .format(pre_method_name , other_axis))

        if other_axis and not all(isinstance(element, self.string_type) and element in self.axis for element in other_axis):
            raise ValueError(u"> ikManager.{} : other_axis 의 요소는 {} 에 해당되어야합니다.".format(pre_method_name , self.axis))
        

        set_primary_axis = primary_axis.upper()
        set_other_axis = []
        upper_axis = "XYZ"


        if other_axis:
            set_other_axis = list(set([element.upper() for element in other_axis]))
            set_other_axis = sorted(set_other_axis, key=upper_axis.index)
            if not len(set_other_axis) == 2:
                raise ValueError(u"> ikManager.{} : other_axis 요소 갯수가 2가 아니거나 중복된 요소가 존재합니다."
                                "     > other_axis : {}" .format(pre_method_name , set_other_axis))

        if auto_set_other:
            if other_axis is None or set_primary_axis in set_other_axis:
                set_other_axis = []
                for check_axis in upper_axis:
                    if not set_primary_axis == check_axis:
                        set_other_axis.append(check_axis)
        else:
            if set_primary_axis in set_other_axis:
                raise ValueError(
                    u"> ikManager.{} : primary_axis와 other_axis가 서로 겹칩니다."
                    u" primary_axis : {}, other_axis : {}"
                    .format(pre_method_name, set_primary_axis, set_other_axis))

            

        self.work_plan["joints"][joint_object].update({
            "primary_axis" : set_primary_axis,
            "other_axis" : set_other_axis
            }
        )

    def set_joint_length(self , joint_object , length = None ):
        method_name = "set_joint_length"
        set_length = 0
        set_minus_axis = 1
        end_joint = None
        self._joint_raise(joint_object , method_name , True)
        if length is not None:
            if isinstance(length, bool) or not isinstance(length, (int, float)):
                raise ValueError(u"> ikManager.{} : length 는 int , float 만 가능합니다.".format(method_name))
        
        is_child = cmds.listRelatives(joint_object , c=1 , type = "joint")
        if length is None:
            if is_child:
                end_joint = is_child[0]
                set_length = self._get_distance_between_objects(joint_object , end_joint , method_name)
        else:
            set_length = length

        if end_joint:
            get_axis = self.work_plan["joints"][joint_object].get("primary_axis" )
            get_value = cmds.getAttr("{}.translate{}" .format(end_joint, get_axis))
            if not get_value >=0:
                set_minus_axis = -1

        self.work_plan["joints"][joint_object].update(
            {   
                "default_length" : set_length,
                "minus_value" : set_minus_axis
            }
        )

        return set_length
    
    def set_joint_node(self , joint_object , output_node_name , slider_node_name = None):
        method_name = "set_joint_node"
        self._joint_raise(joint_object , method_name , True)
        self._exist_object_raise(output_node_name , method_name , False , True)

        if slider_node_name:
            self._exist_object_raise(slider_node_name , method_name , False , True)

        data = {
            "output_node" : output_node_name,
            "slider_add_node" : slider_node_name
        }

        self.work_plan["joints"][joint_object].update(data)

    def set_joint_function(self, joint_object , stretch = False , volume = False , slider = False ):
        method_name = "set_joint_function"
        self._joint_raise(joint_object , method_name , True)

        vars = [("stretch" , stretch) ,
                ("volume"  , volume) ,
                ("slider", slider)
                ]

        for string , var in vars:
            if not isinstance(var , bool):
                raise ValueError(u"> ikManager.{} : {} 는 bool 자료형만 입력 가능합니다." .format(method_name , string))

        data = {
            "connect_slider" : slider,
            "connect_stretch" : stretch,
            "connect_volume" : volume
        }

        self.work_plan["joints"][joint_object].update(data)

    def set_connect_slider_to_joint(self , attr_name , joint_object):
        method_name = "set_connect_slider_to_joint"
        self._exist_object_raise(attr_name, method_name , False , True )

        if not attr_name in  self.work_plan["slider_attr_plan"]:
            raise ValueError(u">ikManager.{} : attr_names : {}는 작업계획에 없습니다." .format(method_name , attr_name))
        self._joint_raise(joint_object , method_name , True)

        get_work_joints = self.work_plan["slider_attr_plan"][attr_name]["destination_joint"]
        if joint_object not in get_work_joints:
            get_work_joints.append(joint_object)

        get_work_joints = list(set(get_work_joints))

        self.work_plan["slider_attr_plan"][attr_name]["destination_joint"]= get_work_joints

    def set_scale_default(self , names , scale_attr = ".scaleX" , default_name ="scale_default" ):
        method_name = "set_scale_default"
        scale_default = None
        if names and cmds.objExists(names + scale_attr):
            self._exist_object_raise(names , "set_scale_default" , False , True)
            scale_default = names
        else:
            scale_default = cmds.createNode("transform" , n =default_name  )

        self.work_plan["scale_default"] = scale_default + scale_attr
        return scale_default



    def set_pv_point(self , names , pos = None , pv_constraint = None):
        method_name = "define_pv_point"
        self._exist_object_raise(names , method_name , False , True)

        if pos is not None:
            if pos and not isinstance(pos ,(list,tuple) ):
                raise ValueError(u">ikManager.{} : pos 는 리스트 , 혹은 튜플만 입력해야합니다." .format(method_name))
            if not len(pos) == 3:
                raise ValueError(u">ikManager.{} : pos 의 요소 숫자는 3이어야 합니다." .format(method_name))
            if not all( isinstance(element , (int , float)) for element in pos   ) :
                raise ValueError(u">ikManager.{} : pos 의 요소는 int , float 만 입력해야합니다." .format(method_name))
        if pv_constraint:
            self._exist_object_raise(pv_constraint , method_name , True , True )
            if not cmds.objectType(pv_constraint) == "ikHandle":
                raise ValueError(u">ikManager.{} : {}는 ikHandle 타입이어야합니다." .format(method_name , pv_constraint))
            else:
                self.work_plan["pv_point"]["pv_constraint"] = pv_constraint
    

        if cmds.objExists(names):
            self.work_plan["pv_point"]["name"] = names
        else:
            self.work_plan["pv_point"]["name"] = cmds.spaceLocator(n = names)[0]



        if pos is not None:
            cmds.xform(self.work_plan["pv_point"]["name"], ws=True, t=pos)

    def set_ikHandle(self , names , start_joint , end_joint , set_type = "ikRPsolver", add_flag = None):
        method_name = "set_ikHandle"
        self.ikType = ["ikRPsolver" , "ikSCsolver"]
        self._exist_object_raise(names , method_name , False , True)
        check_task = [("start_joint" , start_joint),("end_joint" ,end_joint )]

        for varname , joint in check_task:
            self._joint_raise(joint ,method_name , True )

        self._check_joint_descendant(method_name , start_joint , end_joint)

        if set_type not in self.ikType:
            raise ValueError(u">ikManager.{} : set_type 는 {} 중 하나이어야합니다." .format(method_name , check_task))
        if add_flag is not None and not isinstance(add_flag , dict):
            raise ValueError(u">ikManager.{} : add_flag 는 dict 타입이어야합니다." .format(method_name ))

        ik_flag = {
            "n" : names,
            "sol" : set_type,
            "sj" : start_joint,
            "ee" : end_joint
        }
        if add_flag:
            reserved_flags = {"n", "name", "sol", "solver", "sj", "startJoint", "ee", "endEffector"}
            conflicting_flags = reserved_flags.intersection(add_flag)
            if conflicting_flags:
                raise ValueError(
                    u"> ikManager.{} : add_flag에서 지정할 수 없는 옵션입니다: {}"
                    .format(method_name, ", ".join(sorted(conflicting_flags)))
                )
            ik_flag.update(add_flag)


        ik_data = cmds.ikHandle(**ik_flag)
        ik_handle = ik_data[0]
        ik_effector = ik_data[1]

        ik_work_plan = self.ik_plan.copy()
        ik_work_plan["name"] = ik_handle 
        ik_work_plan["effector"] = ik_effector
        ik_work_plan["type"] = set_type
        ik_work_plan["start_joint" ] = start_joint
        ik_work_plan["end_joint"] = end_joint
        self.work_plan["ik_handles"].update({ik_handle  : ik_work_plan })

    def set_locator(self, names , object_or_pos = None ):
        method_name = "set_locator"
        self._exist_object_raise(names,method_name , False , True)
        pos_t = None

        if object_or_pos:
            if cmds.objExists(object_or_pos):
                pos_t = cmds.xform(ws =1 , q =1 , t =1)
            if isinstance(object_or_pos ,(list,tuple) ):
                if not len(object_or_pos) == 3:
                    raise ValueError(u">ikManager.{} : {} 의 요소 숫자는 3이어야 합니다." .format(method_name , object_or_pos))
                if not all( isinstance(element , (int , float)) for element in object_or_pos ) :
                    raise ValueError(u">ikManager.{} : {} 의 요소는 int , float 만 입력해야합니다." .format(method_name , object_or_pos))
                pos_t = object_or_pos

        locator = cmds.spaceLocator(n = names)[0]

        if pos_t:
            cmds.xform(locator , ws =1 , t =pos_t)

        return locator



    def set_stretch_distance(self , names , start_locater , end_locater ):
        self._set_distance_plan("stretch_distance", names, start_locater, end_locater)

    def set_start_pv_distance(self , names , start_locater , end_locater ):
        """시작 locator에서 PV locator까지의 거리를 설정한다."""
        self._set_distance_plan("start_pv_distance", names, start_locater, end_locater)
        
    def set_end_pv_distance(self , names , start_locater , end_locater ):
        """PV locator에서 끝 locator까지의 거리를 설정한다."""
        self._set_distance_plan("end_pv_distance", names, start_locater, end_locater)

    #------------------------------------------------------------------------get
    def get_correct_pv_pos(self , start_pos , middle_pos , end_pos , scalar = 1):
        method_name = "get_correct_pv_pos"

        for varname , vector in [("start_pos" , start_pos) , ("middle_pos" , middle_pos) , ("end_pos" , end_pos)]:
            if not isinstance(vector ,(list,tuple) ):
                raise ValueError(u">ikManager.{} : {} 는 리스트 , 혹은 튜플만 입력해야합니다." .format(method_name , varname))
            if not len(vector) == 3:
                raise ValueError(u">ikManager.{} : {} 의 요소 숫자는 3이어야 합니다." .format(method_name , varname))
            if not all( isinstance(element , (int , float)) for element in vector ) :
                raise ValueError(u">ikManager.{} : {} 의 요소는 int , float 만 입력해야합니다." .format(method_name , varname))
        
        if not isinstance(scalar , (int , float)):
            raise ValueError(u">ikManager.{} : scalar 값은 int , float 만 입력해야합니다.")
        
        start_vector = om.MVector(*start_pos)
        middle_vector = om.MVector(*middle_pos)
        end_vector = om.MVector(*end_pos)

        end_diff_vector = end_vector - start_vector
        middle_diff_vector = middle_vector - start_vector

        dot_product = end_diff_vector * middle_diff_vector

        project_length = float(dot_product)/ float(end_diff_vector.length())

        unit_end_diff_vector = end_diff_vector.normal()

        project_vector = unit_end_diff_vector * project_length

        project_pos = start_vector + project_vector

        pv_direction = middle_vector - project_pos
        correct_pv_vector = (pv_direction * scalar) + middle_vector
        correct_pv_pos = [correct_pv_vector.x , correct_pv_vector.y , correct_pv_vector.z]
        return correct_pv_pos

    #------------------------------------------------------------------------add
    def add_stretch_attr(self , target , attr_name, set_range_node_name , min =0 , max = 10  ):
        method_name = "add_stretch_attr"

        self._exist_object_raise(target , method_name ,True , True)
        self._exist_object_raise(attr_name, method_name , False , True )
        self._exist_object_raise(set_range_node_name , method_name , False , True)

        self._set_custom_attr(target , attr_name , method_name , min , max)

        data = {
            "object" : target,
            "attr_name" : attr_name,
            "min" : min,
            "max" : max,
            "set_range_node" : set_range_node_name 
        }

        self.work_plan["stretch_switch_attr"].update(data)

    def add_pv_stretch_attr(self , target , attr_name, set_range_node_name , min =0 , max = 10  ):
        method_name = "add_pv_stretch_attr"
        
        self._exist_object_raise(target , method_name ,True , True)
        self._exist_object_raise(attr_name, method_name , False , True )
        self._exist_object_raise(set_range_node_name , method_name , False , True)

        self._set_custom_attr(target , attr_name , method_name , min , max)

        data = {
            "object" : target,
            "attr_name" : attr_name,
            "min" : min,
            "max" : max,
            "set_range_node" : set_range_node_name 
        }

        self.work_plan["pv_stretch_attr"].update(data)

    def add_volume_attr(self , target , attr_name ,set_range_node_name , min =0 , max = 10  ):
        method_name = "add_volume_attr"

        self._exist_object_raise(target , method_name ,True , True)
        self._exist_object_raise(attr_name, method_name , False , True )
        self._exist_object_raise(set_range_node_name , method_name , False , True)

        self._set_custom_attr(target , attr_name , method_name , min , max)

        data = {
            "object" : target,
            "attr_name" : attr_name,
            "min" : min,
            "max" : max,
            "set_range_node" : set_range_node_name 
        }

        self.work_plan["volume_switch_attr"].update(data)

    def add_volume_offset_attr(self, target , attr_name , set_range_node_name = None , min = None , max = None , result_max = None):
        method_name = "add_volume_offset_attr"
        self._exist_object_raise(target , method_name ,True , True)
        self._exist_object_raise(attr_name, method_name , False , True )

        data = {
            "object" : target,
            "attr_name" : attr_name,
            "min" : None,
            "max" : None,
            "set_ratio" :None,
            "set_range_node" : None,
        }

        if set_range_node_name:
            self._exist_object_raise(set_range_node_name , method_name , False , True)

        if all(value is not None for value in (min, max, result_max)) and set_range_node_name:
            data.update(
                {
                    "min" : min,
                    "max" : max,
                    "set_ratio" : result_max,
                    "set_range_node" : set_range_node_name

                }
            )
        
        self._set_custom_attr(target , attr_name , method_name , min , max)


        self.work_plan["volume_offset_attr"].update(data)

    def add_slider_attr(self ,  target , attr_name  , set_range_node_name = None , min = None , max = None ,result_max = None):
        
        method_name = "add_slider_attr"
        self._exist_object_raise(target , method_name ,True , True)
        self._exist_object_raise(attr_name, method_name , False , True )

        data = {
                    "object" : target,
                    "attr_name" : attr_name,
                    "min" : None,
                    "max" : None,
                    "set_ratio" :None,
                }
        if set_range_node_name:
            self._exist_object_raise(set_range_node_name , method_name , False , True)

        if all(value is not None for value in (min, max, result_max)) and set_range_node_name:
            data.update(
                {
                    "min" : min,
                    "max" : max,
                    "set_ratio"  : result_max,
                    "set_range_node" : set_range_node_name

                }
            )
        self._set_custom_attr(target , attr_name , method_name , min , max)
        copy_plan = self._copy_data(self.slider_attr_plan)
        copy_plan.update(data)
        self.work_plan["slider_attr_plan"][attr_name] = copy_plan

    #------------------------------------------------------------------------check

    def check_scaling(self ,run_print = True):
        method_name = "check_scaling"
        scaleDefault = self.work_plan.get("scale_default")
        scaling_node = self.work_plan["core_node"].get("scaling_node")
        string = ""
        string += self._check_item(scaleDefault,method_name, True , True , True ,False )
        string += self._check_item(scaling_node,method_name, True , True , True ,False )
        #self._exist_object_raise(scaling_node, method_name , False , True)

        if run_print:
            print (string)

        return string
        

    def check_ikhandle(self,run_print = True):
        method_name = "check_ikhandle"
        pv_data = self.work_plan.get("pv_point")
        ik_datas = self.work_plan.get("ik_handles")
        string = ""
        if pv_data:
            pv = pv_data["name"]
            pv_constraint = pv_data["pv_constraint"]

            string += self._check_item(pv , method_name , True , True , True , False)
            string += self._check_item(pv_constraint , method_name , True , True , True , False )

        if ik_datas:
            for ik_data in ik_datas:
                for _ , value in ik_data.items():
                    
                    if value == "type":
                        string += self._check_item(value, method_name , True , False , False, False )
                        if not value in self.ikType:
                            string += u">ikManager.{} : {} 는 {} 중 하나이어야 합니다.\n" .format(method_name , value , self.ikType) 
                            ik_type = value
                    else:
                        string += self._check_item(value, method_name , True , True , True , False )

                    if value == pv_data["pv_constraint"]:
                        if ik_type == "ikSCsolver":
                            string += u">ikManager.{} : poleVector_constraint 에 있어 ik_type 은 ikRPsolver 이어야합니다.\n"

        if run_print:
            print (string)

        return string











            



        


        

            

            


        








    #------------------------------------------------------------------------helper

    def _check_joint_descendant(self, method_name , start_joint, end_joint):
        
        start_paths = cmds.ls(start_joint, long=True, type="joint") or []
        end_paths = cmds.ls(end_joint, long=True, type="joint") or []

        for joint, paths in ((start_joint, start_paths), (end_joint, end_paths)):
            if not len(paths) == True:
                raise ValueError(u">ikManager.{} : joint를 하나로 식별할 수 없습니다: {}".format(method_name, joint))
        
        child_joints = cmds.listRelatives(start_paths[0], allDescendents=True, type="joint", fullPath=True) or []
        return end_paths[0] in child_joints

    def _get_joint_chains(self ,method_name , start_joint, end_joint):
        start_paths = cmds.ls(start_joint, long=True, type="joint") or []
        end_paths = cmds.ls(end_joint, long=True, type="joint") or []

        for joint, paths in ((start_joint, start_paths), (end_joint, end_paths)):
            if not len(paths) == True:
                raise ValueError(u">ikManager.{} : joint를 하나로 식별할 수 없습니다: {}".format(method_name, joint))

        start_path = start_paths[0]
        end_path = end_paths[0]

        if start_path == end_path:
            raise ValueError(
                u">ikManager.{} : 시작 joint와 끝 joint는 서로 달라야 합니다."
                .format(method_name)
            )
        joint_chain = [end_path]
        while not joint_chain[-1] == start_path:
            parent_joints = cmds.listRelatives(joint_chain[-1] , p = True , type = "joint" , fullPath = True ) or []

            if not parent_joints:
                raise ValueError(u">ikManager.{} : {}에서 {}까지 이어진 joint chain이 없습니다.".format(method_name, start_joint, end_joint))
            joint_chain.append(parent_joints[0])

        joint_chain.reverse()
        return joint_chain



    
            
    def _set_distance_plan(self, distance_key, names, start_locater, end_locater):
        method_name = "set_{}".format(distance_key)
        self._exist_object_raise(names, method_name, False, True)

        locator_shapes = []
        for item in (start_locater, end_locater):
            self._exist_object_raise(item, method_name, False, True)
            shp = self.define_shape(item)
            if shp is None:
                raise ValueError(u">ikManager.{} : {}는 로케이터이어야 합니다.".format(method_name, item))
            locator_shapes.append(shp)

        start_locator_var, end_locator_var = locator_shapes
        start_transform = cmds.listRelatives(start_locator_var, parent=True, fullPath=True)[0]
        end_transform = cmds.listRelatives(end_locator_var, parent=True, fullPath=True)[0]

        distance_transform, distance_shape = self._create_distance(
            names,
            start_locator_var + ".worldPosition[0]",
            end_locator_var + ".worldPosition[0]",
        )

        data = {
            "name": distance_shape,
            "transform": distance_transform,
            "start_locator": start_locator_var,
            "start_transform": start_transform,
            "end_locator": end_locator_var,
            "end_transform": end_transform,
        }
        self.work_plan["distance"][distance_key].update(data)




    def _set_custom_attr(self , item , attr_name, method_name  , min =0 , max = 10 ):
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

        if min is not None:
            self._float_raise(min, method_name)
        if max is not None:
            self._float_raise(max, method_name)

        
        if min is not None and max is not None:
            if min > max:
                raise ValueError(
                    u"> ikManager._set_custom_attr : min {} 이 max {} 보다 큽니다.".format(min, max)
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


    def _copy_data(self, data):
        return copy.deepcopy(data)

    def _get_distance_between_objects(self , start_object , end_object , method_name , round_value =4):

        self._exist_object_raise(start_object  , method_name , True , True)
        self._exist_object_raise(end_object , method_name , True , True)

        start_pos = cmds.xform(start_object , q =1 , ws = 1 , t =1)
        end_pos = cmds.xform(end_object , q =1 , ws =1 , t =1)

        start_m_vector = om.MVector(*start_pos)
        end_m_vector = om.MVector(*end_pos)

        diff_m_vector = end_m_vector - start_m_vector
        distance = round(diff_m_vector.length() , round_value)

        return distance

        
    def _float_raise(self , value , method_name):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(u"> ikManager.{} : value 는 int , float 만 입력됩니다.".format(method_name))



    def _bool_raise(self , names , method_name):
        """입력값이 정확한 bool 타입인지 검사한다.

        Args:
            names (object): 검사할 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Raises:
            ValueError: 입력값이 bool 타입이 아닌 경우.
        """

        if not isinstance(names , bool):
            raise ValueError(u"> ikManager.{} : {} 입력은 True , False 만 가능합니다." .format(method_name , names))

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
            raise ValueError(u"> ikManager.{} : {} 는 존재하지않습니다." .format(method_name,joint))
        if not cmds.objectType(joint) == "joint":
            raise ValueError(u"> ikManager.{} : {} 는 joint 타입이 아닙니다." .format(method_name,joint))
        if check_registered and joint not in self.work_plan["joints"]:
            raise ValueError(u"> ikManager.{} : {} 는 work_joints 변수에 등록되지않았습니다. define_joint메서드를 통해 먼저 정의하십시오.".format(method_name , joint))

    def _check_item(self, item , method_name , check_None = True , check_exist = True, check_str =True, run_print = True , run_raise = False):
        """입력값을 검사하고 첫 번째 오류 메시지를 반환한다.

        Args:
            item (object): 검사할 Maya 노드 이름, 플러그 또는 일반 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            check_None (bool): True이면 ``None``을 오류로 처리한다.
            check_exist (bool): True이면 Maya 객체 또는 플러그가 존재하는지 확인한다.
                이 검사를 켜면 입력값이 문자열인지도 확인한다.
            check_str (bool): True이면 입력값이 문자열인지 확인한다.
            run_print (bool): True이면 오류 메시지를 출력한다. 예외가 우선한다.
            run_raise (bool): True이면 검사 실패 시 ``ValueError``를 발생시킨다.

        Returns:
            str: 검사에 통과하면 빈 문자열, 예외를 발생시키지 않은 실패는 첫 오류 메시지.

        Raises:
            ValueError: 검사에 실패하고 ``run_raise``가 True인 경우.
        """
        print_string = ""
        
        if check_None and item is None:
            print_string = u"> ikManager.{} : item이 None입니다.".format(method_name)
        elif (check_str or check_exist) and not isinstance(item, self.string_type):
            print_string = u"> ikManager.{} : {}는 문자열이어야 합니다.".format(method_name, item)
        elif check_exist and not cmds.objExists(item):
            print_string = u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, item)

        
        if print_string:
            if run_raise:
                raise ValueError(print_string)
            if run_print:
                print(print_string)

        
        return print_string

        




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
                raise ValueError(u"> ikManager.{} : {} 는 문자열 이어야합니다."  .format(method_name,item))
        if check_exist:
            if not cmds.objExists(item ):
                raise ValueError(u"> ikManager.{} : {} 는 존재하지않습니다." .format(method_name,item))



    def is_dag(self , node_name):
        '''
        주어진 노드가 DAG(Directed Acyclic Graph) 노드인지, 즉 씬 뷰에 존재하는 오브젝트인지 판별합니다.

        Args:
            node_name (str): 판별할 마야 노드의 이름.

        Returns:
            bool: DAG 노드이면 True, 아니면 False.

        Example:
            >>> result = is_dag("pCube1")
        '''
        if not cmds.objExists(node_name):
            print("Warning: '{}' 오브젝트가 존재하지 않습니다.".format(node_name))
            return False
            
        inherited_types = cmds.nodeType(node_name, inherited=True)
        
        return "dagNode" in inherited_types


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
                raise ValueError(u"> ikManager._create_distance : {} 는 존재하지않습니다." .format(x))

        node_flag = {}
        if isinstance(names, self.string_type):
            node_flag["n"] = names + "Shape"
        node = cmds.createNode("distanceDimShape" , **node_flag)
        transform = cmds.listRelatives(node , p =1 , type = "transform")
        transform = cmds.rename(transform[0] ,names ,ignoreShape=True)

        cmds.connectAttr(start_object_n_attr , node + ".startPoint" ,f =1)
        cmds.connectAttr(end_object_n_attr , node + ".endPoint" ,f =1)

        return transform , node
