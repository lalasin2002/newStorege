
# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import maya.api.OpenMaya as om
import maya.cmds as cmds
import os,sys , pprint , copy
import builtins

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
                raise ValueError( u"> fkManager.{} : {} - parent_constraint 작업에 충돌이 있습니다. \n     > source_translate : {}\n>      >source_rotate : {}" .format(method_name , jnt , check_translate , check_rotate) )
            if is_point and check_translate:
                raise ValueError( u"> fkManager.{} : {} - point_constraint 작업에 충돌이 있습니다. \n     > source_translate : {}" .format(method_name , jnt ,check_translate ) )
            if is_orient and check_rotate:
                raise ValueError( u"> fkManager.{} : {} - orient_constraint 작업에 충돌이 있습니다.\n      > source_rotate : {}" .format(method_name , jnt , check_rotate) )
            if is_scale and check_scale:
                raise ValueError( u"> fkManager.{} : {} - scale_constraint 작업에 충돌이 있습니다.\n      > source_scale : {}" .format(method_name , jnt , check_scale) )

            # constraint_check
            if is_parent and (is_orient or is_point):
                raise ValueError( u"> fkManager.{} : {} - parent_constraint 작업에 point/orient_constraint 과 같이 사용할수 없습니다." u"\n      > point_constraint : {}" u"\n      > orient_constraint : {}".format(method_name , jnt , is_point , is_orient) )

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
    """Maya IK 체인의 stretch, volume, slider, PV stretch를 설정하고 연결한다.

    각 메서드에서 등록한 설정은 ``work_plan``에 저장한다. locator, 거리 노드,
    IK Handle과 컨트롤 속성은 등록 과정에서 씬에 만들고, 계산 노드와 joint 연결은
    마지막 빌드 단계에서 설정한다.

    이 예시는 ``ikManager``를 로드한 Maya Script Editor의 Python 탭에서 실행한다.
    씬에 ``ctrl``이라는 컨트롤과 X축을 길이 방향으로 사용하는, 살짝 굽은 joint
    체인이 필요하다. 시작, 중간, 끝 joint를 이 순서로 선택하고 실행한다.

    사용 예시

        import maya.cmds as cmds

        # 선택한 joint 세 개를 저장한다. 기준 스케일은 scaleDefault.scaleX를 사용한다.
        # 해당 속성이 없으면 매니저가 기준 스케일용 transform을 만든다.
        # define_joint()는 각 joint의 주축과 부모 joint에서 이어지는 기본 길이를 기록한다.
        selects = cmds.ls(sl=1)

        ikm = ikManager()
        ikm.set_scale_default("scaleDefault")
        ikm.define_joint(selects[0], "X")
        ikm.define_joint(selects[1], "X")
        ikm.define_joint(selects[2], "X")

        # 중간과 끝 joint에 사용할 출력 노드와 slider 덧셈 노드의 이름을 등록한다.
        # 출력 노드는 계산된 배율에 joint 기본 길이를 곱해 translateX로 보낸다.
        ikm.set_joint_node(
            joint_object=selects[1],
            output_node_name="ik_{}_output_multDoubleLinear".format(selects[1]),
            slider_node_name="ik_{}_slide_addDoubleLinear".format(selects[1]),
        )
        ikm.set_joint_node(
            joint_object=selects[2],
            output_node_name="ik_{}_output_multDoubleLinear".format(selects[2]),
            slider_node_name="ik_{}_slide_addDoubleLinear".format(selects[2]),
        )

        # 두 joint 모두 길이와 slider를 사용한다. 보조 축의 volume 보정은 중간 joint에만 적용한다.
        ikm.set_joint_function(selects[1], stretch=True, volume=True, slider=True)
        ikm.set_joint_function(selects[2], stretch=True, volume=False, slider=True)

        # ctrl을 등록하고 Channel Box에서 조절할 속성을 만든다.
        # stretch는 전체 신장, volume은 두께 보정, volume_offset은 추가 두께 보정에 쓴다.
        # 두 slider는 각 구간 길이를 조절하고, pv_stretch는 PV 거리 기반 신장을 섞는다.
        ikm.define_ctrl("ctrl")
        ikm.add_stretch_attr("ctrl", "stretch", "ik_stretch_attr_setRange")
        ikm.add_volume_attr("ctrl", "volume", "ik_volume_attr_setRange")
        ikm.add_volume_offset_attr("ctrl", "volume_offset", "ik_volume_offset_addDoubleLinear")
        ikm.add_slider_attr("ctrl", "shoulder_slide")
        ikm.add_slider_attr("ctrl", "elbow_slide")
        ikm.add_pv_stretch_attr("ctrl", "pv_stretch", "ik_pv_stretch_setRange")

        # 각 slider 속성을 적용할 joint를 지정한다. 중간 joint의 translateX는 첫 구간,
        # 끝 joint의 translateX는 두 번째 구간의 길이를 결정한다.
        ikm.set_connect_slider_to_joint("shoulder_slide", selects[1])
        ikm.set_connect_slider_to_joint("elbow_slide", selects[2])

        # 세 joint의 월드 위치로 체인이 굽은 방향을 구하고 그 방향에 PV를 배치한다.
        # 마지막 인자 3은 중간 joint에서 PV를 얼마나 떨어뜨릴지 정하는 배율이다.
        start_jnt_pos = tuple(cmds.xform(selects[0], ws=1, q=1, t=1)[:3])
        middle_jnt_pos = tuple(cmds.xform(selects[1], ws=1, q=1, t=1)[:3])
        end_jnt_pos = tuple(cmds.xform(selects[2], ws=1, q=1, t=1)[:3])
        vector_pos = ikm.get_correct_pv_pos(start_jnt_pos, middle_jnt_pos, end_jnt_pos, 3)
        ikm.set_pv_point("pv_vector", vector_pos)

        # 거리를 잴 세 locator를 만든다. 끝 locator는 ctrl을 따라가고,
        # 중간 locator는 PV 위치에 있으며 pv_vector를 따라간다.
        start_loc = ikm.set_locator("ik_start_loc", selects[0])
        end_loc = ikm.set_locator("ik_end_loc", selects[2])
        middle_loc = ikm.set_locator("ik_pv_loc", vector_pos)

        cmds.parent(end_loc, "ctrl")
        cmds.parent(middle_loc, "pv_vector")

        # locator 사이의 현재 거리를 읽는 노드를 만든다.
        # 전체 stretch는 시작부터 끝까지, PV stretch는 시작부터 PV까지와 끝부터 PV까지를 잰다.
        ikm.set_stretch_distance("ik_stretch_distance", start_loc, end_loc)
        ikm.set_start_pv_distance("pv_start_distance", start_loc, middle_loc)
        ikm.set_end_pv_distance("pv_end_distance", end_loc, middle_loc)

        # 체인의 기준 길이를 저장하고 전체 stretch 계산에 사용할 노드 이름을 등록한다.
        # 현재 거리를 스케일이 반영된 기준 길이로 나눠 신장 배율을 구한다.
        ikm.define_total_joint_length(selects[0], selects[-1])
        ikm.define_stretchScaling_node("ik_scaling_multiDivide")
        ikm.define_stretchRatio_node("ik_stretch_ratio_multiDivide")
        ikm.define_stretchBlend_node("ik_stretch_blendColor")
        ikm.define_stretchCondition_node("ik_stretch_condition")

        # 신장에 따라 joint의 보조 축 스케일을 보정할 volume 노드 이름을 등록한다.
        ikm.define_volumeDivide_node("ik_volume_multiDivide")
        ikm.define_volumePower_node("ik_volume_power_multiDivide")
        ikm.define_volumeBlend_node("ik_volume_blendColor")
        ikm.define_volumeOffset_node("ik_volume_offset_addDoubleLinear")

        # 시작 joint부터 끝 joint까지 제어하는 IK Handle을 만들고 ctrl을 따라가게 한다.
        ikm.set_ikHandle("ik_handle", selects[0], selects[2])
        cmds.parent("ik_handle", "ctrl")

        # 앞뒤 PV 구간의 거리 키, 계산 노드 이름, 대상 joint를 등록한다.
        # distance_key는 work_plan['distance']의 키다. 각 PV 신장 배율은 현재 PV 거리를
        # 대상 joint의 기본 길이에 기준 스케일을 곱한 값으로 나눠 계산한다.
        ikm.define_pv_stretch_data(
            distance_key="start_pv_distance",
            pv_ratio_node="ik_pv_start_stretch_multiDivide",
            pv_blend="ik_pv_start_blendColor",
            pv_scaleDefault="ik_pv_start_scaling_multiDivide",
            destination_joint=selects[1],
        )
        ikm.define_pv_stretch_data(
            distance_key="end_pv_distance",
            pv_ratio_node="ik_pv_end_stretch_multiDivide",
            pv_blend="ik_pv_end_blendColor",
            pv_scaleDefault="ik_pv_end_scaling_multiDivide",
            destination_joint=selects[2],
        )

        # 작업계획을 검사하고 발견한 문제를 Maya 콘솔에 출력한다.
        # core 노드로 값을 계산하고, ctrl 속성으로 계산을 조절하며,
        # 마지막으로 각 joint의 translateX와 필요한 보조 축 scale을 연결한다.
        ikm.check_all_plan()
        ikm.build_core_node()
        ikm.build_cnt_attr()
        ikm.build_cnt_joint()
    """

    def __init__(self):
        """빈 IK 작업 계획과 새 항목을 만들 때 쓸 기본값을 준비한다.

        ``work_plan``은 컨트롤, joint, IK Handle, 거리, 노드 이름을 저장하는
        딕셔너리다. ``joint_plan`` 같은 별도 딕셔너리는 새 항목의 기본값이며,
        등록 메서드에서 복사해 사용한다. 인스턴스를 만들 때에는 씬을 수정하지 않는다.

        Returns:
            None: 매니저를 초기화한다.

        Example:
            >>> manager = ikManager()
        """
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
                "volume_blend_node" : None,

                "volume_divide_node" : None,
                "volume_power_node" : None,
                "volume_offset_node" :None,

                "pv_stretch_data" :{}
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
        self.pv_stretch_plan = {
            "pv_ratio_node" :None,
            "pv_blend" : None ,
            "destination_joint" : None,
            "pv_scaleDefault" : None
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
        """씬에 있는 오브젝트 이름을 IK 컨트롤로 등록한다.

        ``work_plan['ctrl']``에 이름을 저장한다. 컨트롤로 쓸 수 있는 transform인지
        확인하려면 ``check_ctrl()``을 호출한다.

        Args:
            name (str): 씬에 이미 존재하는 컨트롤 오브젝트 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 이름이 문자열이 아니거나 씬에 존재하지 않는 경우.

        Example:
            >>> manager.define_ctrl('arm_IK_CTRL')
        """
        method_name = "define_ctrl"
        self._exist_object_raise(name , method_name, True , True)
        self.work_plan["ctrl"] = name




    def define_joint(self, joint_object , primary_axis , other_axis = None):
        """기존 Maya joint를 등록하고 축과 기본 길이를 설정한다.

        ``work_plan['joints']``에서 joint 이름으로 해당 설정을 찾을 수 있다.
        축 또는 길이를 설정하다 오류가 나면 방금 추가한 항목을 지운다.
        이미 등록돼 있었다면 이전 설정을 복원한 뒤 원래 오류를 다시 전달한다.

        Args:
            joint_object (str): 씬의 joint 이름.
            primary_axis (str): 뼈 길이 방향의 주축. 예를 들어 ``'X'`` 또는 ``'x'``.
            other_axis (list[str] 또는 tuple[str] 또는 None): 보조 축 두 개.
                ``None``이면 주축을 제외한 나머지 두 축을 자동으로 채운다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: joint 또는 축 설정이 유효하지 않은 경우.

        Example:
            >>> manager.define_joint('elbow_JNT', 'X')
        """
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
        """체인의 인접 joint 사이 거리를 더해 전체 길이를 얻는다.

        자동 계산은 현재 씬의 월드 좌표를 읽고, 각 구간 길이를 더한다.
        기준 스케일이 등록돼 있으면 합산한 월드 길이를 현재 스케일 값으로
        나눠, 스케일 1을 기준으로 한 길이를 저장한다.
        굽은 체인에서는 시작점부터 끝점까지의 직선 거리와 값이 다를 수 있다.
        두 joint를 모두 생략하면 등록된 IK Handle이 하나일 때 그 체인을 사용한다.

        Args:
            start_joint (str 또는 None): 등록된 시작 joint. ``end_joint``와 같이 지정한다.
            end_joint (str 또는 None): 등록된 끝 joint.
            set_length (int 또는 float 또는 None): 자동 계산 대신 사용할 스케일 1 기준의 양수 길이.
                값을 지정하면 두 joint 인자는 사용하지 않는다.

        Returns:
            int 또는 float: ``work_plan['distance']['joint_total_length']``에 저장한 전체 길이.

        Raises:
            ValueError: 길이, 시작·끝 joint 또는 체인이 유효하지 않거나 기준 스케일이 0인 경우.

        Example:
            >>> length = manager.define_total_joint_length('upper_JNT', 'wrist_JNT')
        """
        method_name = "define_total_joint_length"
        if set_length is not None:
            self._float_raise(set_length, method_name)
            if set_length < 0:
                raise ValueError( u">ikManager.{} : set_length는 0 이상이어야 합니다.".format(method_name) )
            return_length = set_length
        else:
            if (start_joint is None and end_joint is not None) or (
                start_joint is not None and end_joint is None
            ):
                raise ValueError( u">ikManager.{} : start_joint와 end_joint를 함께 지정해야 합니다.".format(method_name) )

            if start_joint is None:
                ik_handles = self.work_plan["ik_handles"]
                if not len(ik_handles) == 1:
                    raise ValueError( u">ikManager.{} : start_joint와 end_joint를 직접 지정해야 합니다.".format(method_name) )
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
            scale_default = self.work_plan.get("scale_default")
            if scale_default and cmds.objExists(scale_default):
                scale_value = cmds.getAttr(scale_default)
                if scale_value == 0:
                    raise ValueError( u">ikManager.{} : {}의 기준 스케일 값은 0이 될 수 없습니다.".format(method_name, scale_default) )
                return_length = return_length / scale_value

        if not 0 < return_length:
            raise ValueError(u">ikManager.{} : 조인트 길이는 0 초과이어야합니다." .format(method_name))

        self.work_plan["distance"]["joint_total_length"] = return_length
        return return_length

    def define_stretchScaling_node(self , node_name ):
        """신장 계산의 스케일 보정에 사용할 노드 이름을 등록한다.

        씬의 기준 스케일을 거리 계산에 반영할 때 쓸 이름이다.
        씬에서 만들 예정인 노드 이름을 ``work_plan['core_node']['scaling_node']``에
        저장한다. 이 메서드를 호출하는 시점에는 이름만 기록한다.

        Args:
            node_name (str): 빌드에서 사용할 Maya 노드 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: ``node_name``이 문자열이 아닌 경우.
        """
        method_name = "define_stretchScaling_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["scaling_node"] = node_name

    def define_stretchRatio_node(self , node_name ):
        """신장 비율 계산에 사용할 노드 이름을 등록한다.

        신장은 관절 사이의 길이를 늘리는 기능이며, 이 노드의 이름을 비율 계산에 쓴다.
        씬에서 만들 예정인 노드 이름을 ``work_plan['core_node']['ratio_node']``에
        저장한다. 이 메서드를 호출하는 시점에는 이름만 기록한다.

        Args:
            node_name (str): 빌드에서 사용할 Maya 노드 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: ``node_name``이 문자열이 아닌 경우.
        """
        method_name = "define_stretchRatio_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["ratio_node"] = node_name



    def define_stretchBlend_node(self , node_name ):
        """신장 효과를 섞을 blend 노드의 이름을 등록한다.

        이 항목을 지정하면 ``check_core_node()``가 scaling, ratio, condition도 확인한다.
        씬에서 만들 예정인 노드 이름을 ``work_plan['core_node']['stretch_blend_node']``에
        저장한다. 이 메서드를 호출하는 시점에는 이름만 기록한다.

        Args:
            node_name (str): 빌드에서 사용할 Maya 노드 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: ``node_name``이 문자열이 아닌 경우.
        """
        method_name = "define_stretchBlend_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["stretch_blend_node"] = node_name

    def define_pv_stretch_data(self, distance_key, pv_ratio_node, pv_blend,pv_scaleDefault ,  destination_joint):
        """PV 신장에 사용할 거리 구간, 예정 노드 이름, 대상 joint를 등록한다.

        PV는 팔꿈치나 무릎이 굽는 방향을 잡는 pole vector를 뜻한다. 앞·뒤 구간은
        ``work_plan['core_node']['pv_stretch_data']``에 각각 별도로 저장된다.
        거리 노드는 ``set_start_pv_distance()`` 또는 ``set_end_pv_distance()``로 생성한다.

        Args:
            distance_key (str): ``'start_pv_distance'`` 또는 ``'end_pv_distance'``.
            pv_ratio_node (str): 이 구간의 길이 비율을 계산할 예정 노드 이름.
            pv_blend (str): 계산된 길이와 기존 길이를 섞는 데 사용할 예정 노드 이름.
            pv_scaleDefault (str): 기본 스케일을 설정할 예정 노드 이름.
            destination_joint (str): 결과를 적용할 joint. ``define_joint()``로 먼저 등록한다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 거리 키나 노드 이름이 잘못되었거나 대상 joint가 등록되지 않은 경우.

        Example:
            >>> manager.define_pv_stretch_data(
            ...     'start_pv_distance', 'startPv_ratio', 'startPv_blend', 'startPv_scaleDefault', 'elbow_JNT'
            ... )
        """
        method_name = "define_pv_stretch_data"
        distance_keys = ("start_pv_distance", "end_pv_distance")
        if distance_key not in distance_keys:
            raise ValueError( u"> ikManager.{} : distance_key는 {} 중 하나여야 합니다.".format(method_name, distance_keys) )

        # ratio와 blend는 빌드에서 생성할 노드 이름이다.
        for field, node_name in (("pv_ratio_node", pv_ratio_node), ("pv_blend", pv_blend) , ("pv_scaleDefault", pv_scaleDefault)):
            self._exist_object_raise(node_name, method_name, False, True)
            if not node_name.strip():
                raise ValueError(u"> ikManager.{} : {} 이름이 비어 있습니다.".format(method_name, field))

        self._exist_object_raise(destination_joint, method_name, False, True)
        self._joint_raise(destination_joint, method_name, True)

        data = self._copy_data(self.pv_stretch_plan)
        data.update({
            "pv_ratio_node": pv_ratio_node,
            "pv_blend": pv_blend,
            "pv_scaleDefault": pv_scaleDefault,
            "destination_joint": destination_joint,
        })
        self.work_plan["core_node"]["pv_stretch_data"][distance_key] = data

    def define_volumeBlend_node(self , node_name ):
        """볼륨 보존 효과를 섞을 blend 노드의 이름을 등록한다.

        이 항목과 ratio를 모두 지정하면 볼륨의 divide, power, offset 이름도 필요하다.
        씬에서 만들 예정인 노드 이름을 ``work_plan['core_node']['volume_blend_node']``에
        저장한다. 이 메서드를 호출하는 시점에는 이름만 기록한다.

        Args:
            node_name (str): 빌드에서 사용할 Maya 노드 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: ``node_name``이 문자열이 아닌 경우.
        """
        method_name = "define_volumeBlend_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["volume_blend_node"] = node_name


    def define_volumeDivide_node(self , node_name ):
        """볼륨 보존 계산에서 나눗셈에 사용할 노드 이름을 등록한다.

        볼륨 보존은 뼈가 늘어날 때 가로 방향의 크기를 보정하는 기능이다.
        씬에서 만들 예정인 노드 이름을 ``work_plan['core_node']['volume_divide_node']``에
        저장한다. 이 메서드를 호출하는 시점에는 이름만 기록한다.

        Args:
            node_name (str): 빌드에서 사용할 Maya 노드 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: ``node_name``이 문자열이 아닌 경우.
        """
        method_name = "define_volumeDivide_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["volume_divide_node"] = node_name

    def define_volumePower_node(self , node_name ):
        """볼륨 보존 계산에서 거듭제곱에 사용할 노드 이름을 등록한다.

        계산에 사용할 Maya 노드의 이름을 준비한다.
        씬에서 만들 예정인 노드 이름을 ``work_plan['core_node']['volume_power_node']``에
        저장한다. 이 메서드를 호출하는 시점에는 이름만 기록한다.

        Args:
            node_name (str): 빌드에서 사용할 Maya 노드 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: ``node_name``이 문자열이 아닌 경우.
        """
        method_name = "define_volumePower_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["volume_power_node"] = node_name


    def define_volumeOffset_node(self , node_name ):
        """볼륨 보존 결과를 추가로 보정할 노드 이름을 등록한다.

        볼륨 보정용 속성은 ``add_volume_offset_attr()``에서 따로 준비한다.
        씬에서 만들 예정인 노드 이름을 ``work_plan['core_node']['volume_offset_node']``에
        저장한다. 이 메서드를 호출하는 시점에는 이름만 기록한다.

        Args:
            node_name (str): 빌드에서 사용할 Maya 노드 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: ``node_name``이 문자열이 아닌 경우.
        """
        method_name = "define_volumeOffset_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        self.work_plan["core_node"]["volume_offset_node"] = node_name
        

    def define_stretchCondition_node(self , node_name ,operation  =3):
        """신장 여부를 판단할 condition 노드의 이름과 비교 방식을 등록한다.

        condition은 두 값을 비교한 뒤 참·거짓에 따라 다른 출력을 선택하는 Maya 노드다.
        여기서는 ``work_plan['core_node']['condition_node']``에 두 설정을 저장한다.

        Args:
            node_name (str): 빌드에서 사용할 condition 노드 이름.
            operation (int): 비교 방식에 해당하는 Maya의 정수 코드. 기본값은 ``3``.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 이름이 문자열이 아니거나 연산 코드가 정수가 아닌 경우.
        """
        method_name = "define_stretchCondition_node"
        self._exist_object_raise(node_name , method_name  , False , True)
        if isinstance(operation, bool) or not isinstance(operation, int):
            raise ValueError(u"> ikManager.{} : operation은 정수여야 합니다.".format(method_name))

        self.work_plan["core_node"]["condition_node"].update({
            "name": node_name,
            "operation": operation,
        })

    def define_shape(self , item , obj_type ="locator" ):
        """Maya 노드에서 지정한 타입의 shape를 찾는다.

        transform은 위치·회전·크기를 담는 노드이고, shape는 그 아래에서 모양이나
        locator의 위치 같은 실제 데이터를 제공하는 노드다. 입력 자체가 원하는
        shape이면 그 이름을 사용하고, transform이면 바로 아래의 shape를 찾는다.

        Args:
            item (str): 검사할 transform 또는 shape 이름.
            obj_type (str): 찾을 Maya 노드 타입. 기본값은 ``'locator'``.

        Returns:
            str 또는 None: shape 이름. 자식 shape는 전체 경로이며, 없으면 ``None``.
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

    #-------------------------------------set
    def set_joint_axis(self , joint_object , primary_axis , other_axis = None , auto_set_other = True):
        """등록된 joint의 주축과 보조 축을 변경한다.

        주축은 뼈 길이 방향으로 사용하는 축이다. 저장할 때에는 모든 축을
        대문자로 바꾼다. 보조 축을 빈 목록으로 넘기면 비워 둘 수 있다.

        Args:
            joint_object (str): ``define_joint()``로 등록된 joint 이름.
            primary_axis (str): ``'X'``, ``'Y'``, ``'Z'`` 중 하나. 소문자도 가능하다.
            other_axis (list[str] 또는 tuple[str] 또는 None): 지정할 보조 축 두 개.
            auto_set_other (bool): True이면 보조 축이 None이거나 주축과 겹칠 때
                주축을 제외한 두 축을 채운다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: joint를 찾을 수 없거나 축 구성이 유효하지 않은 경우.

        Example:
            >>> manager.set_joint_axis('elbow_JNT', 'X', ('Y', 'Z'))
        """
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
                raise ValueError(u"> ikManager.{} : other_axis 요소 갯수가 2가 아니거나 중복된 요소가 존재합니다." "     > other_axis : {}" .format(pre_method_name , set_other_axis))

        if auto_set_other:
            if other_axis is None or set_primary_axis in set_other_axis:
                set_other_axis = []
                for check_axis in upper_axis:
                    if not set_primary_axis == check_axis:
                        set_other_axis.append(check_axis)
        else:
            if set_primary_axis in set_other_axis:
                raise ValueError( u"> ikManager.{} : primary_axis와 other_axis가 서로 겹칩니다." u" primary_axis : {}, other_axis : {}".format(pre_method_name, set_primary_axis, set_other_axis))

            

        self.work_plan["joints"][joint_object].update({
            "primary_axis" : set_primary_axis,
            "other_axis" : set_other_axis
            }
        )

    def set_joint_length(self , joint_object , length = None ):
        """부모 joint에서 등록된 joint로 이어지는 구간의 길이와 방향을 저장한다.

        자동 계산에서는 현재 joint의 로컬 주축 translate 절댓값을
        ``default_length``에 저장한다. 그 값이 음수이면 ``minus_value``는
        ``-1``이다. 직접 부모 joint가 없으면 길이 ``0``과 방향 ``1``을 저장한다.

        Args:
            joint_object (str): 길이를 기록할 등록된 joint 이름.
            length (int 또는 float 또는 None): 수동으로 저장할 길이. ``None``이면 자동 계산.
                수동 길이를 쓰면 방향값은 기본값인 ``1``로 저장된다.

        Returns:
            int 또는 float: ``default_length``에 저장한 길이.

        Raises:
            ValueError: joint가 등록되지 않았거나 수동 길이가 숫자가 아닌 경우.
        """
        method_name = "set_joint_length"
        set_length = 0
        set_minus_axis = 1
        self._joint_raise(joint_object , method_name , True)

        if length is None:
            parent_joints = cmds.listRelatives(joint_object, parent=True, type="joint", fullPath=True)
            if parent_joints:
                get_axis = self.work_plan["joints"][joint_object]["primary_axis"]
                get_value = cmds.getAttr("{}.translate{}".format(joint_object, get_axis))
                set_length = abs(get_value)
                if get_value < 0:
                    set_minus_axis = -1
        else:
            if isinstance(length, bool) or not isinstance(length, (int, float)):
                raise ValueError(u"> ikManager.{} : length 는 int , float 만 가능합니다.".format(method_name))
            set_length = length

        self.work_plan["joints"][joint_object].update(
            {   
                "default_length" : set_length,
                "minus_value" : set_minus_axis
            }
        )

        return set_length
    
    def set_joint_node(self , joint_object , output_node_name , slider_node_name = None):
        """joint를 구동하는 데 사용할 출력 노드 이름을 등록한다.

        이름은 ``work_plan['joints'][joint_object]``의 ``output_node``와
        ``slider_add_node``에 각각 들어간다. 씬의 실제 노드 생성은 별도 단계다.

        Args:
            joint_object (str): 작업계획에 등록된 joint 이름.
            output_node_name (str): joint로 값을 보낼 예정 노드의 이름.
            slider_node_name (str 또는 None): slider 값을 더할 예정 노드의 이름. 생략 가능.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: joint가 등록되지 않았거나 노드 이름이 문자열이 아닌 경우.
        """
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
        """joint에서 사용할 신장, 볼륨 보정, slider 옵션을 지정한다.

        세 옵션을 한 번에 저장한다. 이미 켜져 있던 옵션도 다음 호출에서
        생략하면 기본값인 False로 저장되므로, 유지할 옵션은 다시 넘겨야 한다.

        Args:
            joint_object (str): 작업계획에 등록된 joint 이름.
            stretch (bool): True이면 joint에 신장 연결을 사용하도록 표시한다.
            volume (bool): True이면 볼륨 보정 연결을 사용하도록 표시한다.
            slider (bool): True이면 slider 연결을 사용하도록 표시한다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: joint가 등록되지 않았거나 옵션에 bool 이외의 값이 전달된 경우.

        Example:
            >>> manager.set_joint_function('elbow_JNT', stretch=True, slider=True)
        """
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
        """slider 계획의 연결 대상 목록에 joint를 등록한다.

        ``destination_joint``는 slider 값이 전달될 joint 이름 목록이다.
        한 joint에는 slider 하나를 등록할 수 있다. 같은 slider에 같은 joint를
        여러 번 등록해도 하나만 남긴다. 목록 순서에는 의존하지 않는다.

        Args:
            attr_name (str): ``add_slider_attr()``로 먼저 등록한 slider 속성 이름.
            joint_object (str): slider 값을 받을 등록된 joint 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: slider 속성이나 joint를 작업계획에서 찾을 수 없거나,
                joint가 다른 slider에 이미 등록된 경우.

        Example:
            >>> manager.set_connect_slider_to_joint('elbowSlide', 'elbow_JNT')
        """
        method_name = "set_connect_slider_to_joint"
        self._exist_object_raise(attr_name, method_name , False , True )

        if not attr_name in  self.work_plan["slider_attr_plan"]:
            raise ValueError(u">ikManager.{} : attr_names : {}는 작업계획에 없습니다." .format(method_name , attr_name))
        self._joint_raise(joint_object , method_name , True)

        joint_uuid = cmds.ls(joint_object, uuid=True)[0]
        for attr_key, attr_data in self.work_plan["slider_attr_plan"].items():
            destination_joints = attr_data.get("destination_joint")
            if attr_key == attr_name or not destination_joints:
                continue
            if joint_uuid in (cmds.ls(destination_joints, uuid=True) or []):
                raise ValueError( u"> ikManager.{} : {}는 이미 {} slider에 등록돼 있습니다.".format(method_name, joint_object, attr_key) )

        get_work_joints = self.work_plan["slider_attr_plan"][attr_name]["destination_joint"]
        if not get_work_joints or joint_uuid not in (cmds.ls(get_work_joints, uuid=True) or []):
            get_work_joints.append(joint_object)

        get_work_joints = list(set(get_work_joints))

        self.work_plan["slider_attr_plan"][attr_name]["destination_joint"]= get_work_joints

    def set_scale_default(self , names , scale_attr = ".scaleX" , default_name ="scale_default" ):
        """신장 계산에 사용할 기준 스케일 속성을 등록한다.

        지정한 노드의 스케일 속성이 존재하면 기존 노드를 사용한다. 해당 속성을
        찾을 수 없으면 새 transform을 생성한다. ``work_plan['scale_default']``에는
        노드 이름과 속성 이름을 붙인 플러그 문자열이 저장된다. 예: ``'rig_CTRL.scaleX'``.

        Args:
            names (str 또는 None): 스케일을 읽을 기존 노드 이름.
            scale_attr (str): 점으로 시작하는 속성 이름. 기본값은 ``'.scaleX'``.
            default_name (str): 기존 속성을 찾지 못했을 때 만들 transform 이름.

        Returns:
            str: 사용하거나 생성한 노드의 이름.

        Raises:
            RuntimeError: Maya에서 필요한 transform을 생성할 수 없는 경우.

        Example:
            >>> node = manager.set_scale_default('rig_CTRL')
        """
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
        """PV 위치에 사용할 씬 오브젝트와 대상 IK Handle을 등록한다.

        지정한 이름의 오브젝트가 있으면 사용하고, 없으면 locator를 만든다.
        좌표를 넘기면 Maya 씬에서 월드 위치를 변경한다. 대상 IK Handle은
        나중에 연결할 수 있도록 ``work_plan['pv_point']``에 기록한다.

        Args:
            names (str): 가져오거나 만들 PV 오브젝트의 이름.
            pos (list 또는 tuple 또는 None): 월드 좌표 ``(x, y, z)``.
                ``None``이면 위치를 따로 설정하지 않는다.
            pv_constraint (str 또는 None): PV가 대상으로 삼을 기존 IK Handle의 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 이름, 좌표 또는 대상 IK Handle이 유효하지 않은 경우.

        Example:
            >>> manager.set_pv_point('elbow_PV_LOC', (2, 4, 0), pv_constraint='arm_IKH')
        """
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
        """씬에 IK Handle을 만들고 실제 노드 정보를 작업계획에 등록한다.

        IK Handle은 끝부분을 움직여 연결된 joint 체인의 자세를 제어하는 Maya 노드다.
        Maya가 반환한 실제 핸들 이름을 ``work_plan['ik_handles']``의 키로 쓰고,
        끝점 제어에 쓰는 effector 이름, solver, 시작·끝 joint를 함께 저장한다.

        Args:
            names (str): 새 IK Handle에 요청할 이름.
            start_joint (str): 체인의 시작 joint. 작업계획에 먼저 등록한다.
            end_joint (str): 체인의 끝 joint. 작업계획에 먼저 등록한다.
            set_type (str): 사용할 solver 이름. ``'ikRPsolver'`` 또는 ``'ikSCsolver'``.
            add_flag (dict 또는 None): Maya 생성 명령에 넘길 추가 옵션.
                이미 정한 이름, solver, 시작점, 끝점을 다시 지정하는 옵션은 사용할 수 없다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 입력 이름, joint, solver 또는 추가 옵션이 유효하지 않은 경우.
            RuntimeError: Maya가 지정한 체인에 IK Handle을 생성할 수 없는 경우.

        Example:
            >>> manager.set_ikHandle('arm_IKH', 'upper_JNT', 'wrist_JNT')
        """
        method_name = "set_ikHandle"
        self.ikType = ["ikRPsolver" , "ikSCsolver"]
        self._exist_object_raise(names , method_name , False , True)
        check_task = [("start_joint" , start_joint),("end_joint" ,end_joint )]

        for varname , joint in check_task:
            self._joint_raise(joint ,method_name , True )

        if not self._check_joint_descendant(method_name, start_joint, end_joint):
            raise ValueError( u"> ikManager.{} : {}는 {}의 하위 joint여야 합니다.".format(method_name, end_joint, start_joint) )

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
                raise ValueError( u"> ikManager.{} : add_flag에서 지정할 수 없는 옵션입니다: {}".format(method_name, ", ".join(sorted(conflicting_flags))) )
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
        """씬에 locator를 만들고 Maya가 반환한 이름을 돌려준다.

        오브젝트 이름을 넘기면 해당 오브젝트의 월드 위치에 locator를 만든다.
        좌표를 넘기면 지정한 월드 위치에 만들고, ``None``이면 기본 위치에 만든다.

        Args:
            names (str): 생성할 locator에 요청할 이름.
            object_or_pos (str 또는 list 또는 tuple 또는 None): 위치를 정할 입력.
                기존 오브젝트의 이름이나 X, Y, Z 숫자 세 개를 전달한다.

        Returns:
            str: 생성된 locator의 transform 이름.

        Raises:
            ValueError: locator 이름이 문자열이 아니거나, 입력 오브젝트나 좌표가 잘못된 경우.
            RuntimeError: Maya에서 오브젝트 위치를 읽거나 locator를 만들 수 없는 경우.

        Example:
            >>> locator = manager.set_locator('start_LOC')
        """
        method_name = "set_locator"
        self._exist_object_raise(names,method_name , False , True)
        pos_t = None

        if isinstance(object_or_pos, self.string_type):
            self._exist_object_raise(object_or_pos, method_name)
            pos_t = cmds.xform(object_or_pos, ws=True, q=True, t=True)
        elif isinstance(object_or_pos, (list, tuple)):
            if not len(object_or_pos) == 3:
                raise ValueError( u"> ikManager.{} : {}에는 좌표가 3개 있어야 합니다.".format(method_name, object_or_pos) )
            if not all(isinstance(element, (int, float)) and not isinstance(element, bool) for element in object_or_pos):
                raise ValueError( u"> ikManager.{} : {}의 좌표는 int 또는 float이어야 합니다.".format(method_name, object_or_pos) )
            pos_t = object_or_pos
        elif object_or_pos is not None:
            raise ValueError( u"> ikManager.{} : {}는 오브젝트 이름 또는 좌표 목록이어야 합니다.".format(method_name, object_or_pos) )

        locator = cmds.spaceLocator(n = names)[0]

        if pos_t is not None:
            cmds.xform(locator , ws =1 , t =pos_t)

        return locator



    def set_stretch_distance(self , names , start_locater , end_locater ):
        """시작 locator와 끝 locator 사이의 거리를 잴 노드를 만든다.

        씬에 거리 노드를 만들고 locator의 월드 좌표를 연결한다. 두 위치 중
        하나가 움직이면 거리값이 갱신된다. 만든 거리 노드와 입력 locator들의
        정보는 ``work_plan['distance']['stretch_distance']``에 저장된다.

        Args:
            names (str): 생성할 거리 노드에 요청할 이름.
            start_locater (str): 시작 위치의 locator transform 또는 shape 이름.
            end_locater (str): 끝 위치의 locator transform 또는 shape 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 두 입력 중 하나를 locator로 찾을 수 없는 경우.

        Example:
            >>> manager.set_stretch_distance('stretch_DIST', 'start_LOC', 'end_LOC')
        """
        self._set_distance_plan("stretch_distance", names, start_locater, end_locater)

    def set_start_pv_distance(self , names , start_locater , end_locater ):
        """시작 locator와 PV locator 사이의 거리를 잴 노드를 만든다.

        씬에 거리 노드를 만들고 locator의 월드 좌표를 연결한다. 두 위치 중
        하나가 움직이면 거리값이 갱신된다. 만든 거리 노드와 입력 locator들의
        정보는 ``work_plan['distance']['start_pv_distance']``에 저장된다.

        Args:
            names (str): 생성할 거리 노드에 요청할 이름.
            start_locater (str): 시작 위치의 locator transform 또는 shape 이름.
            end_locater (str): PV 위치의 locator transform 또는 shape 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 두 입력 중 하나를 locator로 찾을 수 없는 경우.

        Example:
            >>> manager.set_start_pv_distance('startPv_DIST', 'start_LOC', 'pv_LOC')
        """
        self._set_distance_plan("start_pv_distance", names, start_locater, end_locater)
        
    def set_end_pv_distance(self , names , start_locater , end_locater ):
        """PV locator와 끝 locator 사이의 거리를 잴 노드를 만든다.

        씬에 거리 노드를 만들고 locator의 월드 좌표를 연결한다. 두 위치 중
        하나가 움직이면 거리값이 갱신된다. 만든 거리 노드와 입력 locator들의
        정보는 ``work_plan['distance']['end_pv_distance']``에 저장된다.

        Args:
            names (str): 생성할 거리 노드에 요청할 이름.
            start_locater (str): PV 위치의 locator transform 또는 shape 이름.
            end_locater (str): 끝 위치의 locator transform 또는 shape 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 두 입력 중 하나를 locator로 찾을 수 없는 경우.

        Example:
            >>> manager.set_end_pv_distance('endPv_DIST', 'pv_LOC', 'end_LOC')
        """
        self._set_distance_plan("end_pv_distance", names, start_locater, end_locater)

    #------------------------------------------------------------------------get
    def get_correct_pv_pos(self , start_pos , middle_pos , end_pos , scalar = 1):
        """시작, 중간, 끝 joint의 좌표를 이용해 PV를 배치할 위치를 계산한다.

        중간점을 시작→끝 직선에 내려 찍은 점을 구한다. 그 점에서 원래 중간점으로
        향하는 방향을 찾고, 중간점에서 그 방향으로 더 이동한 좌표를 반환한다.
        이 함수는 좌표만 계산하므로 반환값을 ``set_pv_point()``에 넘겨 배치할 수 있다.

        Args:
            start_pos (list 또는 tuple): 시작점의 좌표 ``(x, y, z)``.
            middle_pos (list 또는 tuple): 중간점의 좌표 ``(x, y, z)``.
            end_pos (list 또는 tuple): 끝점의 좌표 ``(x, y, z)``.
            scalar (int 또는 float): 중간점에서 이동할 거리에 곱할 값. 기본값은 ``1``.

        Returns:
            list[float]: 계산한 PV 위치 ``[x, y, z]``.

        Raises:
            ValueError: 좌표가 숫자 3개로 구성되지 않았거나 ``scalar``가 숫자가 아닌 경우.
            ZeroDivisionError: 시작점과 끝점이 같아 방향을 구할 수 없는 경우.

        Example:
            >>> manager.get_correct_pv_pos((0, 0, 0), (1, 1, 0), (2, 0, 0))
            [1.0, 2.0, 0.0]
        """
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
        """신장 강도를 조절할 숫자 속성을 추가하고 기록한다.

        속성이 없으면 씬에 만들고, 이미 있으면 최소·최대 제한을 조정한다.
        ``setRange``는 한 범위의 숫자를 다른 범위로 변환하는 노드다.
        여기서는 이름과 범위를 ``work_plan['stretch_switch_attr']``에 기록한다.
        검사 시에는 이 변환에 사용할 숫자 범위가 필요하다.

        Args:
            target (str): 속성을 추가할 기존 Maya 오브젝트 이름.
            attr_name (str): 새 속성의 이름. 예를 들어 ``'stretch'``.
            set_range_node_name (str): 빌드에서 사용할 setRange 노드의 이름.
            min (int 또는 float 또는 None): 속성의 최소값. 기본값은 ``0``.
            max (int 또는 float 또는 None): 속성의 최대값. 기본값은 ``10``.
                Maya 속성의 제한을 없애려면 해당 인자로 ``None``을 넘긴다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 대상, 속성 이름 또는 숫자 범위가 유효하지 않은 경우.

        Example:
            >>> manager.add_stretch_attr('arm_IK_CTRL', 'stretch', 'stretch_SR')
        """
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
        """PV 신장 강도를 조절할 숫자 속성을 추가하고 기록한다.

        속성이 없으면 씬에 만들고, 이미 있으면 최소·최대 제한을 조정한다.
        ``setRange``는 한 범위의 숫자를 다른 범위로 변환하는 노드다.
        여기서는 이름과 범위를 ``work_plan['pv_stretch_attr']``에 기록한다.
        검사 시에는 이 변환에 사용할 숫자 범위가 필요하다.

        Args:
            target (str): 속성을 추가할 기존 Maya 오브젝트 이름.
            attr_name (str): 새 속성의 이름. 예를 들어 ``'stretch'``.
            set_range_node_name (str): 빌드에서 사용할 setRange 노드의 이름.
            min (int 또는 float 또는 None): 속성의 최소값. 기본값은 ``0``.
            max (int 또는 float 또는 None): 속성의 최대값. 기본값은 ``10``.
                Maya 속성의 제한을 없애려면 해당 인자로 ``None``을 넘긴다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 대상, 속성 이름 또는 숫자 범위가 유효하지 않은 경우.

        Example:
            >>> manager.add_pv_stretch_attr('arm_IK_CTRL', 'pvStretch', 'pvStretch_SR')
        """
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
        """볼륨 보존 강도를 조절할 숫자 속성을 추가하고 기록한다.

        속성이 없으면 씬에 만들고, 이미 있으면 최소·최대 제한을 조정한다.
        ``setRange``는 한 범위의 숫자를 다른 범위로 변환하는 노드다.
        여기서는 이름과 범위를 ``work_plan['volume_switch_attr']``에 기록한다.
        검사 시에는 이 변환에 사용할 숫자 범위가 필요하다.

        Args:
            target (str): 속성을 추가할 기존 Maya 오브젝트 이름.
            attr_name (str): 새 속성의 이름. 예를 들어 ``'stretch'``.
            set_range_node_name (str): 빌드에서 사용할 setRange 노드의 이름.
            min (int 또는 float 또는 None): 속성의 최소값. 기본값은 ``0``.
            max (int 또는 float 또는 None): 속성의 최대값. 기본값은 ``10``.
                Maya 속성의 제한을 없애려면 해당 인자로 ``None``을 넘긴다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 대상, 속성 이름 또는 숫자 범위가 유효하지 않은 경우.

        Example:
            >>> manager.add_volume_attr('arm_IK_CTRL', 'volume', 'volume_SR')
        """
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
        """볼륨을 추가 보정할 속성을 씬에 만들고 계획에 저장한다.

        ``min``과 ``max``는 Maya 속성의 제한으로 각각 적용된다. 두 범위값,
        ``result_max``, ``set_range_node_name``을 모두 제공하면 변환 정보도
        ``work_plan['volume_offset_attr']``에 저장한다. 속성만 따로 추가할 수 있다.

        Args:
            target (str): 속성을 추가할 기존 Maya 오브젝트 이름.
            attr_name (str): 새 속성의 이름.
            set_range_node_name (str 또는 None): 빌드에서 사용할 setRange 노드 이름.
            min (int 또는 float 또는 None): 속성의 최소 제한과 매핑의 입력 시작값.
            max (int 또는 float 또는 None): 속성의 최대 제한과 매핑의 입력 끝값.
            result_max (int 또는 float 또는 None): 입력이 ``max``에 도달할 때의 출력값.
                매핑 계획에서는 ``set_ratio``라는 키에 저장된다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 대상이 없거나 속성 이름 또는 제한값이 잘못된 경우.

        Example:
            >>> manager.add_volume_offset_attr('arm_IK_CTRL', 'volumeOffset', min=0, max=10)
        """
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
        """씬에 slider 속성을 만들고 연결 대상 목록을 준비한다.

        같은 속성 이름으로 다시 호출하면 해당 slider 계획이 새 항목으로 교체된다.
        대상 joint를 연결할 계획은 ``set_connect_slider_to_joint()``로 등록한다.
        두 범위값, 출력값, 노드 이름을 함께 넘기면 setRange 계획도 저장한다.

        Args:
            target (str): 속성을 추가할 기존 Maya 오브젝트 이름.
            attr_name (str): 새 속성의 이름.
            set_range_node_name (str 또는 None): 빌드에서 사용할 setRange 노드 이름.
            min (int 또는 float 또는 None): 속성의 최소 제한과 매핑의 입력 시작값.
            max (int 또는 float 또는 None): 속성의 최대 제한과 매핑의 입력 끝값.
            result_max (int 또는 float 또는 None): 입력이 ``max``에 도달할 때의 출력값.
                매핑 계획에서는 ``set_ratio``라는 키에 저장된다.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 대상이 없거나 속성 이름 또는 제한값이 잘못된 경우.

        Example:
            >>> manager.add_slider_attr('arm_IK_CTRL', 'elbowSlide')
            >>> manager.set_connect_slider_to_joint('elbowSlide', 'elbow_JNT')
        """
        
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

    def check_all_plan(self):
        """현재 작업계획을 기존 검사 메서드 여덟 개로 확인한다.

        스케일, 속성, core 노드, 거리, slider, joint, 컨트롤, IK Handle을 순서대로
        검사한다. 각 메서드의 출력은 끄고, 반환된 메시지를 줄바꿈으로 이어서
        마지막에 한 번 출력한다.

        Returns:
            str: 모든 오류를 모은 문자열. 모두 통과하면 출력 없이 ``''``를 반환한다.

        Example:
            >>> errors = manager.check_all_plan()
            >>> if not errors:
            ...     print('검사 통과')
        """
        checks = (
            self.check_scaling,
            self.check_attr,
            self.check_core_node,
            self.check_distance,
            self.check_slider_attr,
            self.check_joints,
            self.check_ctrl,
            self.check_ikhandle,
        )
        errors = []

        # 각 검사의 개별 출력은 끄고, 반환된 오류 메시지만 모은다.
        for check in checks:
            message = check(run_print=False)
            if message:
                errors.append(message)

        # 오류가 있으면 한 번에 출력한다. 모두 통과하면 빈 문자열을 반환한다.
        string = u"\n".join(errors)
        if string:
            print(string)
        return string

    def check_scaling(self, run_print=True):
        """기준 스케일 속성과 스케일 보정 노드 이름을 검사한다.

        기준 스케일은 ``rig_CTRL.scaleX``처럼 씬에 존재하는 ``노드.속성``을
        가리켜야 한다. 보정 노드는 앞으로 생성할 항목이므로 이름이 입력됐는지
        확인한다.

        Args:
            run_print (bool): True이면 오류가 있을 때 Maya 콘솔에 출력한다.

        Returns:
            str: 발견한 오류 메시지. 검사를 통과하면 빈 문자열 ``''``.
        """
        method_name = "check_scaling"
        scaleDefault = self.work_plan.get("scale_default")
        scaling_node = self.work_plan["core_node"].get("scaling_node")
        errors = []

        for field, item, check_exist in (
            ("scale_default", scaleDefault, True),
            ("scaling_node", scaling_node, False),
        ):
            message = self._check_item(
                item, method_name, var_string=field, check_exist=check_exist, run_print=False
            )
            if not message and not check_exist and not item.strip():
                message = u"> ikManager.{} : {}의 노드 이름이 비어 있습니다.".format(method_name, field)
            elif not message and check_exist and "." not in item:
                message = u"> ikManager.{} : {}는 Maya 속성 플러그여야 합니다.".format(method_name, field)
            if message:
                errors.append(message)

        string = u"\n".join(errors)
        if run_print and string:
            print(string)
        return string

    def check_attr(self , run_print=True ):
        """신장과 볼륨용 속성 및 setRange 계획을 검사한다.

        모든 값이 ``None``인 속성 계획은 등록하지 않은 것으로 보고 건너뛴다.
        등록된 계획의 ``노드.속성``이 실제로 있는지 확인한다. 매핑의 범위값은
        숫자, 예정 setRange 이름은 문자열이어야 한다. 볼륨 offset은 속성만
        추가하는 형태도 허용한다.

        Args:
            run_print (bool): True이면 오류가 있을 때 Maya 콘솔에 출력한다.

        Returns:
            str: 발견한 오류 메시지. 검사를 통과하면 빈 문자열 ``''``.
        """
        method_name = "check_attr"
        errors = []

        attr_keys = ("stretch_switch_attr", "volume_switch_attr", "pv_stretch_attr", "volume_offset_attr")

        for attr_key in attr_keys:
            attr_data = self.work_plan[attr_key]
            if all(value is None for value in attr_data.values()):
                continue
            is_offset = attr_key == "volume_offset_attr"

            # 속성 이름은 단독으로 조회할 수 없으므로 '대상.속성'을 검사한다.
            target = attr_data.get("object")
            attr_name = attr_data.get("attr_name")
            target_error = self._check_item(target, method_name, u"{}.object".format(attr_key), run_print=False)
            label = u"{}.attr_name".format(attr_key)
            attr_error = self._check_item(attr_name, method_name, label, check_exist=False, run_print=False)
            if not target_error and not attr_error:
                attr_error = self._check_item(u"{}.{}".format(target, attr_name), method_name, label, run_print=False)
            errors.extend(message for message in (target_error, attr_error) if message)

            # volume offset은 매핑 없이 속성만 추가할 수 있다.
            mapping_keys = ("min", "max", "set_range_node", "set_ratio") if is_offset else ("min", "max", "set_range_node")
            if is_offset and all(attr_data.get(key) is None for key in mapping_keys):
                continue
            for key in mapping_keys:
                value = attr_data.get(key)
                if key == "set_range_node":
                    # setRange는 빌드에서 만들 예정이므로 지금은 이름만 검사한다.
                    if not isinstance(value, self.string_type) or not value.strip():
                        errors.append(u"> ikManager.{} : {}.{}는 노드 이름이어야 합니다.".format(method_name, attr_key, key))
                elif isinstance(value, bool) or not isinstance(value, (int, float)):
                    errors.append(u"> ikManager.{} : {}.{}는 숫자여야 합니다.".format(method_name, attr_key, key))

        string = u"\n".join(errors)
        if run_print and string:
            print(string)
        return string

    def check_core_node(self, run_print=True ):
        """등록한 기능에 필요한 core 노드 이름과 PV 신장 설정을 검사한다.

        stretch blend가 지정되면 scaling, ratio, condition을 확인한다.
        volume blend와 ratio가 모두 지정되면 divide, power, offset을 확인한다.
        PV 신장은 각 구간의 노드 이름과 등록된 대상 joint를 확인한다.
        예정 노드 이름은 생성 전에 검사할 수 있고, 실제 PV 거리 노드는
        ``check_distance()``에서 확인한다.

        Args:
            run_print (bool): True이면 오류가 있을 때 Maya 콘솔에 출력한다.

        Returns:
            str: 발견한 오류 메시지. 검사를 통과하면 빈 문자열 ``''``.
        """
        method_name = "check_core_node"
        errors = []

        core_node_data = self.work_plan["core_node"]
        stretch_blend_node = core_node_data.get("stretch_blend_node")
        volume_blend_node = core_node_data.get("volume_blend_node")
        ratio_node = core_node_data.get("ratio_node")
        task_keys = []

        # stretch blend를 지정했을 때 scaling, ratio, condition이 필요하다.
        if stretch_blend_node is not None:
            task_keys.extend(("stretch_blend_node", "scaling_node", "ratio_node"))

        # volume의 계산 노드는 volume blend와 ratio가 모두 있을 때 검사한다.
        if volume_blend_node is not None:
            task_keys.append("volume_blend_node")
            if ratio_node is not None:
                if "ratio_node" not in task_keys:
                    task_keys.append("ratio_node")
                task_keys.extend(("volume_divide_node", "volume_power_node", "volume_offset_node"))

        node_names = [(key, core_node_data.get(key)) for key in task_keys]
        if stretch_blend_node is not None:
            condition_node = core_node_data.get("condition_node")
            if not isinstance(condition_node, dict):
                errors.append(u"> ikManager.{} : condition_node는 딕셔너리여야 합니다.".format(method_name))
            else:
                node_names.append(("condition_node.name", condition_node.get("name")))
                operation = condition_node.get("operation")
                if isinstance(operation, bool) or not isinstance(operation, int):
                    errors.append(u"> ikManager.{} : condition_node.operation은 정수여야 합니다.".format(method_name))

        # 등록된 PV 거리마다 예정 노드 이름과 실제 대상 joint를 확인한다.
        pv_stretch_data = core_node_data.get("pv_stretch_data")
        if pv_stretch_data is not None and not isinstance(pv_stretch_data, dict):
            errors.append(u"> ikManager.{} : pv_stretch_data는 딕셔너리여야 합니다.".format(method_name))
        elif pv_stretch_data:
            distance_keys = ("start_pv_distance", "end_pv_distance")
            for distance_key, data in pv_stretch_data.items():
                label = u"pv_stretch_data.{}".format(distance_key)
                if distance_key not in distance_keys:
                    errors.append(u"> ikManager.{} : {}는 유효한 PV 거리 키가 아닙니다.".format(method_name, label))
                    continue
                if not isinstance(data, dict):
                    errors.append(u"> ikManager.{} : {}는 딕셔너리여야 합니다.".format(method_name, label))
                    continue

                for key in ("pv_ratio_node", "pv_blend"):
                    node_names.append((u"{}.{}".format(label, key), data.get(key)))

                destination_joint = data.get("destination_joint")
                joint_label = u"{}.destination_joint".format(label)
                message = self._check_item(destination_joint, method_name, joint_label, run_print=False)
                if message:
                    errors.append(message)
                    continue

                joint_paths = cmds.ls(destination_joint, long=True, objectsOnly=True) or []
                if (
                    destination_joint not in self.work_plan["joints"] or "." in destination_joint
                    or not len(joint_paths) == 1 or not cmds.nodeType(joint_paths[0]) == "joint"
                ):
                    errors.append(u"> ikManager.{} : {}는 등록된 joint여야 합니다.".format(method_name, joint_label))

        # 빌드에서 생성할 노드이므로 이름을 확인한다.
        for label, node_name in node_names:
            message = self._check_item(node_name, method_name, label, check_exist=False, run_print=False)
            if not message and not node_name.strip():
                message = u"> ikManager.{} : {}의 노드 이름이 비어 있습니다.".format(method_name, label)
            if message:
                errors.append(message)

        string = u"\n".join(errors)
        if run_print and string:
            print(string)
        return string

    def check_distance(self , run_print = True):
        """거리 노드와 locator가 씬에 있고 전체 길이가 숫자인지 검사한다.

        시작점과 끝점 사이를 재는 stretch 거리와 ``joint_total_length``는
        항상 확인한다. PV 거리는 설정했거나 PV 신장이 참조한 구간만 확인한다.
        예를 들어 앞 구간만 등록하면 뒤 구간 거리를 비워 둘 수 있다.

        Args:
            run_print (bool): True이면 오류가 있을 때 Maya 콘솔에 출력한다.

        Returns:
            str: 발견한 오류 메시지. 검사를 통과하면 빈 문자열 ``''``.
        """
        method_name = "check_distance"
        errors = []
        distance_data = self.work_plan["distance"]
        pv_stretch_data = self.work_plan["core_node"].get("pv_stretch_data")
        if not isinstance(pv_stretch_data, dict):
            pv_stretch_data = {}
        tasks = ("stretch_distance", "start_pv_distance", "end_pv_distance")

        for task_key in tasks:
            data = distance_data[task_key]
            # PV stretch가 참조하는 구간은 거리 설정이 비어 있어도 검사한다.
            if (
                not task_key == "stretch_distance"
                and task_key not in pv_stretch_data
                and all(value is None for value in data.values())
            ):
                continue

            for key in ("name","transform","start_locator","start_transform","end_locator","end_transform" ):
                isdata = data.get(key)
                message = self._check_item(isdata ,method_name , "{}.{}".format(task_key , key) , run_print=False)
                if message:
                    errors.append(message)

        isTotalLength = distance_data.get("joint_total_length")
        # 전체 길이는 씬 노드가 아닌 숫자다.
        if isinstance(isTotalLength, bool) or not isinstance(isTotalLength, (int, float)) or not isTotalLength >= 0:
            errors.append(u"> ikManager.{} : joint_total_length는 0 이상의 숫자여야 합니다.".format(method_name))

        string = u"\n".join(errors)
        if run_print and string:
            print(string)
        return string
    
    def check_slider_attr(self, run_print = True):
        """등록된 slider의 속성, 선택 매핑값, 연결 대상 joint를 검사한다.

        ``min``, ``max``, ``set_range_node``, ``set_ratio``는 각각 선택 항목이다.
        ``None``은 건너뛰고 지정한 값의 타입을 확인한다. 연결 대상이 있다면
        씬에 존재하고 ``define_joint()``로 등록된 joint인지 확인한다.

        Args:
            run_print (bool): True이면 오류가 있을 때 Maya 콘솔에 출력한다.

        Returns:
            str: 발견한 오류 메시지. 검사를 통과하면 빈 문자열 ``''``.
        """
        method_name = "check_slider_attr"
        errors = []
        slider_data = self.work_plan["slider_attr_plan"]

        # 각 slider 계획은 속성 이름을 키로 하는 딕셔너리에 들어 있다.
        for attr_key, attr_data in slider_data.items():
            target = attr_data.get("object")
            attr_name = attr_data.get("attr_name")
            target_error = self._check_item(target, method_name, u"{}.object".format(attr_key), run_print=False)
            label = u"{}.attr_name".format(attr_key)
            attr_error = self._check_item(attr_name, method_name, label, check_exist=False, run_print=False)
            if not target_error and not attr_error:
                attr_error = self._check_item(u"{}.{}".format(target, attr_name), method_name, label, run_print=False)
            errors.extend(message for message in (target_error, attr_error) if message)

            # 매핑 항목은 각각 선택 사항이다. 값을 지정한 항목만 검사한다.
            mapping_keys = ("min", "max", "set_range_node", "set_ratio")
            for key in mapping_keys:
                value = attr_data.get(key)
                if value is None:
                    continue
                if key == "set_range_node":
                    if not isinstance(value, self.string_type) or not value.strip():
                        errors.append(u"> ikManager.{} : {}.{}는 노드 이름이어야 합니다.".format(method_name, attr_key, key))
                elif isinstance(value, bool) or not isinstance(value, (int, float)):
                    errors.append(u"> ikManager.{} : {}.{}는 숫자여야 합니다.".format(method_name, attr_key, key))

            # 지정된 연결 대상은 씬에 있고 작업계획에 등록된 joint여야 한다.
            destination_joints = attr_data.get("destination_joint")
            if not isinstance(destination_joints, (list, tuple)):
                errors.append(u"> ikManager.{} : {}.destination_joint는 목록이어야 합니다.".format(method_name, attr_key))
                continue
            for i, joint in enumerate(destination_joints):
                label = u"{}.destination_joint[{}]".format(attr_key, i)
                message = self._check_item(joint, method_name, label, run_print=False)
                if message:
                    errors.append(message)
                    continue
                joint_paths = cmds.ls(joint, long=True, objectsOnly=True) or []
                if (
                    joint not in self.work_plan["joints"] or "." in joint
                    or not len(joint_paths) == 1 or not cmds.nodeType(joint_paths[0]) == "joint"
                ):
                    errors.append(u"> ikManager.{} : {}는 등록된 joint여야 합니다.".format(method_name, label))

        string = u"\n".join(errors)
        if run_print and string:
            print(string)
        return string

    def check_joints(self, run_print=True):
        """등록된 joint와 각 joint의 설정값을 검사한다.

        등록 항목이 있어야 하며, 노드 이름은 씬의 joint 하나를 가리켜야 한다.
        주축·보조 축, 기본 길이, 방향값, 연결 옵션을 확인한다. 말단 joint에는
        길이 0을 허용하며, 출력 노드 이름은 지정된 경우에만 검사한다.

        Args:
            run_print (bool): True이면 오류가 있을 때 Maya 콘솔에 출력한다.

        Returns:
            str: 발견한 오류 메시지. 검사를 통과하면 빈 문자열 ``''``.
        """
        method_name = "check_joints"
        joints = self.work_plan["joints"]
        errors = []

        # joint가 하나도 없으면 먼저 등록이 필요하다는 메시지를 남긴다.
        if not joints:
            errors.append(u"> ikManager.{} : 작업계획에 joint가 없습니다.".format(method_name))

        for joint_object, joint_data in joints.items():
            # 노드가 씬에 있고, 이름으로 정확히 하나의 joint를 찾을 수 있어야 한다.
            message = self._check_item(joint_object, method_name, var_string=joint_object, run_print=False)
            if message:
                errors.append(message)
            else:
                joint_paths = cmds.ls(joint_object, long=True, objectsOnly=True) or []
                if "." in joint_object or not len(joint_paths) == 1 or not cmds.nodeType(joint_paths[0]) == "joint":
                    errors.append(u"> ikManager.{} : {}는 하나의 joint여야 합니다.".format(method_name, joint_object))

            if not joint_data.get("name") == joint_object:
                errors.append(u"> ikManager.{} : {}.name이 등록 이름과 일치해야 합니다.".format(method_name, joint_object))

            # 보조 축은 생략할 수 있다. 지정한 경우에는 주축과 다른 두 축이어야 한다.
            primary_axis = joint_data.get("primary_axis")
            other_axis = joint_data.get("other_axis")
            if primary_axis not in self.axis:
                errors.append(u"> ikManager.{} : {}.primary_axis는 X, Y, Z 중 하나여야 합니다.".format(method_name, joint_object))

            if not isinstance(other_axis, (list, tuple)):
                errors.append(u"> ikManager.{} : {}.other_axis는 목록이어야 합니다.".format(method_name, joint_object))
            elif other_axis:
                if not len(other_axis) == 2 or any(axis not in self.axis for axis in other_axis):
                    errors.append(u"> ikManager.{} : {}.other_axis에는 축 두 개가 필요합니다.".format(method_name, joint_object))
                elif primary_axis in self.axis and not len({axis.upper() for axis in tuple(other_axis) + (primary_axis,)}) == 3:
                    errors.append(u"> ikManager.{} : {}의 주축과 보조 축은 서로 달라야 합니다.".format(method_name, joint_object))

            # 말단 joint의 길이 0도 유효하다. 방향은 minus_value에 따로 저장한다.
            default_length = joint_data.get("default_length")
            minus_value = joint_data.get("minus_value")
            if isinstance(default_length, bool) or not isinstance(default_length, (int, float)) or not default_length >= 0:
                errors.append(u"> ikManager.{} : {}.default_length는 0 이상의 숫자여야 합니다.".format(method_name, joint_object))
            if isinstance(minus_value, bool) or minus_value not in (-1, 1):
                errors.append(u"> ikManager.{} : {}.minus_value는 -1 또는 1이어야 합니다.".format(method_name, joint_object))

            for key in ("connect_stretch", "connect_volume", "connect_slider"):
                if not isinstance(joint_data.get(key), bool):
                    errors.append(u"> ikManager.{} : {}.{}는 bool이어야 합니다.".format(method_name, joint_object, key))

            # 출력 노드는 나중에 만들므로, 지정한 경우 이름만 검사한다.
            for key in ("output_node", "slider_add_node"):
                node_name = joint_data.get(key)
                if node_name is not None and (not isinstance(node_name, self.string_type) or not node_name.strip()):
                    errors.append(u"> ikManager.{} : {}.{}는 노드 이름이어야 합니다.".format(method_name, joint_object, key))

        # 오류를 한 줄씩 모아 반환하고, 요청된 경우에만 콘솔에 출력한다.
        string = u"\n".join(errors)
        if run_print and string:
            print(string)
        return string

    def check_ctrl(self, run_print=True):
        """등록된 컨트롤 이름이 씬의 transform 하나를 가리키는지 확인한다.

        ``work_plan['ctrl']``에서 이름을 읽는다. 이름이 비었거나 여러 오브젝트와
        일치하면 오류다. ``arm_CTRL.translateX``처럼 속성을 가리키는 값도 거부한다.

        Args:
            run_print (bool): True이면 오류가 있을 때 Maya 콘솔에 출력한다.

        Returns:
            str: 발견한 오류 메시지. 검사를 통과하면 빈 문자열 ``''``.
        """
        method_name = "check_ctrl"
        ctrl = self.work_plan.get("ctrl")

        # ctrl이 지정됐는지, 그 이름이 씬에 존재하는지 먼저 확인한다.
        string = self._check_item(ctrl, method_name, var_string="ctrl", run_print=False)
        if not string:
            # 속성 이름을 거르고, 하나의 transform 노드인지 확인한다.
            ctrl_paths = cmds.ls(ctrl, long=True, objectsOnly=True) or []
            if "." in ctrl or not len(ctrl_paths) == 1 or not cmds.objectType(ctrl_paths[0], isAType="transform"):
                string = u"> ikManager.{} : ctrl은 하나의 transform이어야 합니다.".format(method_name)

        if run_print and string:
            print(string)
        return string

    def check_ikhandle(self, run_print=True):
        """등록된 IK Handle 계획과 선택적인 PV 설정을 검사한다.

        핸들, effector, 시작·끝 joint의 이름과 씬 노드 타입을 확인한다.
        계획에 적힌 solver 이름은 허용 목록과 비교한다. PV 대상 핸들이 있으면
        Maya에서 그 핸들의 실제 solver를 읽어 ``ikRPsolver``인지 확인한다.

        Args:
            run_print (bool): True이면 오류가 있을 때 Maya 콘솔에 출력한다.

        Returns:
            str: 발견한 오류 메시지. 검사를 통과하면 빈 문자열 ``''``.
        """
        method_name = "check_ikhandle"
        pv_data = self.work_plan.get("pv_point") or {}
        ik_datas = self.work_plan.get("ik_handles") or {}
        errors = []

        for ik_handle, ik_data in ik_datas.items():
            ik_type = ik_data.get("type")
            if ik_type not in self.ikType:
                errors.append(
                    u"> ikManager.{} : {}의 solver {}는 {} 중 하나여야 합니다."
                    .format(method_name, ik_handle, ik_type, self.ikType)
                )

            # 이름이 같은 다른 타입의 노드가 있어도 통과시키지 않는다.
            for key, node_type in (
                ("name", "ikHandle"), ("effector", "ikEffector"),
                ("start_joint", "joint"), ("end_joint", "joint"),
            ):
                item = ik_data.get(key)
                label = u"{}.{}".format(ik_handle, key)
                message = self._check_item(item, method_name, var_string=label, run_print=False)
                if message:
                    errors.append(message)
                    continue
                node_paths = cmds.ls(item, long=True, objectsOnly=True) or []
                if "." in item or not len(node_paths) == 1 or not cmds.nodeType(node_paths[0]) == node_type:
                    errors.append(u"> ikManager.{} : {}는 하나의 {} 노드를 가리켜야 합니다.".format(method_name, label, node_type))

        pv = pv_data.get("name")
        pv_constraint = pv_data.get("pv_constraint")

        if pv is not None or pv_constraint is not None:
            message = self._check_item(
                pv, method_name, var_string="pv_point.name", run_print=False
            )
            if message:
                errors.append(message)

        if pv_constraint is not None:
            message = self._check_item(
                pv_constraint, method_name, var_string="pv_point.pv_constraint", run_print=False
            )
            if message:
                errors.append(message)
            else:
                # 대상이 정확히 하나의 IK Handle일 때 solver를 조회한다.
                pv_paths = cmds.ls(pv_constraint, long=True, objectsOnly=True) or []
                if "." in pv_constraint or not len(pv_paths) == 1 or not cmds.nodeType(pv_paths[0]) == "ikHandle":
                    errors.append(
                        u"> ikManager.{} : {}는 하나의 ikHandle을 가리켜야 합니다."
                        .format(method_name, pv_constraint)
                    )
                elif not cmds.ikHandle(pv_paths[0], query=True, solver=True) == "ikRPsolver":
                    errors.append(
                        u"> ikManager.{} : PV 대상 {}는 ikRPsolver를 사용해야 합니다."
                        .format(method_name, pv_constraint)
                    )

        string = u"\n".join(errors)
        if run_print and string:
            print(string)
        return string

    #------------------------------------------------------------------------build
    def build_core_node(self):
        method_name = "build_core_node"
        errors = [
            self.check_core_node(run_print=False),
            self.check_scaling(run_print=False)
            ]

        string = u"\n".join(error for error in errors if error)
        core_node_data = self.work_plan.get("core_node")


        if string:
            raise ValueError(string)
        
        total_length = self.work_plan["distance"].get("joint_total_length")
        if core_node_data.get("scaling_node") and total_length is None:
            raise ValueError(u"> ikManager : {} total_length 값이 None 입니다." .format(method_name))
        
        distance_node = self.work_plan["distance"]["stretch_distance"].get("name")
        if core_node_data.get("ratio_node") and distance_node is None:
            raise ValueError(u"> ikManager : {} stretch_distance 이 None 입니다.".format(method_name))

        is_pv_stretch_data = core_node_data.get("pv_stretch_data") or {}
        for distance_key in is_pv_stretch_data:
            pv_distance_node = self.work_plan["distance"][distance_key].get("name")
            if not pv_distance_node or not cmds.objExists(pv_distance_node + ".distance"):
                raise ValueError( u"> ikManager.{} : {}의 거리 노드가 없습니다.".format(method_name, distance_key) )
        
        scaling_node = None
        ratio_node = None
        condition_node = None
        stretch_blend_node = None
        volume_blend_node =None
        volume_divide_node = None
        volume_power_node = None
        volume_offset_node = None
        pv_stretch_data = None
        #----------------------------------------------------------scaling
        scale_default = self.work_plan.get("scale_default")
        
        if core_node_data.get("scaling_node") and scale_default and total_length:
            scaling_node = core_node_data.get("scaling_node")
            set_scaling_data = {
                "input1X": {"value" : total_length},
            }
            cnt_scaling_data = [
                (scale_default , "input2X"),
            ]

            if cmds.objExists(scaling_node):
                if not self._exist_node(scaling_node, "multiplyDivide"):
                    raise ValueError( u"> ikManager.{} : {}는 multiplyDivide 노드여야 합니다.".format(method_name, scaling_node)  )
                for planned_source, input_attr in cnt_scaling_data:
                    if not cmds.objExists(planned_source):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                # 작업계획이 관리하는 연결을 해제하고 아래에서 다시 연결한다.
                break_result = self._break_connect_node(
                    scaling_node,
                    method_name,
                    brk_sources_list=[(None, "input2X")],
                )

                # 다른 노드가 값을 공급하는 속성에는 초기값을 다시 쓰지 않는다.
                for input_attr in list(set_scaling_data):
                    input_plug = "{}.{}".format(scaling_node, input_attr)
                    if cmds.connectionInfo(input_plug, isDestination=True):
                        del set_scaling_data[input_attr]
                scaling_node, connect_result = self._set_attr_connect_node(
                    scaling_node,
                    method_name,
                    set_value_dict=set_scaling_data,
                    cnt_source_list=cnt_scaling_data,
                )
                connection_errors = break_result["error"] + connect_result["error"]
                if connection_errors:
                    raise RuntimeError(u"\n".join(connection_errors))
            else:
                scaling_node, _ = self._create_node(
                    names=scaling_node,
                    node_type="multiplyDivide",
                    method_name=method_name,
                    set_value_dict=set_scaling_data,
                    cnt_source_list=cnt_scaling_data,
                )

        #----------------------------------------------------------ratio
        if core_node_data.get("ratio_node") and distance_node:
            cnt_ratio_data = []
            if scaling_node:
                cnt_ratio_data.append((scaling_node + ".outputX", "input2X"))
            cnt_ratio_data.append((distance_node + ".distance", "input1X"))
            ratio_node = core_node_data.get("ratio_node")
            set_ratio_data = {
                "operation": {"value" : 2},
            }

            if cmds.objExists(ratio_node):
                if not self._exist_node(ratio_node, "multiplyDivide"):
                    raise ValueError( u"> ikManager.{} : {}는 multiplyDivide 노드여야 합니다.".format(method_name, ratio_node) )
                for planned_source, input_attr in cnt_ratio_data:
                    if not cmds.objExists(planned_source):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                break_result = self._break_connect_node(
                    ratio_node,
                    method_name,
                    brk_sources_list=[(None, "input2X"), (None, "input1X")],
                )

                for input_attr in list(set_ratio_data):
                    input_plug = "{}.{}".format(ratio_node, input_attr)
                    if cmds.connectionInfo(input_plug, isDestination=True):
                        del set_ratio_data[input_attr]
                ratio_node, connect_result = self._set_attr_connect_node(
                    ratio_node,
                    method_name,
                    set_value_dict=set_ratio_data,
                    cnt_source_list=cnt_ratio_data,
                )
                connection_errors = break_result["error"] + connect_result["error"]
                if connection_errors:
                    raise RuntimeError(u"\n".join(connection_errors))
            else:
                ratio_node, _ = self._create_node(
                    names=ratio_node,
                    node_type="multiplyDivide",
                    method_name=method_name,
                    set_value_dict=set_ratio_data,
                    cnt_source_list=cnt_ratio_data,
                )
        #----------------------------------------------------------condition
        isCondition = core_node_data["condition_node"]
        if isCondition.get("name") and isCondition.get("operation") is not None:
            cnt_condition_data = []
            if ratio_node:
                cnt_condition_data.append( (ratio_node + ".outputX" , "colorIfTrueR") )
            if scaling_node:
                cnt_condition_data.append( (scaling_node + ".outputX" ,  "secondTerm") )
            if distance_node:
                cnt_condition_data.append( (distance_node + ".distance" , "firstTerm" ) )

            condition_node = isCondition.get("name")
            set_condition_data = {
                "operation": { "value" : isCondition.get("operation")},
                "colorIfTrueR": { "value" : 1},
                "colorIfFalseR": { "value" : 1},
            }

            if cmds.objExists(condition_node):
                if not self._exist_node(condition_node, "condition"):
                    raise ValueError( u"> ikManager.{} : {}는 condition 노드여야 합니다.".format(method_name, condition_node) )
                for planned_source, input_attr in cnt_condition_data:
                    if not cmds.objExists(planned_source):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                break_result = self._break_connect_node(
                    condition_node,
                    method_name,
                    brk_sources_list=[(None, "colorIfTrueR"), (None, "secondTerm"), (None, "firstTerm")],
                )

                for input_attr in list(set_condition_data):
                    input_plug = "{}.{}".format(condition_node, input_attr)
                    if cmds.connectionInfo(input_plug, isDestination=True):
                        del set_condition_data[input_attr]
                condition_node, connect_result = self._set_attr_connect_node(
                    condition_node,
                    method_name,
                    set_value_dict=set_condition_data,
                    cnt_source_list=cnt_condition_data,
                )
                connection_errors = break_result["error"] + connect_result["error"]
                if connection_errors:
                    raise RuntimeError(u"\n".join(connection_errors))
            else:
                condition_node, _ = self._create_node(
                    names=condition_node,
                    node_type="condition",
                    method_name=method_name,
                    set_value_dict=set_condition_data,
                    cnt_source_list=cnt_condition_data,
                )
        #-----------------------------------------------------------stretch blendColor
        if core_node_data.get("stretch_blend_node"):
            cnt_stretch_blend_data = []
            if ratio_node:
                if condition_node:
                    cnt_stretch_blend_data.append( (condition_node + ".outColorR" , "color1R" )  )
                else:
                    cnt_stretch_blend_data.append( (ratio_node + ".outputX", "color1R" )  )

            stretch_blend_node = core_node_data.get("stretch_blend_node")
            set_stretch_blend_data = {
                "color1R": {"value" : 1},
                "color2R": {"value" : 1},
                "blender": {"value" : 0},
            }

            if cmds.objExists(stretch_blend_node):
                if not self._exist_node(stretch_blend_node, "blendColors"):
                    raise ValueError( u"> ikManager.{} : {}는 blendColors 노드여야 합니다.".format(method_name, stretch_blend_node) )
                for planned_source, input_attr in cnt_stretch_blend_data:
                    if not cmds.objExists(planned_source):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                break_result = self._break_connect_node(
                    stretch_blend_node,
                    method_name,
                    brk_sources_list=[(None, "color1R")],
                )

                for input_attr in list(set_stretch_blend_data):
                    input_plug = "{}.{}".format(stretch_blend_node, input_attr)
                    if cmds.connectionInfo(input_plug, isDestination=True):
                        del set_stretch_blend_data[input_attr]
                stretch_blend_node, connect_result = self._set_attr_connect_node(
                    stretch_blend_node,
                    method_name,
                    set_value_dict=set_stretch_blend_data,
                    cnt_source_list=cnt_stretch_blend_data,
                )
                connection_errors = break_result["error"] + connect_result["error"]
                if connection_errors:
                    raise RuntimeError(u"\n".join(connection_errors))
            else:
                stretch_blend_node, _ = self._create_node(
                    names=stretch_blend_node,
                    node_type="blendColors",
                    method_name=method_name,
                    set_value_dict=set_stretch_blend_data,
                    cnt_source_list=cnt_stretch_blend_data,
                )
        #-----------------------------------------------------------volume blendColor
        if core_node_data.get("volume_blend_node"):
            if ratio_node or stretch_blend_node or condition_node:
                source_input = None
                if ratio_node:
                    source_input = ratio_node + ".outputX"
                if condition_node:
                    source_input = condition_node + ".outColorR"
                if stretch_blend_node:
                    source_input = stretch_blend_node + ".outputR"
                
                #-----------------------------------------------------------volume divide


                if core_node_data.get("volume_divide_node"):
                    cnt_volume_data = []
                    if source_input:
                        cnt_volume_data = [(source_input , "input2X")]
                    volume_divide_node = core_node_data.get("volume_divide_node")
                    set_volume_divide_data = {
                        "input1X": {"value" : 1},
                        "input2X": {"value" : 1},
                        "operation": {"value" : 2},
                    }

                    if cmds.objExists(volume_divide_node):
                        if not self._exist_node(volume_divide_node, "multiplyDivide"):
                            raise ValueError( u"> ikManager.{} : {}는 multiplyDivide 노드여야 합니다.".format(method_name, volume_divide_node) )
                        for planned_source, input_attr in cnt_volume_data:
                            if not cmds.objExists(planned_source):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                        break_result = self._break_connect_node(
                            volume_divide_node,
                            method_name,
                            brk_sources_list=[(None, "input2X")],
                        )

                        for input_attr in list(set_volume_divide_data):
                            input_plug = "{}.{}".format(volume_divide_node, input_attr)
                            if cmds.connectionInfo(input_plug, isDestination=True):
                                del set_volume_divide_data[input_attr]
                        volume_divide_node, connect_result = self._set_attr_connect_node(
                            volume_divide_node,
                            method_name,
                            set_value_dict=set_volume_divide_data,
                            cnt_source_list=cnt_volume_data,
                        )
                        connection_errors = break_result["error"] + connect_result["error"]
                        if connection_errors:
                            raise RuntimeError(u"\n".join(connection_errors))
                    else:
                        volume_divide_node, _ = self._create_node(
                            names=volume_divide_node,
                            node_type="multiplyDivide",
                            method_name=method_name,
                            set_value_dict=set_volume_divide_data,
                            cnt_source_list=cnt_volume_data,
                        )
                #-----------------------------------------------------------volume power
                if core_node_data.get("volume_power_node"):
                    cnt_volume_power_data = []
                    if volume_divide_node:
                        cnt_volume_power_data.append( (volume_divide_node + ".outputX" , "input1X") )
                    volume_power_node = core_node_data.get("volume_power_node")
                    set_volume_power_data = {
                        "operation": {"value" : 3},
                        "input2X": {"value" : 0.5},
                    }

                    if cmds.objExists(volume_power_node):
                        if not self._exist_node(volume_power_node, "multiplyDivide"):
                            raise ValueError( u"> ikManager.{} : {}는 multiplyDivide 노드여야 합니다.".format(method_name, volume_power_node) )
                        for planned_source, input_attr in cnt_volume_power_data:
                            if not cmds.objExists(planned_source):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                        break_result = self._break_connect_node(
                            volume_power_node,
                            method_name,
                            brk_sources_list=[(None, "input1X")],
                        )

                        for input_attr in list(set_volume_power_data):
                            input_plug = "{}.{}".format(volume_power_node, input_attr)
                            if cmds.connectionInfo(input_plug, isDestination=True):
                                del set_volume_power_data[input_attr]
                        volume_power_node, connect_result = self._set_attr_connect_node(
                            volume_power_node,
                            method_name,
                            set_value_dict=set_volume_power_data,
                            cnt_source_list=cnt_volume_power_data,
                        )
                        connection_errors = break_result["error"] + connect_result["error"]
                        if connection_errors:
                            raise RuntimeError(u"\n".join(connection_errors))
                    else:
                        volume_power_node, _ = self._create_node(
                            names=volume_power_node,
                            node_type="multiplyDivide",
                            method_name=method_name,
                            set_value_dict=set_volume_power_data,
                            cnt_source_list=cnt_volume_power_data,
                        )
                #-----------------------------------------------------------volume blend
                if core_node_data.get("volume_blend_node"):
                    cnt_blend_node_data = []
                    if volume_power_node:
                        cnt_blend_node_data.append( (volume_power_node + ".outputX" , "color1R") )

                    volume_blend_node = core_node_data.get("volume_blend_node")
                    set_volume_blend_data = {
                        "color1R": {"value" : 1},
                        "color2R": {"value" : 1},
                        "blender": {"value" : 0},
                    }

                    if cmds.objExists(volume_blend_node):
                        if not self._exist_node(volume_blend_node, "blendColors"):
                            raise ValueError( u"> ikManager.{} : {}는 blendColors 노드여야 합니다.".format(method_name, volume_blend_node) )
                        for planned_source, input_attr in cnt_blend_node_data:
                            if not cmds.objExists(planned_source):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                        break_result = self._break_connect_node(
                            volume_blend_node,
                            method_name,
                            brk_sources_list=[(None, "color1R")],
                        )

                        for input_attr in list(set_volume_blend_data):
                            input_plug = "{}.{}".format(volume_blend_node, input_attr)
                            if cmds.connectionInfo(input_plug, isDestination=True):
                                del set_volume_blend_data[input_attr]
                        volume_blend_node, connect_result = self._set_attr_connect_node(
                            volume_blend_node,
                            method_name,
                            set_value_dict=set_volume_blend_data,
                            cnt_source_list=cnt_blend_node_data,
                        )
                        connection_errors = break_result["error"] + connect_result["error"]
                        if connection_errors:
                            raise RuntimeError(u"\n".join(connection_errors))
                    else:
                        volume_blend_node, _ = self._create_node(
                            names=volume_blend_node,
                            node_type="blendColors",
                            method_name=method_name,
                            set_value_dict=set_volume_blend_data,
                            cnt_source_list=cnt_blend_node_data,
                        )
                #-----------------------------------------------------------volume offset
                if core_node_data.get("volume_offset_node"):
                    cnt_volume_offset_data = []
                    if volume_blend_node:
                        cnt_volume_offset_data.append( (volume_blend_node + ".outputR", "input1" ) )
                    volume_offset_node = core_node_data.get("volume_offset_node")

                    if cmds.objExists(volume_offset_node):
                        if cmds.nodeType(volume_offset_node) not in ("addDoubleLinear", "addDL"):
                            raise ValueError( u"> ikManager.{} : {}는 addDoubleLinear 노드여야 합니다.".format(method_name, volume_offset_node) )
                        for planned_source, input_attr in cnt_volume_offset_data:
                            if not cmds.objExists(planned_source):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                        break_result = self._break_connect_node(
                            volume_offset_node,
                            method_name,
                            brk_sources_list=[(None, "input1")],
                        )

                        volume_offset_node, connect_result = self._set_attr_connect_node(
                            volume_offset_node,
                            method_name,
                            cnt_source_list=cnt_volume_offset_data,
                        )
                        connection_errors = break_result["error"] + connect_result["error"]
                        if connection_errors:
                            raise RuntimeError(u"\n".join(connection_errors))
                    else:
                        volume_offset_node, _ = self._create_node(
                            names=volume_offset_node,
                            node_type="addDoubleLinear",
                            method_name=method_name,
                            cnt_source_list=cnt_volume_offset_data,
                        )
        #-----------------------------------------------------------pv stretch
        if is_pv_stretch_data:
            #-----------------------------------------------------------pv stretch dict - distance_key : pv_data
            for distance_key , data in is_pv_stretch_data.items():
                if not distance_key in ("start_pv_distance", "end_pv_distance"):
                    continue
                pv_ratio_node = data.get("pv_ratio_node")
                pv_blend = data.get("pv_blend")
                pv_scaleDefault = data.get("pv_scaleDefault")
                destination_joint = data.get("destination_joint")
                
                #-----------------------------------------------------------pv scaling
                if pv_scaleDefault:
                    # 날짜 (26-12-10): PV 보정 기준 길이를 대상 joint의 저장된 길이로 설정한다.
                    getlength = self.work_plan["joints"][destination_joint].get("default_length")
                    if isinstance(getlength, bool) or not isinstance(getlength, (int, float)) or not getlength > 0:
                        raise ValueError( u"> ikManager.{} : {}의 default_length는 0보다 커야 합니다.".format(method_name, destination_joint) )

                    cnt_scaling_data = []
                    set_scaling_data = {
                        "operation" : {"value" : 1},
                        "input1X" : {"value" : getlength},
                    }
                    is_scaleDefault = self.work_plan.get("scale_default") if cmds.objExists(self.work_plan.get("scale_default")) else None
                    if is_scaleDefault:
                        cnt_scaling_data.append((is_scaleDefault , "input2X"))
                        scale_value = cmds.getAttr(is_scaleDefault)
                        if scale_value == 0:
                            raise ValueError( u"> ikManager.{} : {} 값이 0입니다.".format(method_name, is_scaleDefault))

                    if cmds.objExists(pv_scaleDefault):
                        if not self._exist_node(pv_scaleDefault, "multiplyDivide"):
                            raise ValueError( u"> ikManager.{} : {}는 multiplyDivide 노드여야 합니다.".format(method_name, pv_scaleDefault) )
                        for planned_source, input_attr in cnt_scaling_data:
                            if not cmds.objExists(planned_source):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                        break_result = self._break_connect_node(
                            pv_scaleDefault,
                            method_name,
                            brk_sources_list=[(None, "input2X")],
                        )

                        for input_attr in list(set_scaling_data):
                            input_plug = "{}.{}".format(pv_scaleDefault, input_attr)
                            if cmds.connectionInfo(input_plug, isDestination=True):
                                del set_scaling_data[input_attr]
                        pv_scaleDefault, connect_result = self._set_attr_connect_node(
                            pv_scaleDefault,
                            method_name,
                            set_value_dict=set_scaling_data,
                            cnt_source_list=cnt_scaling_data,
                        )
                        connection_errors = break_result["error"] + connect_result["error"]
                        if connection_errors:
                            raise RuntimeError(u"\n".join(connection_errors))
                    else:
                        pv_scaleDefault, _ = self._create_node(
                            names=pv_scaleDefault,
                            node_type="multiplyDivide",
                            method_name=method_name,
                            set_value_dict=set_scaling_data,
                            cnt_source_list=cnt_scaling_data,
                        )


                #-----------------------------------------------------------pv stretch ratio
                if pv_ratio_node:
                    cnt_pv_ratio_data = []
                    set_value_dict = {"operation" : {"value" : 2} }
                    if distance_key:
                        cnt_pv_ratio_data.append (
                             (self.work_plan["distance"][distance_key]["name"] + ".distance", "input1X")  
                        )
                    if pv_scaleDefault and cmds.objExists(pv_scaleDefault):
                        cnt_pv_ratio_data.append(
                            (pv_scaleDefault + ".outputX" , "input2X")
                        )
                    


                    if cmds.objExists(pv_ratio_node):
                        if not self._exist_node(pv_ratio_node, "multiplyDivide"):
                            raise ValueError( u"> ikManager.{} : {}는 multiplyDivide 노드여야 합니다.".format(method_name, pv_ratio_node) )
                        for planned_source, input_attr in cnt_pv_ratio_data:
                            if not cmds.objExists(planned_source):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                        break_result = self._break_connect_node(
                            pv_ratio_node,
                            method_name,
                            brk_sources_list=[(None, "input1X"), (None, "input2X")],
                        )

                        for input_attr in list(set_value_dict):
                            input_plug = "{}.{}".format(pv_ratio_node, input_attr)
                            if cmds.connectionInfo(input_plug, isDestination=True):
                                del set_value_dict[input_attr]
                        pv_ratio_node, connect_result = self._set_attr_connect_node(
                            pv_ratio_node,
                            method_name,
                            set_value_dict=set_value_dict,
                            cnt_source_list=cnt_pv_ratio_data,
                        )
                        connection_errors = break_result["error"] + connect_result["error"]
                        if connection_errors:
                            raise RuntimeError(u"\n".join(connection_errors))
                    else:
                        pv_ratio_node, _ = self._create_node(
                            names=pv_ratio_node,
                            node_type="multiplyDivide",
                            method_name=method_name,
                            set_value_dict=set_value_dict,
                            cnt_source_list=cnt_pv_ratio_data,
                        )
                #-----------------------------------------------------------pv stretch blend 
                if pv_blend:
                    cnt_pv_blend_data = []
                    if pv_ratio_node:
                        cnt_pv_blend_data.append( (pv_ratio_node + ".outputX" , "color1R") )
                    if ratio_node or stretch_blend_node or condition_node:
                        source_input = None
                        if ratio_node:
                            source_input = ratio_node + ".outputX"
                        if condition_node:
                            source_input = condition_node + ".outColorR"
                        if stretch_blend_node:
                            source_input = stretch_blend_node + ".outputR"
                        
                        cnt_pv_blend_data.append( (source_input , "color2R") )
                    
                    set_pv_blend_data = {
                        "color1R": {"value" : 1},
                        "color2R": {"value" : 1},
                        "blender": {"value" : 0},
                    }

                    if cmds.objExists(pv_blend):
                        if not self._exist_node(pv_blend, "blendColors"):
                            raise ValueError( u"> ikManager.{} : {}는 blendColors 노드여야 합니다.".format(method_name, pv_blend) )
                        for planned_source, input_attr in cnt_pv_blend_data:
                            if not cmds.objExists(planned_source):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                        break_result = self._break_connect_node(
                            pv_blend,
                            method_name,
                            brk_sources_list=[(None, "color1R"), (None, "color2R")],
                        )

                        for input_attr in list(set_pv_blend_data):
                            input_plug = "{}.{}".format(pv_blend, input_attr)
                            if cmds.connectionInfo(input_plug, isDestination=True):
                                del set_pv_blend_data[input_attr]
                        pv_blend, connect_result = self._set_attr_connect_node(
                            pv_blend,
                            method_name,
                            set_value_dict=set_pv_blend_data,
                            cnt_source_list=cnt_pv_blend_data,
                        )
                        connection_errors = break_result["error"] + connect_result["error"]
                        if connection_errors:
                            raise RuntimeError(u"\n".join(connection_errors))
                    else:
                        pv_blend, _ = self._create_node(
                            names=pv_blend,
                            node_type="blendColors",
                            method_name=method_name,
                            set_value_dict=set_pv_blend_data,
                            cnt_source_list=cnt_pv_blend_data,
                        )


    def build_cnt_attr(self):
        method_name = "build_cnt_attr"
        errors = [
            self.check_ctrl(run_print=False)
        ]
        string = u"\n".join(error for error in errors if error)
        if string:
            raise ValueError(string)

        stretch_switch_attr_data = self.work_plan.get("stretch_switch_attr")
        volume_switch_attr_data = self.work_plan.get("volume_switch_attr")
        slider_attr_data = self.work_plan.get("slider_attr_plan")
        pv_stretch_attr_data = self.work_plan.get("pv_stretch_attr")
        volume_offset_attr_data = self.work_plan.get("volume_offset_attr")

        stretch_attr_name = None
        stretch_attr_object = None

        volume_attr_name = None
        volume_attr_object = None

        volume_offset_attr_name = None
        volume_offset_attr_object = None

        pv_stretch_attr_name = None
        pv_stretch_attr_object = None

        if stretch_switch_attr_data:
            stretch_attr_name = stretch_switch_attr_data.get("attr_name")
            stretch_attr_object = stretch_switch_attr_data.get("object")

        if volume_switch_attr_data:
            volume_attr_name = volume_switch_attr_data.get("attr_name")
            volume_attr_object = volume_switch_attr_data.get("object")

        if volume_offset_attr_data:
            volume_offset_attr_name = volume_offset_attr_data.get("attr_name")
            volume_offset_attr_object = volume_offset_attr_data.get("object")

        if pv_stretch_attr_data:
            pv_stretch_attr_name = pv_stretch_attr_data.get("attr_name")
            pv_stretch_attr_object = pv_stretch_attr_data.get("object")

        
        stretch_switch_setRange= None
        volume_switch_setRange= None
        pv_stretch_setRange= None

        volume_offset_setRange= None
        slider_add_setRange= None

        if stretch_attr_name and stretch_attr_object:
            cnt_destination_stretch_switch_data = []
            cnt_source_stretch_switch_data = [
                (stretch_attr_object + "." + stretch_attr_name , "valueX")

            ]
            set_stretch_switch_data = {
                "minX" : {"value" : 0},
                "maxX" : {"value" : 1}
            }
            if self.work_plan["core_node"].get("stretch_blend_node"):
                cnt_destination_stretch_switch_data.append( 
                    ( "outValueX"  , self.work_plan["core_node"].get("stretch_blend_node") + ".blender"  )

                 )
                
            if stretch_switch_attr_data.get("min") is not None:
                set_stretch_switch_data["oldMinX"] = {"value" : stretch_switch_attr_data.get("min")}
            if stretch_switch_attr_data.get("max") is not None:
                set_stretch_switch_data["oldMaxX"] = {"value" : stretch_switch_attr_data.get("max")}

            stretch_switch_setRange = stretch_switch_attr_data.get("set_range_node")

            if stretch_switch_setRange and cmds.objExists(stretch_switch_setRange):
                if not self._exist_node(stretch_switch_setRange, "setRange"):
                    raise ValueError( u"> ikManager.{} : {}는 setRange 노드여야 합니다.".format(method_name, stretch_switch_setRange) )
                for planned_source, input_attr in cnt_source_stretch_switch_data:
                    if not cmds.objExists(planned_source):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                for output_attr, planned_destination in cnt_destination_stretch_switch_data:
                    if not cmds.objExists(planned_destination):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_destination))
                break_result = self._break_connect_node(
                    stretch_switch_setRange,
                    method_name,
                    brk_sources_list=[(None, "valueX")],
                    brk_destionation_list=[("outValueX", None)],
                )

                # 다른 노드가 값을 공급하는 속성에는 초기값을 다시 쓰지 않는다.
                for input_attr in list(set_stretch_switch_data):
                    input_plug = "{}.{}".format(stretch_switch_setRange, input_attr)
                    if cmds.connectionInfo(input_plug, isDestination=True):
                        del set_stretch_switch_data[input_attr]
                stretch_switch_setRange, connect_result = self._set_attr_connect_node(
                    stretch_switch_setRange,
                    method_name,
                    set_value_dict=set_stretch_switch_data,
                    cnt_source_list=cnt_source_stretch_switch_data,
                    cnt_destination_list=cnt_destination_stretch_switch_data,
                )
                connection_errors = break_result["error"] + connect_result["error"]
                if connection_errors:
                    raise RuntimeError(u"\n".join(connection_errors))
            else:
                stretch_switch_setRange, _ = self._create_node(
                    names=stretch_switch_setRange,
                    node_type="setRange",
                    method_name=method_name,
                    set_value_dict=set_stretch_switch_data,
                    cnt_source_list=cnt_source_stretch_switch_data,
                    cnt_destination_list=cnt_destination_stretch_switch_data,
                )

        if volume_attr_name and volume_attr_object:
            cnt_destination_volume_switch_data = []
            cnt_source_volume_switch_data = [
                (volume_attr_object + "." + volume_attr_name , "valueX")
            ]
            set_volume_switch_data = {
                "minX" : {"value" : 0},
                "maxX" : {"value" : 1}
            }
            if self.work_plan["core_node"].get("volume_blend_node"):
                cnt_destination_volume_switch_data.append(
                    ( "outValueX" , self.work_plan["core_node"].get("volume_blend_node") + ".blender" )
                )
            if volume_switch_attr_data.get("min") is not None:
                set_volume_switch_data["oldMinX"] = {"value" : volume_switch_attr_data.get("min")}
            if volume_switch_attr_data.get("max") is not None:
                set_volume_switch_data["oldMaxX"] = {"value" : volume_switch_attr_data.get("max")}

            volume_switch_setRange = volume_switch_attr_data.get("set_range_node")

            if volume_switch_setRange and cmds.objExists(volume_switch_setRange):
                if not self._exist_node(volume_switch_setRange, "setRange"):
                    raise ValueError(u"> ikManager.{} : {}는 setRange 노드여야 합니다.".format(method_name, volume_switch_setRange))
                for planned_source, input_attr in cnt_source_volume_switch_data:
                    if not cmds.objExists(planned_source):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                for output_attr, planned_destination in cnt_destination_volume_switch_data:
                    if not cmds.objExists(planned_destination):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_destination))
                break_result = self._break_connect_node(
                    volume_switch_setRange,
                    method_name,
                    brk_sources_list=[(None, "valueX")],
                    brk_destionation_list=[("outValueX", None)],
                )

                for input_attr in list(set_volume_switch_data):
                    input_plug = "{}.{}".format(volume_switch_setRange, input_attr)
                    if cmds.connectionInfo(input_plug, isDestination=True):
                        del set_volume_switch_data[input_attr]
                volume_switch_setRange, connect_result = self._set_attr_connect_node(
                    volume_switch_setRange,
                    method_name,
                    set_value_dict=set_volume_switch_data,
                    cnt_source_list=cnt_source_volume_switch_data,
                    cnt_destination_list=cnt_destination_volume_switch_data,
                )
                connection_errors = break_result["error"] + connect_result["error"]
                if connection_errors:
                    raise RuntimeError(u"\n".join(connection_errors))
            else:
                volume_switch_setRange, _ = self._create_node(
                    names=volume_switch_setRange,
                    node_type="setRange",
                    method_name=method_name,
                    set_value_dict=set_volume_switch_data,
                    cnt_source_list=cnt_source_volume_switch_data,
                    cnt_destination_list=cnt_destination_volume_switch_data,
                )

        if pv_stretch_attr_name and pv_stretch_attr_object:
            cnt_destination_pv_stretch_data = []
            cnt_source_pv_stretch_data = [
                (pv_stretch_attr_object + "." + pv_stretch_attr_name , "valueX")
            ]
            set_pv_stretch_data = {
                "oldMinX" : {"value" : pv_stretch_attr_data.get("min")},
                "oldMaxX" : {"value" : pv_stretch_attr_data.get("max")},
                "minX" : {"value" : 0},
                "maxX" : {"value" : 1}
            }
            if self.work_plan["core_node"].get("pv_stretch_data"):
                for distance_key , data in self.work_plan["core_node"].get("pv_stretch_data").items():
                    if data.get("pv_blend"):
                        cnt_destination_pv_stretch_data.append(
                            ("outValueX" , data.get("pv_blend") + ".blender" )
                        )

            pv_stretch_setRange = pv_stretch_attr_data.get("set_range_node")

            if pv_stretch_setRange and cmds.objExists(pv_stretch_setRange):
                if not self._exist_node(pv_stretch_setRange, "setRange"):
                    raise ValueError( u"> ikManager.{} : {}는 setRange 노드여야 합니다.".format(method_name, pv_stretch_setRange) )
                for planned_source, input_attr in cnt_source_pv_stretch_data:
                    if not cmds.objExists(planned_source):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                for output_attr, planned_destination in cnt_destination_pv_stretch_data:
                    if not cmds.objExists(planned_destination):
                        raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_destination))
                break_result = self._break_connect_node(
                    pv_stretch_setRange,
                    method_name,
                    brk_sources_list=[(None, "valueX")],
                    brk_destionation_list=[("outValueX", None)],
                )

                for input_attr in list(set_pv_stretch_data):
                    input_plug = "{}.{}".format(pv_stretch_setRange, input_attr)
                    if cmds.connectionInfo(input_plug, isDestination=True):
                        del set_pv_stretch_data[input_attr]
                pv_stretch_setRange, connect_result = self._set_attr_connect_node(
                    pv_stretch_setRange,
                    method_name,
                    set_value_dict=set_pv_stretch_data,
                    cnt_source_list=cnt_source_pv_stretch_data,
                    cnt_destination_list=cnt_destination_pv_stretch_data,
                )
                connection_errors = break_result["error"] + connect_result["error"]
                if connection_errors:
                    raise RuntimeError(u"\n".join(connection_errors))
            else:
                pv_stretch_setRange, _ = self._create_node(
                    names=pv_stretch_setRange,
                    node_type="setRange",
                    method_name=method_name,
                    set_value_dict=set_pv_stretch_data,
                    cnt_source_list=cnt_source_pv_stretch_data,
                    cnt_destination_list=cnt_destination_pv_stretch_data,
                )

        if volume_offset_attr_name and volume_offset_attr_object:
            source_plug = volume_offset_attr_object + "." + volume_offset_attr_name
            exist_offset_node = self.work_plan["core_node"].get("volume_offset_node")

            if exist_offset_node:
                destination_plug = exist_offset_node + ".input2"

                if cmds.objExists(source_plug) and cmds.objExists(destination_plug):
                    setRange = volume_offset_attr_data.get("set_range_node")
                    ratio = volume_offset_attr_data.get("set_ratio")
                    min_value = volume_offset_attr_data.get("min")
                    max_value = volume_offset_attr_data.get("max")

                    mapping_data = (min_value, max_value, ratio)
                    use_mapping = bool(setRange) and all(
                        value is not None for value in mapping_data
                    )

                    if use_mapping:
                        set_volume_offset_data = {
                            "oldMinX": {"value": min_value},
                            "oldMaxX": {"value": max_value},
                            "minX": {"value": 0},
                            "maxX": {"value": ratio},
                        }
                        cnt_source_volume_offset_data = [
                            (source_plug, "valueX"),
                        ]
                        cnt_destination_volume_offset_data = [
                            ("outValueX", destination_plug),
                        ]

                        if cmds.objExists(setRange):
                            if not self._exist_node(setRange, "setRange"):
                                raise ValueError( u"> ikManager.{} : {}는 setRange 노드여야 합니다.".format(method_name, setRange) )
                            for planned_source, input_attr in cnt_source_volume_offset_data:
                                if not cmds.objExists(planned_source):
                                    raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                            for output_attr, planned_destination in cnt_destination_volume_offset_data:
                                if not cmds.objExists(planned_destination):
                                    raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_destination))
                            break_result = self._break_connect_node(
                                setRange,
                                method_name,
                                brk_sources_list=[(None, "valueX")],
                                brk_destionation_list=[("outValueX", None)],
                            )

                            for input_attr in list(set_volume_offset_data):
                                input_plug = "{}.{}".format(setRange, input_attr)
                                if cmds.connectionInfo(input_plug, isDestination=True):
                                    del set_volume_offset_data[input_attr]
                            _, connect_result = self._set_attr_connect_node(
                                setRange,
                                method_name,
                                set_value_dict=set_volume_offset_data,
                                cnt_source_list=cnt_source_volume_offset_data,
                                cnt_destination_list=cnt_destination_volume_offset_data,
                            )
                            connection_errors = break_result["error"] + connect_result["error"]
                            if connection_errors:
                                raise RuntimeError(u"\n".join(connection_errors))
                        else:
                            self._create_node(
                                names=setRange,
                                node_type="setRange",
                                method_name=method_name,
                                set_value_dict=set_volume_offset_data,
                                cnt_source_list=cnt_source_volume_offset_data,
                                cnt_destination_list=cnt_destination_volume_offset_data,
                            )
                    else:
                        break_result = self._break_connect_node(
                            exist_offset_node, method_name, brk_sources_list=[(None, "input2")]
                        )
                        if break_result["error"]:
                            raise RuntimeError(u"\n".join(break_result["error"]))
                        cmds.connectAttr(source_plug, destination_plug, force=True)

        if slider_attr_data:
            for slider_attr_name_key , slider_plan_data in slider_attr_data.items():

                slider_object = slider_plan_data.get("object")
                slider_attr = slider_plan_data.get("attr_name")
                if not slider_object or not slider_attr:
                    continue

                source_plug = slider_object + "." + slider_attr
                if not cmds.objExists(source_plug):
                    continue
                

                slider_setRange = slider_plan_data.get("set_range_node")
                slider_minValue = slider_plan_data.get("min")
                slider_maxValue = slider_plan_data.get("max")
                slider_ratio = slider_plan_data.get("set_ratio")
                slider_destination_joints = slider_plan_data.get("destination_joint")
                slider_destination_nodes = []
                joint_data = self.work_plan.get("joints")

                if slider_destination_joints:
                    slider_destination_joints =[
                        Jnt for Jnt in slider_destination_joints if Jnt in joint_data
                    ]
                    #slider_destination_nodes =[
                    #    joint_data[Jnt].get("slider_add_node") for Jnt in slider_destination_joints if all(joint_data[Jnt].get("slider_add_node"), cmds.objExists(joint_data[Jnt].get("slider_add_node")) ) 
                    #]

                    for Jnt in slider_destination_joints:
                        joint_plan = joint_data[Jnt]
                        if not joint_plan.get("connect_slider"):
                            continue
                        slider_add_node = joint_plan.get("slider_add_node")
                        if not slider_add_node:
                            continue
                        if cmds.objExists(slider_add_node + ".input2"):
                            slider_destination_nodes.append(slider_add_node)


                slider_mapping_data = (slider_setRange ,slider_minValue ,slider_maxValue ,slider_ratio)
                slider_use_mapping = bool(slider_setRange) and all(
                    value is not None for value in slider_mapping_data
                    )

                if slider_use_mapping:
                    cnt_slider_destination_data = []
                    if slider_destination_nodes:
                        cnt_slider_destination_data = [
                            ("outValueX" , node + ".input2") for node in slider_destination_nodes
                        ]
                    slider_add_setRange = slider_setRange
                    set_slider_data = {
                        "oldMinX": {"value": slider_minValue},
                        "oldMaxX": {"value": slider_maxValue},
                        "minX": {"value": 0},
                        "maxX": {"value": slider_ratio},
                    }
                    cnt_slider_source_data = [
                        (slider_object + "." + slider_attr , "valueX"),
                    ]

                    if cmds.objExists(slider_add_setRange):
                        if not self._exist_node(slider_add_setRange, "setRange"):
                            raise ValueError( u"> ikManager.{} : {}는 setRange 노드여야 합니다.".format(method_name, slider_add_setRange) )
                        for planned_source, input_attr in cnt_slider_source_data:
                            if not cmds.objExists(planned_source):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_source))
                        for output_attr, planned_destination in cnt_slider_destination_data:
                            if not cmds.objExists(planned_destination):
                                raise ValueError(u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name, planned_destination))
                        break_result = self._break_connect_node(
                            slider_add_setRange,
                            method_name,
                            brk_sources_list=[(None, "valueX")],
                            brk_destionation_list=[("outValueX", None)],
                        )

                        for input_attr in list(set_slider_data):
                            input_plug = "{}.{}".format(slider_add_setRange, input_attr)
                            if cmds.connectionInfo(input_plug, isDestination=True):
                                del set_slider_data[input_attr]
                        slider_add_setRange, connect_result = self._set_attr_connect_node(
                            slider_add_setRange,
                            method_name,
                            set_value_dict=set_slider_data,
                            cnt_source_list=cnt_slider_source_data,
                            cnt_destination_list=cnt_slider_destination_data,
                        )
                        connection_errors = break_result["error"] + connect_result["error"]
                        if connection_errors:
                            raise RuntimeError(u"\n".join(connection_errors))
                    else:
                        slider_add_setRange, _ = self._create_node(
                            names=slider_add_setRange,
                            node_type="setRange",
                            method_name=method_name,
                            set_value_dict=set_slider_data,
                            cnt_source_list=cnt_slider_source_data,
                            cnt_destination_list=cnt_slider_destination_data,
                        )
                else:
                    for node in slider_destination_nodes:
                        break_result = self._break_connect_node(
                            node, method_name, brk_sources_list=[(None, "input2")]
                        )
                        if break_result["error"]:
                            raise RuntimeError(u"\n".join(break_result["error"]))
                        cmds.connectAttr(
                            slider_object + "." + slider_attr ,
                            node + ".input2",
                            f =1
                        )



    def build_cnt_joint(self):
        method = "build_cnt_joint"
        errors = [
            self.check_joints()
        ]
        string = u"\n".join(error for error in errors if error)
        if string:
            raise ValueError(string)

        joint_data = self.work_plan.get("joints")
        core_node_data = self.work_plan.get("core_node")

        for joint_key , data in joint_data.items():
            Jnt = data.get("name") if cmds.objExists(data.get("name")) else None
            primary_axis = data.get("primary_axis") if data.get("primary_axis") in "XYZ" else None
            other_axis = data.get("other_axis") if all( ax for ax in data.get("other_axis") if ax in "XYZ" ) else []

            default_length = data.get("default_length") if isinstance(data.get("default_length") , (int , float)) else None
            minus_value = data.get("minus_value") if isinstance(data.get("minus_value") , int) else None


            output_node = data.get("output_node")
            slider_node = data.get("slider_add_node")

            check_connect_slider = data.get("connect_slider")
            check_connect_stretch = data.get("connect_stretch") 
            check_connect_volume = data.get("connect_volume")

            apply_translate_attr = Jnt + ".translate{}".format(primary_axis)
            set_default_value = default_length * minus_value

            source_node = None
            source_connect_task = [
                (core_node_data.get("stretch_blend_node") , ".outputR"),
                (core_node_data["condition_node"].get("name") , ".outColorR"),
                (core_node_data.get("ratio_node") , ".outputX")
                ]

            pv_stretch_data = core_node_data.get("pv_stretch_data") or {}
            for pv_data in pv_stretch_data.values():
                if not pv_data.get("destination_joint") == joint_key:
                    continue

                pv_blend = pv_data.get("pv_blend")
                if pv_blend and cmds.objExists(pv_blend + ".outputR"):
                    source_connect_task.insert(0, (pv_blend, ".outputR"))
                    break

            # 날짜 (26-12-10): 노드를 만들거나 연결을 끊기 전에 stretch 입력을 확인한다.
            if check_connect_stretch:
                for node, attr in source_connect_task:
                    if node and cmds.objExists(node + attr):
                        source_node = node + attr
                        break
                if not source_node:
                    raise ValueError( u"> ikManager.{} : {}에 연결할 stretch 소스가 없습니다.".format(method, Jnt) )

            # 날짜 (26-12-10): 옵션을 끌 때 기존 작업계획의 연결만 해제한다.
            volume_connect_task = [
                (core_node_data.get("volume_offset_node") , ".output"),
                (core_node_data.get("volume_blend_node") , ".outputR" )
            ]
            break_connect_data = []
            stretch_source_plugs = [node + attr for node, attr in source_connect_task if node]
            is_output_node = output_node and cmds.objExists(output_node) and cmds.nodeType(output_node) in ("multDoubleLinear", "multDL")

            if not check_connect_slider and slider_node and cmds.objExists(slider_node):
                if cmds.nodeType(slider_node) in ("addDoubleLinear", "addDL"):
                    slider_source_plugs = []
                    for attr_data in self.work_plan["slider_attr_plan"].values():
                        if joint_key not in (attr_data.get("destination_joint") or []):
                            continue
                        slider_set_range = attr_data.get("set_range_node")
                        slider_object = attr_data.get("object")
                        slider_attr = attr_data.get("attr_name")
                        if slider_set_range:
                            slider_source_plugs.append(slider_set_range + ".outValueX")
                        if slider_object and slider_attr:
                            slider_source_plugs.append("{}.{}".format(slider_object, slider_attr))
                    break_connect_data.append((slider_node, "input1", stretch_source_plugs))
                    break_connect_data.append((slider_node, "input2", slider_source_plugs))
                    if is_output_node:
                        break_connect_data.append((output_node, "input1", [slider_node + ".output"]))

            # 날짜 (26-12-10): 두 옵션이 모두 꺼진 경우 공용 translate 출력을 해제한다.
            if is_output_node and not check_connect_stretch and not check_connect_slider:
                break_connect_data.append((output_node, "input1", stretch_source_plugs))
                break_connect_data.append((Jnt, "translate{}".format(primary_axis), [output_node + ".output"]))

            if not check_connect_volume:
                volume_source_plugs = [node + attr for node, attr in volume_connect_task if node]
                for ax in other_axis:
                    break_connect_data.append((Jnt, "scale{}".format(ax), volume_source_plugs))

            for node, node_attr, source_plugs in break_connect_data:
                destination_plug = "{}.{}".format(node, node_attr)
                if not source_plugs or not cmds.objExists(destination_plug):
                    continue
                source_plug = cmds.connectionInfo(destination_plug, sourceFromDestination=True)
                if not source_plug:
                    continue
                if any(cmds.objExists(plug) and cmds.isConnected(plug, destination_plug, ignoreUnitConversion=True) for plug in source_plugs):
                    break_result = self._break_connect_node(node, method, brk_sources_list=[(source_plug, node_attr)])
                    if break_result["error"]:
                        raise RuntimeError(u"\n".join(break_result["error"]))

            if slider_node and check_connect_slider:
                cnt_slider_connect_data = []
                # 날짜 (26-12-10): 같은 이름의 다른 타입 노드가 있으면 중복 생성하지 않고 중단한다.
                if cmds.objExists(slider_node):
                    if cmds.nodeType(slider_node) not in ("addDoubleLinear", "addDL"):
                        raise ValueError( u"> ikManager.{} : {}는 addDoubleLinear 노드여야 합니다.".format(method, slider_node) )
                    self._break_connect_node(
                        node = slider_node,
                        method_name= method,
                        brk_sources_list=[
                            (None , "input1")
                        ],
                        brk_destionation_list=[
                            ("output" , None)
                        ]
                        )
                else:
                    slider_node , _ = self._create_node(
                        names = slider_node,
                        node_type="addDoubleLinear",
                        method_name=method
                    )

                # 날짜 (26-12-10): 등록된 slider 계획에서 joint에 연결할 입력을 찾는다.
                slider_attr_data = self.work_plan.get("slider_attr_plan") or {}
                # 날짜 (26-12-10): 미리 확인한 stretch 입력을 사용한다.
                source_plug1 = source_node
                source_plug2 = None
                for attr_data in slider_attr_data.values():
                    if joint_key not in (attr_data.get("destination_joint") or []):
                        continue
                    slider_object = attr_data.get("object")
                    slider_attr = attr_data.get("attr_name")
                    if slider_object and slider_attr:
                        source_plug2 = "{}.{}".format(slider_object, slider_attr)
                    slider_set_range = attr_data.get("set_range_node")
                    if slider_set_range and self._exist_node(slider_set_range, "setRange"):
                        source_plug2 = slider_set_range + ".outValueX"
                    if source_plug2:
                        break
                if source_plug1:
                    cnt_slider_connect_data.append(
                        (source_plug1 , "input1")
                    )
                if source_plug2:
                    cnt_slider_connect_data.append(
                        (source_plug2 , "input2")
                    )
                # 날짜 (26-12-10): slider 입력 설정이나 연결이 실패하면 오류를 전달한다.
                _, connect_result = self._set_attr_connect_node(
                    node = slider_node ,
                    method_name= method,
                    # 날짜 (26-12-10): slider만 사용하면 기본 길이에 해당하는 배율 1에서 시작한다.
                    set_value_dict={"input1": {"value": 1}} if not check_connect_stretch else None,
                    cnt_source_list= cnt_slider_connect_data
                    )
                if connect_result["error"]:
                    raise RuntimeError(u"\n".join(connect_result["error"]))


            if output_node:
                cnt_connect_data =[]
                # 날짜 (26-12-10): slider만 켠 경우에도 출력 노드를 joint에 연결한다.
                if check_connect_stretch or (check_connect_slider and slider_node):
                    source_plug = source_node
                    if check_connect_slider and slider_node and cmds.objExists(slider_node + ".output"):
                        source_plug = slider_node + ".output"
                    if not source_plug:
                        raise ValueError( u"> ikManager.{} : {}에 연결할 출력 소스가 없습니다.".format(method, Jnt) )
                    cnt_connect_data.append(
                        (source_plug , "input1")
                    )
                    if cmds.objExists(output_node):
                        if cmds.nodeType(output_node) not in ("multDoubleLinear", "multDL"):
                            raise ValueError( u"> ikManager.{} : {}는 multDoubleLinear 노드여야 합니다.".format(method, output_node) )
                        self._break_connect_node(
                            node = output_node,
                            method_name= method,
                            brk_sources_list=[
                                (None , "input1")
                            ],
                            brk_destionation_list=[
                                ("output" , None)
                            ])
                    else:
                        output_node , _ = self._create_node(
                            names =output_node ,
                            node_type= "multDoubleLinear",
                            method_name= method
                            )
                    # 날짜 (26-12-10): joint의 translate 연결 실패를 호출자에게 전달한다.
                    output_node, connect_result = self._set_attr_connect_node(
                        node = output_node,
                        method_name= method,
                        set_value_dict= {
                            "input2" : {"value" : set_default_value }
                        },
                        cnt_source_list= cnt_connect_data,
                        cnt_destination_list = [("output" , apply_translate_attr)]
                    )
                    if connect_result["error"]:
                        raise RuntimeError(u"\n".join(connect_result["error"]))
            if check_connect_volume:
                volume_source_data = []
                volume_source_plug = None

                for node , attr in volume_connect_task:
                    if node is None:
                        continue
                    if cmds.objExists(node):
                        volume_source_plug = node + attr
                        break

                if volume_source_plug:
                    for ax in other_axis:
                        volume_source_data.append(
                            ( volume_source_plug , "scale{}" .format(ax))
                        )
                # 날짜 (26-12-10): joint 보조 축의 volume 연결 실패를 호출자에게 전달한다.
                _, connect_result = self._set_attr_connect_node(
                    node = Jnt,
                    method_name= method,
                    cnt_source_list= volume_source_data
                    )
                if connect_result["error"]:
                    raise RuntimeError(u"\n".join(connect_result["error"]))

            

                
                    
                


                    

    #------------------------------------------------------------------------helper
    def _exist_node(self, item, node_type=None):
        exist = cmds.objExists(item)
        if exist and isinstance(node_type, self.string_type):
            return cmds.nodeType(item) == node_type
        return exist

    def _break_connect_node(self, node, method_name, brk_sources_list=None,
                            brk_destionation_list=None):
        """지정한 Maya 노드의 입력 및 출력 연결을 해제한다.

        지정한 노드의 속성을 기준으로 들어오는 연결과 나가는 연결을 각각
        해제할 수 있다. 속성 이름 앞에는 node가 자동으로 붙으며, 외부
        플러그는 "노드이름.속성" 형식으로 전달한다.

        Args:
            node (str): 연결을 해제할 기준 노드. 이름이 중복되면 전체 경로로 지정한다.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            brk_sources_list (list, optional): (외부 출력 플러그, 기준 노드의 입력 속성)
                쌍의 목록. 외부 출력 플러그를 None으로 지정하면 해당 입력 속성에
                연결된 소스를 찾아 해제한다.
            brk_destionation_list (list, optional): (기준 노드의 출력 속성, 외부 입력 플러그)
                쌍의 목록. 외부 입력 플러그를 None으로 지정하면 해당 출력 속성에
                연결된 모든 대상을 찾아 해제한다.

        Returns:
            dict: 노드 이름(name), 노드 타입(node_type), 해제에 성공한 외부
                출력 플러그 목록(break_sources), 외부 입력 플러그 목록
                (braek_destinations), 오류 메시지 목록(error).

        Raises:
            ValueError: 노드 이름이 유효하지 않거나 노드를 하나로 찾을 수 없을 때,
                또는 연결 목록이 list 자료형이 아닐 때.

        Examples:
            1. 특정 입력 및 출력 연결만 해제한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[("rig_CTRL.scaleX", "input2X")],
                    brk_destionation_list=[("outputX", "arm_JNT.translateX")]
                )

            위 연결들이 존재하여 정상적으로 해제되면 반환값은 다음과 같다.

                {
                    "name": "arm_length_md",
                    "node_type": "multiplyDivide",
                    "break_sources": ["rig_CTRL.scaleX"],
                    "braek_destinations": ["arm_JNT.translateX"],
                    "error": []
                }

            2. 외부 플러그 이름을 모를 때 해당 속성의 연결을 자동으로 찾아 해제한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[(None, "input1X"), (None, "input2X")],
                    brk_destionation_list=[("outputX", None)]
                )

            input1X, input2X의 입력 연결과 outputX의 모든 출력 연결을 해제한다.
            지정하지 않은 속성의 연결은 유지한다.

            3. 입력 연결만 해제하고 출력 연결은 유지한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[(None, "input2X")],
                    brk_destionation_list=None
                )

            arm_length_md.input2X에 들어오는 연결을 찾아 해제한다.

            4. 출력 연결만 해제하고 입력 연결은 유지한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=None,
                    brk_destionation_list=[("outputX", None)]
                )

            arm_length_md.outputX에서 나가는 모든 연결을 해제한다.

            5. 입력과 출력 목록을 모두 None으로 지정한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=None,
                    brk_destionation_list=None
                )

            노드 정보만 반환하며 어떠한 연결도 해제하지 않는다.

        연결 목록 자체가 None 또는 빈 리스트이면 해당 방향은 처리하지 않는다.
        튜플 안의 None은 외부 플러그 위치에만 사용한다.
        자동 탐색 시 연결이 없으면 건너뛴다. 항목별 검증이나 해제에 실패하면
        error에 기록하고 다음 항목을 계속 처리한다.
        """
        if not isinstance(node, self.string_type) or not node.strip() or "." in node:
            raise ValueError( u"> ikManager.{} : {}는 노드 이름이어야 합니다.".format(method_name, node) )

        node_matches = cmds.ls(node, long=True, objectsOnly=True) or []
        if not len(node_matches) == 1:
            raise ValueError( u"> ikManager.{} : 씬에서 {} 노드를 하나로 찾을 수 없습니다.".format(method_name, node) )

        for arg_name, items in (
            ("brk_sources_list", brk_sources_list),
            ("brk_destionation_list", brk_destionation_list),
        ):
            if items is not None and not isinstance(items, list):
                raise ValueError( u"> ikManager.{} : {}는 list 자료형이어야 합니다.".format(method_name, arg_name) )

        node = node_matches[0]
        print_result = {
            "name": node,
            "node_type": cmds.nodeType(node),
            "break_sources": [],
            "braek_destinations": [],
            "error": [],
        }

        def _exist_dot(item):
            return isinstance(item, self.string_type) and "." in item

        def record_error(error):
            message = u"> ikManager.{} : 오류 내용 {}".format(method_name, error)
            print_result["error"].append(message)

        for source_item in brk_sources_list or []:
            try:
                if not isinstance(source_item, (tuple, list)) or not len(source_item) == 2:
                    raise ValueError( u"brk_sources_list : {}는 (외부 출력 플러그, 입력 속성) 쌍이어야 합니다.".format(source_item) )
                source_plug, node_attr = source_item
                node_plug = "{}.{}".format(node, node_attr)
                if not cmds.objExists(node_plug):
                    raise ValueError(u"{}는 존재하지 않습니다.".format(node_plug))

                if source_plug is None:
                    break_sources = cmds.listConnections(node_plug, s=True, d=False, p=True) or []
                elif _exist_dot(source_plug) and cmds.objExists(source_plug):
                    break_sources = [source_plug]
                else:
                    raise ValueError(u"{}는 유효한 외부 출력 플러그가 아닙니다.".format(source_plug))
            except (RuntimeError, TypeError, ValueError) as error:
                record_error(error)
                continue

            for break_source in break_sources:
                try:
                    cmds.disconnectAttr(break_source, node_plug)
                except RuntimeError as error:
                    record_error(error)
                else:
                    print_result["break_sources"].append(break_source)

        for destination_item in brk_destionation_list or []:
            try:
                if not isinstance(destination_item, (tuple, list)) or not len(destination_item) == 2:
                    raise ValueError( u"brk_destionation_list : {}는 (출력 속성, 외부 입력 플러그) 쌍이어야 합니다.".format(destination_item) )
                node_attr, destination_plug = destination_item
                node_plug = "{}.{}".format(node, node_attr)
                if not cmds.objExists(node_plug):
                    raise ValueError(u"{}는 존재하지 않습니다.".format(node_plug))

                if destination_plug is None:
                    break_destionations = cmds.listConnections(node_plug, s=False, d=True, p=True) or []
                elif _exist_dot(destination_plug) and cmds.objExists(destination_plug):
                    break_destionations = [destination_plug]
                else:
                    raise ValueError(u"{}는 유효한 외부 입력 플러그가 아닙니다.".format(destination_plug))
            except (RuntimeError, TypeError, ValueError) as error:
                record_error(error)
                continue

            for break_destionation in break_destionations:
                try:
                    cmds.disconnectAttr(node_plug, break_destionation)
                except RuntimeError as error:
                    record_error(error)
                else:
                    print_result["braek_destinations"].append(break_destionation)

        return print_result

            
            
    
    def _set_attr_connect_node(self, node, method_name, set_value_dict=None,
                               cnt_source_list=None, cnt_destination_list=None):
        """기존 Maya 노드의 속성값을 설정하고 입력과 출력을 연결한다.

        속성값, 입력 연결, 출력 연결 순서로 작업한다. 연결할 때 대상 속성에
        기존 입력이 있으면 새 입력으로 교체한다. 개별 작업이 실패하면
        오류를 결과에 남기고 다음 항목을 처리한다.

        Args:
            node (str): 씬에 존재하는 노드 이름. 이름이 겹치면 전체 경로를 전달한다.
            method_name (str): 오류 메시지에 표시할 호출자 이름.
            set_value_dict (dict, optional): 이 노드의 속성 이름을 키로 쓴다.
                각 값은 {"value": 값}이고 Maya 타입이 필요하면 "type"을 추가한다.
                예를 들어 {"input1": {"value": (1, 2, 3), "type": "float3"}}.
            cnt_source_list (list, optional): (외부 출력 플러그, 이 노드 입력 속성)
                쌍의 목록. 예를 들어 [("rig_CTRL.scaleX", "input2X")].
            cnt_destination_list (list, optional): (이 노드 출력 속성, 외부 입력 플러그)
                쌍의 목록. 예를 들어 [("outputX", "arm_JNT.translateX")].

        Returns:
            tuple: (node, print_result). 결과에는 노드 이름과 타입, 설정한 값,
                입력과 출력 연결, 오류 목록이 들어 있다. sources와 destinations는
                출발 플러그마다 연결에 성공한 대상 플러그를 리스트로 기록한다.
                연결 요청이 없어도 같은 형식으로 반환한다.

        Raises:
            ValueError: node가 씬에 있는 노드 하나를 가리키지 않을 때.
            TypeError: 속성 설정 계획이 딕셔너리가 아니거나 연결 계획이 목록이 아닐 때.
        """
        if not isinstance(node, self.string_type) or not node.strip() or "." in node:
            raise ValueError( u"> ikManager.{} : {}는 노드 이름이어야 합니다.".format(method_name, node) )
        node_matches = cmds.ls(node, long=True, objectsOnly=True) or []
        if not len(node_matches) == 1:
            raise ValueError( u"> ikManager.{} : 씬에서 {} 노드를 하나로 찾을 수 없습니다.".format(method_name, node) )
        self._validate_attr_connect_options(method_name, set_value_dict, cnt_source_list, cnt_destination_list)

        print_result = {
            "name": node,
            "node_type": cmds.nodeType(node_matches[0]),
            "set_attr": {},
            "sources": {},
            "destinations": {},
            "error": [],
        }
        compound_types = (
            "double2", "double3",
            "float2", "float3",
            "long2", "long3",
            "short2", "short3",
        )

        def record_error(error):
            message = u"> ikManager.{} : 오류 내용 {}".format(method_name, error)
            print(message)
            print_result["error"].append(message)

        # 속성값을 먼저 설정해 연결 전의 초기값을 지정한다.
        for input_attr, attr_data in (set_value_dict or {}).items():
            try:
                if not isinstance(attr_data, dict):
                    raise TypeError(u"{} : dict 자료형이어야 합니다.".format(input_attr))
                if "value" not in attr_data:
                    raise ValueError(u"{} : value가 정의되지 않았습니다.".format(input_attr))

                set_value = attr_data["value"]
                set_type = attr_data.get("type")
                flags = {"type": set_type} if set_type else {}
                key_data = "{}.{}".format(node, input_attr)
                if set_type in compound_types:
                    cmds.setAttr(key_data, *set_value, **flags)
                else:
                    cmds.setAttr(key_data, set_value, **flags)
                print_result["set_attr"][key_data] = set_value
            except Exception as error:
                record_error(error)

        # 외부 출력은 전체 플러그로 받고, 이 노드의 입력에는 이름과 점을 붙인다.
        for source_item in cnt_source_list or []:
            try:
                if not isinstance(source_item, (list, tuple)) or not len(source_item) == 2:
                    raise ValueError( u"cnt_source_list: {}는 (외부 출력 플러그, 입력 속성) 쌍이어야 합니다.".format(source_item) )
                source_obj_attr, node_attr = source_item
                value_data = "{}.{}".format(node, node_attr)
                cmds.connectAttr(source_obj_attr, value_data, force=True)
                print_result["sources"].setdefault(source_obj_attr, []).append(value_data)
            except Exception as error:
                record_error(error)

        # 이 노드의 출력에는 이름과 점을 붙이고, 외부 입력은 전달받은 플러그를 쓴다.
        for destination_item in cnt_destination_list or []:
            try:
                if not isinstance(destination_item, (list, tuple)) or not len(destination_item) == 2:
                    raise ValueError( u"cnt_destination_list: {}는 (출력 속성, 외부 입력 플러그) 쌍이어야 합니다.".format(destination_item) )
                output_attr, destination = destination_item
                key_out_data = "{}.{}".format(node, output_attr)
                cmds.connectAttr(key_out_data, destination, force=True)
                print_result["destinations"].setdefault(key_out_data, []).append(destination)
            except Exception as error:
                record_error(error)

        return node, print_result

    def _create_node(self, names, node_type, method_name, set_value_dict=None,
                     cnt_source_list=None, cnt_destination_list=None):
        """Maya 노드를 만들고 속성값과 입출력 연결을 설정한다.

        Maya가 반환하는 실제 이름으로 속성과 연결을 설정한다. 요청한 이름이
        이미 있으면 Maya가 새로 붙인 이름이 반환된다.

        Args:
            names (str): Maya에 요청할 노드 이름.
            node_type (str): Maya 노드 타입. 예를 들어 "multiplyDivide" 또는 "setRange".
            method_name (str): 오류 메시지에 표시할 호출자 이름.
            set_value_dict (dict, optional): 속성 이름과 초기값 계획.
                예를 들어 {"input1X": {"value": 5}}.
            cnt_source_list (list, optional): (외부 출력 플러그, 새 노드의 입력 속성) 목록.
            cnt_destination_list (list, optional): (새 노드의 출력 속성, 외부 입력 플러그) 목록.

        Returns:
            tuple: 실제 노드 이름과 작업 결과. 결과 형식은
                self._set_attr_connect_node()와 같다. 개별 설정이나 연결
                오류는 결과의 "error"에 기록된다.

        Raises:
            ValueError: 요청한 이름이나 타입이 비었거나 Maya가 타입을 인식하지 못할 때.
            TypeError: 속성 설정 계획 또는 연결 계획의 자료형이 잘못됐을 때.
            RuntimeError: Maya에서 노드를 생성할 수 없을 때.
        """
        for arg_name, arg_value in (("names", names), ("node_type", node_type)):
            if not isinstance(arg_value, self.string_type) or not arg_value.strip():
                raise ValueError( u"> ikManager.{} : {}는 비어 있지 않은 문자열이어야 합니다.".format(method_name, arg_name) )

        # 계획 자료형이 잘못되면 씬에 노드를 추가하기 전에 중단한다.
        self._validate_attr_connect_options(
            method_name, set_value_dict, cnt_source_list, cnt_destination_list
        )
        node = cmds.createNode(node_type, name=names)
        actual_type = cmds.nodeType(node)
        # Maya가 등록되지 않은 타입 대신 만든 임시 노드를 지운다.
        if actual_type in ("unknown", "unknownDag", "unknownTransform") and not actual_type == node_type:
            cmds.delete(node)
            raise ValueError(u"> ikManager.{} : {}는 등록된 Maya 노드 타입이 아닙니다.".format(method_name, node_type))

        return self._set_attr_connect_node(
            node,
            method_name,
            set_value_dict=set_value_dict,
            cnt_source_list=cnt_source_list,
            cnt_destination_list=cnt_destination_list,
        )

    def _validate_attr_connect_options(self, method_name, set_value_dict, cnt_source_list, cnt_destination_list):
        validation_data = (
            ("set_value_dict", set_value_dict, dict),
            ("cnt_source_list", cnt_source_list, list),
            ("cnt_destination_list", cnt_destination_list, list),
        )
        for arg_name, arg_value, arg_type in validation_data:
            if arg_value is not None and not isinstance(arg_value, arg_type):
                raise TypeError( u"> ikManager.{} : {}는 {} 자료형이어야 합니다.".format(method_name, arg_name, arg_type.__name__) )

    def _check_joint_descendant(self, method_name , start_joint, end_joint):
        """끝 joint가 시작 joint의 하위 계층에 있는지 확인한다.

        직접 자식과 그 아래 여러 단계의 자식을 함께 검색한다. Maya의 전체
        경로로 비교하므로 다른 부모 아래에 같은 이름이 있는 경우를 구분한다.

        Args:
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            start_joint (str): 하위 joint를 검색할 시작 joint 이름.
            end_joint (str): 하위에 있는지 확인할 끝 joint 이름.

        Returns:
            bool: 끝 joint가 시작 joint의 하위에 있으면 True.

        Raises:
            ValueError: 시작 또는 끝 joint를 씬에서 하나로 식별할 수 없는 경우.
        """
        
        start_paths = cmds.ls(start_joint, long=True, type="joint") or []
        end_paths = cmds.ls(end_joint, long=True, type="joint") or []

        for joint, paths in ((start_joint, start_paths), (end_joint, end_paths)):
            if not len(paths) == True:
                raise ValueError(u">ikManager.{} : joint를 하나로 식별할 수 없습니다: {}".format(method_name, joint))
        
        child_joints = cmds.listRelatives(start_paths[0], allDescendents=True, type="joint", fullPath=True) or []
        return end_paths[0] in child_joints

    def _get_joint_chains(self ,method_name , start_joint, end_joint):
        """시작 joint부터 끝 joint까지 이어진 경로를 순서대로 반환한다.

        끝 joint에서 출발해 바로 위의 부모 joint를 하나씩 따라간다. 시작점에
        도착하면 모은 목록을 뒤집어 시작→끝 순서로 반환한다. 다른 가지의 joint는
        목록에 들어가지 않으며, 경로에 일반 transform이 끼면 연결이 끊긴 것으로 본다.

        Args:
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            start_joint (str): 체인의 첫 joint.
            end_joint (str): 체인의 마지막 joint.

        Returns:
            list[str]: 양 끝을 포함한 joint의 전체 Maya 계층 경로 목록.

        Raises:
            ValueError: joint 이름이 모호하거나, 양 끝이 같거나, 경로가 이어지지 않는 경우.
        """
        start_paths = cmds.ls(start_joint, long=True, type="joint") or []
        end_paths = cmds.ls(end_joint, long=True, type="joint") or []

        for joint, paths in ((start_joint, start_paths), (end_joint, end_paths)):
            if not len(paths) == True:
                raise ValueError(u">ikManager.{} : joint를 하나로 식별할 수 없습니다: {}".format(method_name, joint))

        start_path = start_paths[0]
        end_path = end_paths[0]

        if start_path == end_path:
            raise ValueError( u">ikManager.{} : 시작 joint와 끝 joint는 서로 달라야 합니다.".format(method_name) )
        joint_chain = [end_path]
        while not joint_chain[-1] == start_path:
            parent_joints = cmds.listRelatives(joint_chain[-1] , p = True , type = "joint" , fullPath = True ) or []

            if not parent_joints:
                raise ValueError(u">ikManager.{} : {}에서 {}까지 이어진 joint chain이 없습니다.".format(method_name, start_joint, end_joint))
            joint_chain.append(parent_joints[0])

        joint_chain.reverse()
        return joint_chain



    
            
    def _set_distance_plan(self, distance_key, names, start_locater, end_locater):
        """두 locator를 찾아 거리 노드를 만들고 지정한 계획에 저장한다.

        locator의 shape에서 월드 위치를 읽는 플러그를 찾아 거리 노드에
        연결한다. 플러그는 ``노드.속성`` 형태의 Maya 연결 지점이다.
        계획에는 거리 노드의 shape와 transform, 두 입력 locator의 정보를 저장한다.

        Args:
            distance_key (str): ``work_plan['distance']``에서 채울 항목의 키.
            names (str): 생성할 거리 노드에 요청할 이름.
            start_locater (str): 시작 locator의 transform 또는 shape 이름.
            end_locater (str): 끝 locator의 transform 또는 shape 이름.

        Returns:
            None: 결과는 ``work_plan``에 저장된다.

        Raises:
            ValueError: 두 입력 중 하나를 유효한 locator로 찾을 수 없는 경우.
        """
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
        """Maya 노드에 숫자 속성을 만들거나 기존 속성의 제한을 변경한다.

        새 속성은 키프레임을 줄 수 있는 ``double``로 생성한다. 기존 속성은
        최소·최대 제한만 변경한다. 이 메서드는 씬을 편집하고, 계획 저장은
        이 메서드를 부른 ``add_*()`` 쪽에서 한다.

        Args:
            item (str): 속성을 소유할 기존 Maya 노드 이름.
            attr_name (str): 추가하거나 수정할 속성의 이름.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            min (int 또는 float 또는 None): 최소 제한. ``None``이면 제한을 제거한다.
            max (int 또는 float 또는 None): 최대 제한. ``None``이면 제한을 제거한다.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 대상이나 제한값이 잘못되었거나 최소값이 최대값보다 큰 경우.
        """
            
        self._exist_object_raise(item , method_name)
        self._exist_object_raise( attr_name , method_name , False , True)

        if min is not None:
            self._float_raise(min, method_name)
        if max is not None:
            self._float_raise(max, method_name)

        
        if min is not None and max is not None:
            if min > max:
                raise ValueError( u"> ikManager._set_custom_attr : min {} 이 max {} 보다 큽니다.".format(min, max) )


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
        """딕셔너리나 목록을 내부 항목까지 복사한다.

        예를 들어 기본 joint 계획 안의 축 목록까지 복사하면, 새 joint의
        보조 축을 수정해도 원본 기본값이나 다른 joint 설정에 영향을 주지 않는다.

        Args:
            data (object): 복사할 값. 일반적으로 작업계획의 기본 딕셔너리.

        Returns:
            object: 원본과 별도로 수정할 수 있는 깊은 복사본.
        """
        return copy.deepcopy(data)

    def _get_distance_between_objects(self , start_object , end_object , method_name , round_value =4):
        """두 Maya 오브젝트의 월드 위치 사이 직선 거리를 계산한다.

        월드 위치는 부모 그룹을 포함해 씬 전체를 기준으로 한 좌표다.
        두 좌표의 차이 벡터를 만들고 그 길이를 구한 뒤 반올림한다.

        Args:
            start_object (str): 첫 번째 Maya 오브젝트 이름.
            end_object (str): 두 번째 Maya 오브젝트 이름.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            round_value (int): 소수점 아래 몇 자리까지 반올림할지 지정한다. 기본값은 4.

        Returns:
            float: 현재 위치를 기준으로 잰 직선 거리.

        Raises:
            ValueError: 입력 이름이 문자열이 아니거나 씬에 존재하지 않는 경우.
        """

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
        """값이 길이나 범위에 사용할 수 있는 숫자인지 검사한다.

        정수와 실수를 허용한다. Python에서 True와 False는 숫자처럼 계산할 수
        있지만 이 검사는 두 값을 제외한다. ``0``은 유효한 숫자다.

        Args:
            value (object): 검사할 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 값이 int 또는 float가 아니거나 bool인 경우.
        """
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(u"> ikManager.{} : value 는 int , float 만 입력됩니다.".format(method_name))



    def _bool_raise(self , names , method_name):
        """값이 True 또는 False인지 확인한다.

        ``1``, ``0``, ``'True'``는 각각 숫자나 문자열이므로 이 검사를 통과하지 않는다.

        Args:
            names (object): 검사할 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 값이 bool 타입이 아닌 경우.
        """

        if not isinstance(names , bool):
            raise ValueError(u"> ikManager.{} : {} 입력은 True , False 만 가능합니다." .format(method_name , names))

    def _joint_raise(self , joint , method_name , check_registered=True):
        """Maya joint의 존재 여부, 노드 타입, 작업계획 등록 여부를 확인한다.

        등록하기 전에 joint가 맞는지만 검사하려면 ``check_registered=False``를
        넘긴다. 이미 등록된 joint를 수정하는 메서드는 기본값을 사용한다.

        Args:
            joint (str): 검사할 Maya joint 이름.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            check_registered (bool): True이면 ``work_plan['joints']``도 확인한다.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: joint를 찾을 수 없거나, 타입 또는 등록 상태가 잘못된 경우.
        """
        if not cmds.objExists(joint ):
            raise ValueError(u"> ikManager.{} : {} 는 존재하지않습니다." .format(method_name,joint))
        if not cmds.objectType(joint) == "joint":
            raise ValueError(u"> ikManager.{} : {} 는 joint 타입이 아닙니다." .format(method_name,joint))
        if check_registered and joint not in self.work_plan["joints"]:
            raise ValueError(u"> ikManager.{} : {} 는 work_joints 변수에 등록되지않았습니다. define_joint메서드를 통해 먼저 정의하십시오.".format(method_name , joint))

    def _check_item(self, item , method_name , var_string , check_None = True , check_exist = True, check_str =True, run_print = True , run_raise = False):
        """입력값을 검사하고 발견한 첫 오류를 문자열로 돌려준다.

        None, 문자열 타입, Maya 객체 존재 여부 순서로 검사한다. 첫 오류에서
        메시지를 만들고, 다음 검사를 건너뛴다. 여러 항목의 오류를 모으려면
        ``run_print=False, run_raise=False``로 호출하면 된다.

        Args:
            item (object): 검사할 Maya 노드 이름, 플러그 또는 일반 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            var_string (str): 검사할 항목의 이름. 예를 들어 ``'pv_point.name'``.
            check_None (bool): True이면 ``None``을 오류로 처리한다.
            check_exist (bool): True이면 Maya의 ``objExists()``로 존재 여부를 확인한다.
                존재 검사를 켜면 입력값이 문자열인지도 먼저 확인한다.
            check_str (bool): True이면 입력값이 문자열인지 검사한다.
            run_print (bool): True이면 오류 메시지를 출력한다. 예외 옵션이 우선한다.
            run_raise (bool): True이면 오류가 생길 때 ValueError를 발생시킨다.

        Returns:
            str: 검사에 실패하면 첫 오류 메시지. 모두 통과하면 빈 문자열 ``''``.

        Raises:
            ValueError: 검사에 실패했고 ``run_raise``가 True인 경우.

        Example:
            >>> message = manager._check_item(None, 'check_ctrl', 'ctrl', run_print=False)
        """
        print_string = ""
        
        if check_None and item is None:
            print_string = u"> ikManager.{} : {}이 None입니다.".format(method_name, var_string , item)
        elif (check_str or check_exist) and not isinstance(item, self.string_type):
            print_string = u"> ikManager.{} : {}는 문자열이어야 합니다.".format(method_name, var_string , item)
        elif check_exist and not cmds.objExists(item):
            print_string = u"> ikManager.{} : {}는 존재하지 않습니다.".format(method_name,var_string , item)

        
        if print_string:
            if run_raise:
                raise ValueError(print_string)
            if run_print:
                print(print_string)

        
        return print_string

        




    def _exist_object_raise(self , item,  method_name , check_exist = True , check_str = True):
        """문자열인지 또는 Maya 씬에 존재하는지 검사하고 실패 시 예외를 낸다.

        미래에 만들 노드 이름을 받는 메서드는 ``check_exist=False``로 호출한다.
        기존 컨트롤이나 플러그를 받아야 할 때에는 존재 검사도 사용한다.

        Args:
            item (object): 검사할 이름. 플러그 예시는 ``'arm_CTRL.scaleX'``.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            check_exist (bool): True이면 Maya 씬에서 해당 이름을 찾는다.
            check_str (bool): True이면 입력값이 문자열인지 확인한다.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 켜져 있는 검사 조건을 만족하지 못한 경우.
        """

        if check_str:
            if not isinstance(item, self.string_type):
                raise ValueError(u"> ikManager.{} : {} 는 문자열 이어야합니다."  .format(method_name,item))
        if check_exist:
            if not cmds.objExists(item ):
                raise ValueError(u"> ikManager.{} : {} 는 존재하지않습니다." .format(method_name,item))



    def is_dag(self , node_name):
        """Maya 노드가 부모·자식 계층에 속할 수 있는 타입인지 확인한다.

        DAG는 Maya에서 transform, joint, shape처럼 계층을 이루는 노드를 뜻한다.
        화면에서 숨겨진 노드도 계층에 속할 수 있다. 이름이 존재하지 않으면
        경고를 출력한다.

        Args:
            node_name (str): 검사할 Maya 노드 이름.

        Returns:
            bool: 노드 타입에 ``dagNode``가 포함되어 있으면 True.

        Example:
            >>> is_joint_in_hierarchy = manager.is_dag('elbow_JNT')
        """
        if not cmds.objExists(node_name):
            print("Warning: '{}' 오브젝트가 존재하지 않습니다.".format(node_name))
            return False
            
        inherited_types = cmds.nodeType(node_name, inherited=True)
        
        return "dagNode" in inherited_types


    def _create_distance(self, names ,  start_object_n_attr , end_object_n_attr):
        """두 위치 플러그가 보내는 값으로 실시간 거리 노드를 만든다.

        두 플러그가 씬에 존재하는지 먼저 확인한다. 거리 노드의 Maya 타입은
        ``distanceDimShape``이며, 두 플러그를 각각 ``startPoint``와 ``endPoint``에
        연결한다. 호출부는 반환된 두 이름을 작업계획에 저장할 수 있다.

        Args:
            names (str): 생성할 거리 노드에 요청할 이름.
            start_object_n_attr (str): 시작 위치 플러그. 예: ``'start_LOCShape.worldPosition[0]'``.
            end_object_n_attr (str): 끝 위치 플러그.

        Returns:
            tuple[str, str]: 거리 노드의 ``(transform 이름, shape 이름)``.

        Raises:
            ValueError: 이름이 문자열이 아니거나 위치 플러그가 씬에 존재하지 않는 경우.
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

class fkikManager():
    """FK/IK 전환 속성과 결과 오브젝트의 블렌드 네트워크를 계획하고 구성한다.

    두 입력 오브젝트를 Constraint, Scale, Visibility에 사용한다. 하나의
    스위치 속성을 setRange로 0~1 범위로 변환하여 모든 블렌드 노드를 제어한다.
    최솟값은 첫 번째 입력(FK), 최댓값은 두 번째 입력(IK)에 대응한다.

    사용 단계:
        define_* : 작업계획 등록
        check_*  : 작업계획 검증 및 오류 문자열 반환
        build_*  : 노드 생성 및 Maya 씬 연결
        connect_switch_to_blends : 스위치와 각 블렌드 노드 연결

    Example:
        # 1. 매니저 생성 및 씬 오브젝트 지정
        manager = fkikManager()
        fks = ["fk{}".format(i+1) for i in range(2)]
        iks = ["ik{}".format(i+1) for i in range(2)]
        fkiks = ["fkik{}".format(i+1) for i in range(2)]
        ctrl = "ctrl"

        # 2. 스위치 속성과 setRange 노드 등록
        manager.define_switch_attr(
            object_name=ctrl,
            attr_name="test",
            min_value=0,
            max_value=10
        )
        manager.define_switch_range_node("fkik_setRange")

        # 3. 결과 조인트별 Constraint 및 Scale 블렌드 등록
        for i in range(2):
            manager.define_blend_targets(
                destination_target=fkiks[i],
                blend_target0=fks[i],
                blend_target1=iks[i]
            )
            manager.define_constraint_blend_node(
                destination_target=fkiks[i],
                blend_node_name="{}_fkik_blendColors".format(fkiks[i])
            )
            manager.define_transform_constraints(
                destination_target=fkiks[i],
                set_parentConstraint=True
            )
            manager.define_scale_blend_node(
                destination_target=fkiks[i],
                blend_scale_node_name="{}_scale_BC".format(fkiks[i])
            )

        # 4. Visibility 전환 등록 (필요한 경우)
        manager.define_visibility_blend(
            "{}_vis_BC".format(fkiks[0]),
            fks[0],
            iks[0]
        )

        # 5. 네트워크 생성 및 스위치 연결
        manager.build_switch_attr()
        manager.build_transform_blend()
        manager.build_scale_blend()
        manager.build_visibility_blend()
        manager.connect_switch_to_blends()

    예제의 입력 조인트, 결과 조인트, 컨트롤은 Maya 씬에 미리 존재해야 한다.
    Constraint, Scale, Visibility용 blendColors에는 서로 다른 이름을 지정한다.
    """
    def __init__(self):
        """FK/IK 전환에 필요한 작업계획과 대상별 기본 데이터를 초기화한다.

        work_plan:
            object, attr, min, max: 전환 속성의 소유 노드, 속성명, 입력 범위.
            set_range_node: 전환값을 0~1로 변환하는 setRange 노드 이름.
            blend_plan: 출력 대상별 FK/IK 오브젝트와 Constraint, Scale 연결 계획.
            blend_vis: Visibility 제어용 blendColors 노드별 작업계획.

        switch_object_plan과 switch_vis_plan은 신규 등록 시 깊은 복사에 사용하는
        기본 딕셔너리이다. scale_modes는 Scale 연결 방식인 connect와 constraint를
        정의한다. 생성자 호출만으로 Maya 씬에 노드나 속성이 생성되지는 않는다.

        Example:
            manager = fkikManager()
            pprint.pprint(manager.work_plan)
        """
        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str


        self.work_plan ={
            "object" : None,
            "attr" : None,
            "min" : None,
            "max" : None,
            "set_range_node" :None,
            "blend_plan" : {},
            "blend_vis" : {}
        }
        self.switch_object_plan = {
            "blend_node" : None,
            "start_blend_object" : None,
            "end_blend_object" : None,

            "blend_constraint" : {
                "parentConstraint" : False,
                "pointConstraint" : False,
                "orientConstraint" : False,
                "scaleConstaint" : False

            },
            "scale_mode" : None,
            "blend_scale_node" : None,
            "constraint_node" : None,
            "orient_constraint_node" : None,
            "scale_constraint_node" : None
        }
        self.switch_vis_plan = {
            "blend_vis_node" : None,
            "start_blend_object" : None,
            "end_blend_object" : None
        }

        self.scale_modes = ("connect" , "constraint")

    def define_switch_attr(self , object_name , attr_name = "fkik" , min_value = 0 , max_value = 10 ):
        """FK/IK 전환 속성을 소유할 오브젝트와 값의 범위를 등록한다.

        등록한 값은 work_plan의 object, attr, min, max에 저장된다.
        기존 스위치 설정이 있다면 이 네 값을 갱신한다. 실제 사용자 속성 생성과
        setRange 노드 연결은 build_switch_attr()에서 실행된다.

        Args:
            object_name (str): 씬에 존재하는 스위치 컨트롤 또는 노드 이름.
            attr_name (str): 생성할 사용자 속성 이름. 기본값은 "fkik".
                "ctrl.fkik"처럼 플러그 전체를 넘기지 않고 속성명만 입력한다.
            min_value (int or float): 스위치의 최솟값. 기본값은 0.
            max_value (int or float): 스위치의 최댓값. 기본값은 10.

        Returns:
            None: 등록 결과는 work_plan에 저장된다.

        Raises:
            ValueError: 대상이 존재하지 않거나 문자열 검증에 실패하는 경우,
                범위가 숫자가 아니거나 bool인 경우, min_value >= max_value인 경우.

        Example:
            manager.define_switch_attr("arm_CTRL", "fkik", 0, 10)

            # work_plan: object="arm_CTRL", attr="fkik", min=0, max=10
            # 이후 build_switch_attr()가 arm_CTRL.fkik을 생성하고 0~1 범위로 변환한다.
        """
        method_name = "define_switch_attr"
        self._check_item(
            item = object_name, 
            method_name=method_name,
            var_string= "object_name",
            check_None= True,
            check_exist= True ,
            check_str= True ,
            run_print= True ,
            run_raise= True
            )

        self._check_item(
            item = attr_name,
            method_name= method_name,
            var_string= "attr_name",
            check_None= True,
            check_exist= False,
            check_str= True,
            run_print= True,
            run_raise= True
            )
        self._float_raise(min_value , method_name)
        self._float_raise(max_value , method_name)
        if not min_value < max_value:
            raise ValueError(u"> fkikManger.{} : min_value는 max_value보다 작아야 합니다.".format(method_name))
        
        #attr_plan = self._copy_data(self.switch_control_plan)
        self.work_plan["object"] = object_name
        self.work_plan["attr"] = attr_name
        self.work_plan["min"] = min_value
        self.work_plan["max"] = max_value
        


    def define_switch_range_node(self, node_name ):
        """FK/IK 스위치의 입력 범위를 0~1로 변환할 노드 이름을 등록한다.

        work_plan["set_range_node"]에 생성 예정 이름을 저장한다. 기존 Maya 노드의
        이름을 등록할 수도 있으며, 씬에서의 타입 검사는 build_switch_attr()에서 수행한다.
        define_switch_attr()의 입력 범위와 함께 사용된다.

        Args:
            node_name (str): setRange 노드 이름. 아직 씬에 없어도 된다.
                None, 빈 문자열, 공백만 있는 문자열은 허용하지 않는다.

        Returns:
            None: 작업계획에 노드 이름을 기록한다.

        Raises:
            ValueError: node_name이 문자열이 아니거나 비어 있는 경우.

        Example:
            manager.define_switch_attr("arm_CTRL", "fkik", 0, 10)
            manager.define_switch_range_node("arm_fkik_SR")
            manager.build_switch_attr()

            # arm_CTRL.fkik -> arm_fkik_SR.valueX
            # arm_fkik_SR.outValueX는 0~1 범위의 블렌드값을 출력한다.
        """
        method_name = "define_switch_range_node"
        self._check_item(
            item = node_name,
            method_name= method_name,
            var_string= "attr_name",
            check_None= True,
            check_exist= False,
            check_str= True,
            run_print= True,
            run_raise= True
            )

        
        if not node_name.strip():
            raise ValueError(u"> fkikManager.{} : 노드 이름이 비어 있습니다.".format(method_name))

        self.work_plan["set_range_node"] = node_name

    def define_blend_targets(self ,destination_target, blend_target0 , blend_target1  ):
        """하나의 출력 대상에 대응하는 두 블렌드 입력 오브젝트를 등록한다.

        work_plan["blend_plan"]의 키는 destination_target이며, 값에는 블렌드 노드,
        두 입력 오브젝트, Constraint 설정, Scale 모드와 생성된 노드 정보가 들어간다.
        신규 대상은 switch_object_plan을 깊은 복사하여 독립적인 계획을 만든다.
        이미 등록된 대상은 기존 계획을 재사용하면서 두 입력 오브젝트만 변경한다.
        이 메서드는 씬에 노드를 생성하거나 기존 연결을 변경하지 않는다.

        Args:
            destination_target (str): 최종적으로 FK/IK 결과를 전달받을 오브젝트.
            blend_target0 (str): 스위치 최솟값(정규화 값 0)에 대응하는 입력 오브젝트.
            blend_target1 (str): 스위치 최댓값(정규화 값 1)에 대응하는 입력 오브젝트.

        Returns:
            None: 대상별 계획을 저장한다.

        Raises:
            ValueError: 세 오브젝트의 이름이 문자열이 아니거나 씬에 존재하지 않는 경우.

        Example:
            manager.define_blend_targets("arm_result_JNT", "arm_fk_JNT", "arm_ik_JNT")
            manager.define_constraint_blend_node("arm_result_JNT", "arm_weight_BC")
            manager.define_transform_constraints("arm_result_JNT", set_parentConstraint=True)

            # 같은 대상을 재등록하면 blend_node와 constraint 설정을 유지한다.
            manager.define_blend_targets("arm_result_JNT", "arm_fk2_JNT", "arm_ik2_JNT")
        """
        method_name = "define_blend_targets"
        for object_node , var_name in [(blend_target0 , "blend_target0") , (blend_target1 , "blend_target1") , (destination_target , "destination_target")]:
            self._check_item(
                item = object_node,
                method_name=method_name,
                var_string= var_name,
                check_None= True,
                check_exist= True,
                check_str= True,
                run_print= True,
                run_raise= True

            )
        copy_plan = None
        if not destination_target in self.work_plan["blend_plan"]:
            copy_plan = self._copy_data(self.switch_object_plan)
        else:
            copy_plan = self.work_plan["blend_plan"].get(destination_target)

        if copy_plan is None:
            return
        copy_plan["start_blend_object"] = blend_target0
        copy_plan["end_blend_object"] = blend_target1
        self.work_plan["blend_plan"].update( {destination_target :copy_plan } )

    def define_constraint_blend_node(self ,destination_target , blend_node_name):
        """출력 대상의 Constraint 가중치에 사용할 blendColors 이름을 지정한다.

        먼저 define_blend_targets()으로 대상의 작업계획을 등록해야 한다.
        등록한 이름은 blend_plan[destination_target]["blend_node"]에 저장된다.
        이 노드의 outputR은 첫 번째 입력의 가중치, outputG는 두 번째 입력의
        가중치에 사용되며, 실제 생성과 연결은 빌드 메서드가 담당한다.

        Args:
            destination_target (str): 이미 등록된 출력 대상의 Maya 이름.
            blend_node_name (str): 가중치 제어용 blendColors 노드의 이름.
                씬에 아직 존재하지 않는 이름도 등록할 수 있다.

        Returns:
            None: 해당 대상의 blend_node 값을 갱신한다.

        Raises:
            ValueError: 대상이 존재하지 않거나 등록되지 않았거나, 이름이
                None 또는 문자열이 아닌 경우.

        Example:
            manager.define_blend_targets("arm_result_JNT", "arm_fk_JNT", "arm_ik_JNT")
            manager.define_constraint_blend_node("arm_result_JNT", "arm_weight_BC")
        """
        method_name= "define_constraint_blend_node"
        self._check_item(
            item = destination_target,
            method_name=method_name,
            var_string= "destination_target",
            check_None= True,
            check_exist= True,
            check_str= True,
            run_print= True,
            run_raise= True
            )
        self._check_item(
            item = blend_node_name,
            method_name=method_name,
            var_string= "blend_node_name",
            check_None= True,
            check_exist= False,
            check_str= True,
            run_print= True,
            run_raise= True
            )
        
        if not destination_target in self.work_plan.get("blend_plan"):
            raise ValueError("> fkikManager.{} : {} 은 작업계획에 없습니다." .format(method_name ,destination_target))

        self.work_plan["blend_plan"][destination_target].update(
            {"blend_node" : blend_node_name}
        )

    def define_scale_blend_node(self, destination_target , blend_scale_node_name):
        """Scale을 blendColors로 직접 블렌딩하는 작업계획을 설정한다.

        첫 입력의 scaleX/Y/Z는 blendColors의 color2R/G/B에, 두 번째 입력의
        scaleX/Y/Z는 color1R/G/B에 연결된다. 출력은 결과 대상에 전달된다.
        work_plan에는 blend_scale_node와 scale_mode="connect"가 저장된다.
        이 방식을 선택하면 scaleConstaint 플래그는 False로 갱신된다.
        씬에서 기존 Constraint 제거나 연결 변경은 이 등록 단계에서 하지 않는다.

        Args:
            destination_target (str): define_blend_targets()으로 등록한 출력 대상.
            blend_scale_node_name (str): Scale 전용 blendColors 노드의 이름.
                가중치 제어용 blend_node와 구분되는 이름을 사용한다.

        Returns:
            None: 대상의 Scale 계획을 갱신한다.

        Raises:
            ValueError: 대상이 존재하지 않거나 미등록 상태이거나 노드명이
                None 또는 문자열이 아닌 경우.

        Example:
            manager.define_scale_blend_node("arm_result_JNT", "arm_scale_BC")
            manager.build_scale_blend()

            # 블렌드값 0: arm_fk_JNT의 Scale
            # 블렌드값 1: arm_ik_JNT의 Scale
        """
        method_name= "define_scale_blend_node"
        self._check_item(
            item = destination_target,
            method_name=method_name,
            var_string= "destination_target",
            check_None= True,
            check_exist= True,
            check_str= True,
            run_print= True,
            run_raise= True
        )
        self._check_item(
            item = blend_scale_node_name,
            method_name=method_name,
            var_string= "blend_scale_node_name",
            check_None= True,
            check_exist= False,
            check_str= True,
            run_print= True,
            run_raise= True
            )

        if not destination_target in self.work_plan.get("blend_plan"):
            raise ValueError("> fkikManager.{} : {} 은 작업계획에 없습니다." .format(method_name , destination_target))
        
        
        self.work_plan["blend_plan"][destination_target].update(
            {"blend_scale_node" : blend_scale_node_name,
            "scale_mode" : "connect"}
        )
        self.work_plan["blend_plan"][destination_target]["blend_constraint"].update(
            { "scaleConstaint" : False}
        )

    def define_scale_constraint(self , destination_target ):
        """Scale을 scaleConstraint의 두 가중치로 블렌딩하도록 등록한다.

        직접 연결 방식 대신 두 FK/IK 입력을 Scale Constraint의 대상으로 사용한다.
        해당 계획에서 blend_scale_node는 None, scale_mode는 "constraint",
        blend_constraint["scaleConstaint"]는 True로 설정한다.
        가중치는 define_constraint_blend_node()에 등록한 blendColors를 공유한다.

        Args:
            destination_target (str): 씬에 존재하며 blend_plan에 등록된 출력 대상.

        Returns:
            None: 해당 대상의 Scale 모드와 플래그를 변경한다.

        Raises:
            ValueError: destination_target이 올바른 문자열이 아니거나,
                씬 또는 작업계획에 존재하지 않는 경우.

        Example:
            manager.define_scale_constraint("arm_result_JNT")
            manager.build_scale_blend()

            # build_scale_blend()에서 두 입력의 scaleConstraint를 생성한다.
            # 생성한 Constraint 이름은 scale_constraint_node에 저장된다.
        """
        method_name= "define_scale_constraint"
        self._check_item(
            item = destination_target,
            method_name=method_name,
            var_string= "destination_target",
            check_None= True,
            check_exist= True,
            check_str= True,
            run_print= True,
            run_raise= True
        )
        if not destination_target in self.work_plan.get("blend_plan"):
            raise ValueError("> fkikManager.{} : {} 은 작업계획에 없습니다." .format(method_name , destination_target))


        self.work_plan["blend_plan"][destination_target].update(
            {"blend_scale_node" : None,
            "scale_mode" : "constraint"}
        )
        self.work_plan["blend_plan"][destination_target]["blend_constraint"].update(
            { "scaleConstaint" : True}
        )



    def define_transform_constraints(self , destination_target , set_parentConstraint = False , set_pointConstraint = False , set_orientConstraint = False ):
        """출력 대상에 적용할 기본 Constraint 조합을 등록한다.

        Parent는 이동과 회전을 함께 처리하므로 Point 또는 Orient와 동시에 켤 수
        없다. Point와 Orient는 각각 이동과 회전을 담당하므로 함께 등록할 수 있다.
        세 플래그는 bool만 허용하며 호출할 때마다 전달된 세 설정을 갱신한다.
        기존 Scale 관련 설정은 유지된다.

        Args:
            destination_target (str): 씬에 존재하며 blend_plan에 등록된 출력 대상.
            set_parentConstraint (bool): ParentConstraint를 사용할지 지정한다.
            set_pointConstraint (bool): PointConstraint를 사용할지 지정한다.
            set_orientConstraint (bool): OrientConstraint를 사용할지 지정한다.

        Returns:
            None: 대상의 blend_constraint 딕셔너리에 세 값을 저장한다.

        Raises:
            ValueError: 대상 검증에 실패하거나 bool이 아닌 인자를 전달하는 경우,
                Parent와 Point 또는 Orient를 동시에 활성화한 경우.

        Examples:
            manager.define_transform_constraints("arm_result_JNT", set_parentConstraint=True)

            manager.define_transform_constraints(
                "arm_result_JNT",
                set_pointConstraint=True,
                set_orientConstraint=True
            )

        현재 check_blend_plan()는 Parent 또는 Point 중 하나가 True인 계획을
        요구하므로 Orient만 활성화한 계획이나 모두 False인 계획은 빌드 검증에 실패한다.
        """
        method_name= "define_transform_constraints"
        self._check_item(
            item = destination_target,
            method_name=method_name,
            var_string= "destination_target",
            check_None= True,
            check_exist= True,
            check_str= True,
            run_print= True,
            run_raise= True
        )
        if not destination_target in self.work_plan.get("blend_plan"):
            raise ValueError("> fkikManager.{} : {} 은 작업계획에 없습니다." .format(method_name , destination_target))

        if set_parentConstraint and (set_pointConstraint or set_orientConstraint):
            raise ValueError(
                u"> fkikManager.{} : constraint 설정이 서로 충돌합니다."
                .format(method_name)
            )

        check_task = [
            ( "set_parentConstraint" , set_parentConstraint),
            ( "set_pointConstraint" , set_pointConstraint),
            ( "set_orientConstraint" , set_orientConstraint) 
        ]

        for var_name , var in check_task:
            self._bool_raise(
                var , method_name
            )

        constraint_data = {
            "parentConstraint" : set_parentConstraint,
            "pointConstraint" : set_pointConstraint,
            "orientConstraint" : set_orientConstraint
        }

        self.work_plan["blend_plan"][destination_target]["blend_constraint"].update(
            constraint_data
        )


    def define_visibility_blend(self , blend_node  , start_blend_object , end_blend_object):
        """FK/IK 전환값으로 두 오브젝트의 Visibility를 제어할 계획을 등록한다.

        work_plan["blend_vis"]의 키는 blendColors 노드 이름이며 값에는 해당
        노드명과 시작/종료 오브젝트가 저장된다. 서로 다른 노드명을 사용하면
        여러 Visibility 계획을 누적할 수 있다. 동일한 이름을 다시 사용하면
        그 이름의 계획이 현재 입력 오브젝트들로 교체된다.

        Args:
            blend_node (str): Visibility 제어용 blendColors의 이름.
                아직 생성되지 않은 노드 이름을 지정할 수 있다.
            start_blend_object (str): 정규화 값 0에서 표시할 기존 Maya 오브젝트.
            end_blend_object (str): 정규화 값 1에서 표시할 기존 Maya 오브젝트.

        Returns:
            None: Visibility 작업계획을 등록한다.

        Raises:
            ValueError: 이름 검증에 실패하거나 두 대상이 씬에 존재하지 않는 경우.

        Example:
            manager.define_visibility_blend("arm_vis_BC", "arm_fk_CTRL_GRP", "arm_ik_CTRL_GRP")
            manager.build_visibility_blend()
            manager.connect_switch_to_blends()

            # arm_vis_BC.outputR -> arm_fk_CTRL_GRP.visibility
            # arm_vis_BC.outputG -> arm_ik_CTRL_GRP.visibility
        """
        method_name = "define_visibility_blend"
        self._check_item(
            item = blend_node,
            method_name=method_name,
            var_string= "blend_node",
            check_None= True,
            check_exist= False,
            check_str= True,
            run_print= True,
            run_raise= True
        )
        self._check_item(
            item = start_blend_object,
            method_name=method_name,
            var_string= "start_blend_object",
            check_None= True,
            check_exist= True,
            check_str= True,
            run_print= True,
            run_raise= True
        )
        self._check_item(
            item = end_blend_object,
            method_name=method_name,
            var_string= "end_blend_object",
            check_None= True,
            check_exist= True,
            check_str= True,
            run_print= True,
            run_raise= True
        )

        copy_data = self._copy_data(self.switch_vis_plan)
        copy_data["blend_vis_node"] = blend_node
        copy_data["start_blend_object"]=start_blend_object
        copy_data["end_blend_object"]=end_blend_object
        self.work_plan["blend_vis"].update(
            {blend_node :  copy_data}
        )





    def check_switch_plan(self , run_print = False):
        """FK/IK 스위치 속성과 setRange 생성에 필요한 작업계획을 검사한다.

        object, attr, set_range_node의 문자열 여부와 필수값을 검사하고,
        object는 씬에 존재하는지도 확인한다. attr과 set_range_node는 빌드에서
        만들 수 있으므로 존재 여부 검사를 하지 않는다. min과 max는 bool을
        제외한 숫자이어야 하며 min < max 조건을 충족해야 한다.

        Args:
            run_print (bool): True이면 수집한 오류 메시지를 출력한다.
                기본값 False는 출력 없이 검사 결과만 반환한다.

        Returns:
            str: 오류가 없으면 빈 문자열 "", 있으면 줄바꿈으로 결합된 오류 메시지.

        Example:
            error = manager.check_switch_plan(run_print=False)
            if error:
                raise ValueError(error)

        이 단계는 기존 속성의 타입이나 setRange 노드의 실제 타입은 검사하지 않는다.
        이러한 씬 상태는 build_switch_attr()에서 별도로 확인한다.
        """
        method_name=  "check_switch_plan"
        strings = []

        check_nodes = ("object", "attr", "set_range_node")
        check_floats = ("min" , "max")

        for check_node in check_nodes:
            message = self._check_item(
                item = self.work_plan.get(check_node),
                method_name= method_name,
                var_string = check_node,
                check_None = True,
                check_exist = (check_node == "object"),
                check_str= True,
                run_print= False,
                run_raise= False
                )
            if message:
                strings.append(message)

        min_value, max_value = (self.work_plan.get(var) for var in check_floats)
        if not all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in (min_value, max_value)):
            strings.append(u"> fkikManger.{} : min과 max는 숫자여야 합니다.".format(method_name))
        elif not min_value < max_value:
            strings.append(u"> fkikManger.{} : min은 max보다 작아야 합니다.".format(method_name))

        
        error = u"\n".join(strings)
        if run_print and error:
            print(error)
        return error

    def check_visibility_plan(self , run_print = True):
        """등록된 Visibility 블렌드 계획의 입력 오브젝트와 이름을 검사한다.

        각 Visibility 계획에서 blend_vis_node, start_blend_object,
        end_blend_object를 확인한다. 블렌드 노드는 추후 생성할 수 있으므로
        이름의 문자열 여부만 검사하고, 시작/종료 오브젝트는 존재 여부도 확인한다.
        등록된 계획이 비어 있으면 빈 문자열을 반환한다.

        Args:
            run_print (bool): True이면 수집한 오류를 출력한다. 기본값은 True.

        Returns:
            str: 검사 오류를 줄바꿈으로 결합한 문자열. 성공하면 빈 문자열 "".

        Example:
            message = manager.check_visibility_plan(run_print=False)
            if message:
                raise ValueError(message)

        현재 구현은 값이 비어 있는 항목을 건너뛰며, 기존 blendColors의 타입과
        visibility 플러그의 연결 가능 여부는 확인하지 않는다.
        """
        method_name = "check_visibility_plan"
        strings = []

        vis_plan_data = self.work_plan.get("blend_vis")

        for blend_node , data in vis_plan_data.items():
            if blend_node:
                blend_vis_node = data.get("blend_vis_node")
                start_blend_object = data.get("start_blend_object")
                end_blend_object = data.get("end_blend_object")
                message = None

                if blend_vis_node:
                    message = self._check_item(
                        item = blend_vis_node,
                        method_name=method_name,
                        var_string= "blend_vis_node",
                        check_None= True,
                        check_exist=False,
                        check_str=True,
                        run_print=False,
                        run_raise=False
                    )
                    if message:
                        strings.append(message)
                        message = None
                if start_blend_object:
                    message = self._check_item(
                        item = start_blend_object,
                        method_name=method_name,
                        var_string= "start_blend_object",
                        check_None= True,
                        check_exist=True,
                        check_str=True,
                        run_print=False,
                        run_raise=False
                    )
                    if message:
                        strings.append(message)
                        message = None
                if end_blend_object:
                    message = self._check_item(
                    item = end_blend_object,
                    method_name=method_name,
                    var_string= "end_blend_object",
                    check_None= True,
                    check_exist=True,
                    check_str=True,
                    run_print=False,
                    run_raise=False
                )
                if message:
                    strings.append(message)
                    message = None
        error = u"\n".join(strings)
        if run_print and error:
            print(error)
        return error                


    def check_blend_plan(self , run_print = True):
        """출력 대상별 FK/IK 블렌드 설정과 기본 Constraint 계획을 검사한다.

        출력 오브젝트와 시작/종료 입력 오브젝트가 씬에 존재하는지 확인한다.
        blend_node는 생성 예정인 이름이므로 문자열과 None 여부를 검사한다.
        blend_constraint에서 parentConstraint 또는 pointConstraint 중 하나가
        True인지 확인한다. 빈 blend_plan은 검사할 항목이 없는 상태로 처리한다.

        Args:
            run_print (bool): True이면 수집한 오류를 출력한다. 기본값은 True.

        Returns:
            str: 정상일 때 빈 문자열 "", 오류가 있으면 줄바꿈으로 결합한 메시지.

        Example:
            message = manager.check_blend_plan(run_print=False)
            if message:
                raise ValueError(message)

        Scale 모드, 노드 타입, 실제 연결 상태는 이 검사에서 모두 검증되지 않는다.
        build_transform_blend()와 build_scale_blend()가 작업 전 이 메서드를 호출한다.
        """
        method_name=  "check_blend_plan"
        strings = []
        check_nodes = ("blend_node" , "start_blend_object" ,"end_blend_object" )
        check_constraints = ("parentConstraint" , "pointConstraint" , "orientConstraint" ,"scaleConstaint")


        blend_plan_data = self.work_plan.get("blend_plan")

        for destination_target , data in blend_plan_data.items():
            if destination_target:
                message =  self._check_item(
                    item = destination_target,
                    method_name= method_name,
                    var_string= destination_target,
                    check_None = True,
                    check_exist = True,
                    check_str= True,
                    run_print= False,
                    run_raise= False
                )
                if message:
                    strings.append(message)

                if data:
                    message = None
                    for check_key in check_nodes:
                        message = self._check_item(
                                item = data[check_key],
                                method_name= method_name,
                                var_string= check_key,
                                check_None = True,
                                check_exist = (check_key != "blend_node"),
                                check_str= True,
                                run_print= False,
                                run_raise= False
                            )

                        if message:
                            strings.append(message)
                    constraint_data = data.get("blend_constraint")

                    main_constraint = None
                    for  var   in check_constraints:
                        check = constraint_data[var]
                        if main_constraint is None and var in  ("parentConstraint" ,"pointConstraint" ): 
                            if check == True:
                                main_constraint = check

                    if main_constraint is None:
                        strings.append( u"> fkikManager.{} : 'parentConstraint' , 'pointConstraint' 중 True가 아닙니다." .format(method_name))
                    
        error = u"\n".join(strings)
        if run_print and error:
            print(error)
        return error    


    def build_scale_blend(self):
        """등록된 출력 대상의 Scale 블렌드 네트워크를 생성하거나 연결한다.

        check_blend_plan()를 먼저 실행하며 scale_mode가 connect 또는
        constraint인 대상만 처리한다. 대상의 scaleX/Y/Z 입력 연결을 해제한
        뒤 선택한 방식으로 새 연결을 구성한다.

        connect 방식:
            첫 번째 입력의 Scale을 blendColors.color2R/G/B에 연결한다.
            두 번째 입력의 Scale을 color1R/G/B에 연결한다.
            outputR/G/B를 출력 대상의 scaleX/Y/Z에 연결한다.
            동일 이름의 blendColors가 존재하면 재사용하고, 없으면 생성한다.
            실제 노드 이름은 blend_plan의 blend_scale_node에 기록한다.

        constraint 방식:
            두 입력을 대상으로 maintainOffset=True인 scaleConstraint를 생성한다.
            기존 scale_constraint_node가 같은 대상에 속하며 입력 대상이 일치하면
            해당 Constraint를 재사용하고 필요한 Scale 출력 연결을 복구한다.
            가중치용 blend_node의 outputR과 outputG를 두 가중치에 연결한다.
            실제 노드 이름과 Constraint 이름은 blend_node 및 scale_constraint_node에 기록한다.

        Returns:
            None: 생성 및 연결 결과는 Maya 씬과 work_plan에 반영된다.

        Raises:
            ValueError: 작업계획 검증에 실패하거나 재사용할 Scale 노드의 타입이
                blendColors가 아닌 경우.
            RuntimeError: 연결 해제나 노드 설정, 연결 중 오류가 발생하는 경우.

        Examples:
            manager.define_scale_blend_node("arm_result_JNT", "arm_scale_BC")
            manager.build_scale_blend()

            # 또는 동일 대상에 scaleConstraint 방식 지정
            manager.define_scale_constraint("arm_result_JNT")
            manager.build_scale_blend()

        빌드 시 대상의 기존 Scale 입력이 교체될 수 있다. 재사용할 Constraint의
        타입이나 대상이 계획과 다르면 오류를 발생시킨다. 전체 전환값을 연결하려면 다른 블렌드
        노드 생성과 build_switch_attr()가 끝난 후 connect_switch_to_blends()를 호출한다.
        """
        method_name = "build_scale_blend"  
        errors = [
            self.check_blend_plan()
        ]
        string = u"\n".join(error for error in errors if error)
        if string:
            raise ValueError(string)

        blend_data = self.work_plan.get("blend_plan")
        if blend_data is None:
            raise ValueError(u"> fkikManager.{} : blend_plan 에 작업계획이 없습니다.".format(method_name))
        
        for destination_target , data in blend_data.items():

            start_blend_object = data.get("start_blend_object")
            end_blend_object = data.get("end_blend_object")
            blend_node = data.get( "blend_node")
            scale_mode = data.get("scale_mode")
            scale_node = data.get("blend_scale_node")

            if not all((destination_target, start_blend_object, end_blend_object)):
                continue

            if scale_mode not in self.scale_modes:
                continue

            #12.22 검증 후 수정
            if scale_mode == "connect" and scale_node and cmds.objExists(scale_node):
                if not self._exist_node(scale_node, "blendColors"):
                    raise ValueError(u"> fkikManager.{} : {}는 blendColors 노드여야 합니다.".format(method_name, scale_node))

            #12.22 검증 후 수정
            # 기존 ScaleConstraint를 재사용할 수 있는지 연결 해제 전에 검사한다.
            reuse_scale_constraint = False
            if scale_mode == "constraint" and blend_node:
                blend_constraint = data.get("scale_constraint_node")
                if blend_constraint and cmds.objExists(blend_constraint):
                    if not self._exist_node(blend_constraint, "scaleConstraint"):
                        raise ValueError(u"> fkikManager.{} : {}는 scaleConstraint 노드여야 합니다.".format(method_name, blend_constraint))
                    constraint_parent = cmds.listRelatives(blend_constraint, p=True, f=True) or []
                    destination_paths = cmds.ls(destination_target, long=True, objectsOnly=True) or []
                    if len(destination_paths) != 1 or constraint_parent != destination_paths:
                        raise ValueError(u"> fkikManager.{} : {}의 Constraint 대상이 작업계획과 다릅니다.".format(method_name, blend_constraint))
                    self._get_constraint_weight_connections(blend_constraint, start_blend_object, end_blend_object, method_name)
                    reuse_scale_constraint = True

            #12.22 검증 후 수정
            '''
            break_result = self._break_connect_node(  #12.22 검증 후 수정
                node = destination_target,
                method_name= method_name,
                brk_sources_list = [
                    (None , "scaleX"),
                    (None , "scaleY"),
                    (None , "scaleZ")
                ]
                
            )
            if break_result["error"]:  #12.22 검증 후 수정
                raise RuntimeError(u"\n".join(break_result["error"]))
            '''
            # 재사용할 때에는 기존 Constraint 출력 연결을 유지한다.
            if not reuse_scale_constraint:
                break_result = self._break_connect_node(
                    node = destination_target,
                    method_name= method_name,
                    brk_sources_list = [(None, "scaleX"), (None, "scaleY"), (None, "scaleZ")]
                )
                if break_result["error"]:
                    raise RuntimeError(u"\n".join(break_result["error"]))

            if scale_mode == "connect" and scale_node:
                cnt_source_data =[
                    ("{start}.scaleX".format(start=start_blend_object) , "color2R" ),
                    ("{start}.scaleY".format(start=start_blend_object) , "color2G" ),
                    ("{start}.scaleZ".format(start=start_blend_object) , "color2B" ),

                    ("{end}.scaleX".format(end=end_blend_object) , "color1R" ),
                    ("{end}.scaleY".format(end=end_blend_object) , "color1G" ),
                    ("{end}.scaleZ".format(end=end_blend_object) , "color1B" )
                ]
                cnt_destination_data = [
                    ("outputR" , "{des}.scaleX" .format(des=destination_target)),
                    ("outputG" , "{des}.scaleY" .format(des=destination_target)),
                    ("outputB" , "{des}.scaleZ" .format(des=destination_target))
                ]

                '''
                scale_node ,  result = self._create_node(
                    names = scale_node,
                    method_name= method_name,
                    node_type= "blendColors",
                    set_value_dict= None,
                    cnt_source_list= cnt_source_data,
                    cnt_destination_list= cnt_destination_data
                )
                '''
                #12.22 검증 후 수정
                if cmds.objExists(scale_node):
                    cnt_source_data = [
                        (source, attr) for source, attr in cnt_source_data
                        if not cmds.isConnected(source, "{}.{}".format(scale_node, attr), ignoreUnitConversion=True)
                    ]
                    scale_node, result = self._set_attr_connect_node(
                        node = scale_node,
                        method_name= method_name,
                        set_value_dict= None,
                        cnt_source_list= cnt_source_data,
                        cnt_destination_list= cnt_destination_data
                    )
                else:
                    scale_node, result = self._create_node(
                        names = scale_node,
                        method_name= method_name,
                        node_type= "blendColors",
                        set_value_dict= None,
                        cnt_source_list= cnt_source_data,
                        cnt_destination_list= cnt_destination_data
                    )
                if result["error"]:
                    raise RuntimeError(u"\n".join(result["error"]))

                data["blend_scale_node"] = scale_node




            elif scale_mode == "constraint" and blend_node:
                #12.22 검증 후 수정
                # blend_constraint = cmds.scaleConstraint(start_blend_object , end_blend_object , destination_target , mo =1)[0]
                if not reuse_scale_constraint:
                    blend_constraint = cmds.scaleConstraint(start_blend_object , end_blend_object , destination_target , mo =1)[0]
                    data["scale_constraint_node"] = blend_constraint
                else:
                    scale_destination_data = []
                    for axis in "XYZ":
                        output_attr = "constraintScale{}".format(axis)
                        destination_attr = "{}.scale{}".format(destination_target, axis)
                        if not cmds.isConnected("{}.{}".format(blend_constraint, output_attr), destination_attr, ignoreUnitConversion=True):
                            scale_destination_data.append((output_attr, destination_attr))
                    if scale_destination_data:
                        _, result = self._set_attr_connect_node(
                            node=blend_constraint,
                            method_name=method_name,
                            cnt_destination_list=scale_destination_data
                        )
                        if result["error"]:
                            raise RuntimeError(u"\n".join(result["error"]))
                set_value_data = {
                        "color1G" : {"value" : 1},
                        "color2R" : {"value" : 1},
                        "color1R" : {"value" : 0},  #12.22 검증 후 수정
                        "color2G" : {"value" : 0}   #12.22 검증 후 수정
                    }

                '''
                cnt_destination_data = [
                    ("outputR" , "{blend}.{start}W0".format(blend = blend_constraint , start =start_blend_object ) ),
                    ("outputG" , "{blend}.{end}W1" .format(blend = blend_constraint ,end = end_blend_object) )
                    ]
                '''
                #12.22 검증 후 수정
                cnt_destination_data = self._get_constraint_weight_connections(
                    blend_constraint, start_blend_object, end_blend_object, method_name
                )

                if cmds.objExists(blend_node):
                    blend_node, result = self._set_attr_connect_node(  #12.22 검증 후 수정
                        node = blend_node,
                        method_name= method_name,
                        set_value_dict= set_value_data,
                        cnt_destination_list= cnt_destination_data,
                        cnt_source_list= None

                    )
                else:
                    blend_node , result = self._create_node(  #12.22 검증 후 수정
                        names = blend_node,
                        node_type= "blendColors",
                        method_name= method_name,
                        set_value_dict= set_value_data,
                        cnt_destination_list= cnt_destination_data,
                        cnt_source_list= None
                    )
                if result["error"]:  #12.22 검증 후 수정
                    raise RuntimeError(u"\n".join(result["error"]))
                data["blend_node"] = blend_node  #12.22 검증 후 수정
                self.work_plan["blend_plan"][destination_target]["scale_constraint_node"] = blend_constraint
                


    def build_visibility_blend(self):
        """Visibility 블렌드 계획에 따라 blendColors와 표시 연결을 구성한다.

        등록된 두 오브젝트의 visibility에 blendColors의 출력을 연결한다.
        color1의 R/G 값을 0/1로, color2의 R/G 값을 1/0으로 설정하므로
        blender=0에서는 첫 번째 오브젝트가, blender=1에서는 두 번째 오브젝트가
        표시된다. 중간값에서는 양쪽 출력이 0과 1 사이의 값을 갖는다.
        기존 이름의 노드가 존재하면 설정 및 연결에 재사용하고, 없으면 생성한다.

        Returns:
            None: Maya 씬을 편집하고 실제 노드명을 blend_vis_node에 기록한다.

        Raises:
            ValueError: Visibility 계획 검사에서 오류를 발견한 경우.
            RuntimeError: 노드 생성, 속성 설정 또는 연결 처리 중 오류가 발생한 경우.

        Example:
            manager.define_visibility_blend("arm_vis_BC", "arm_fk_CTRL_GRP", "arm_ik_CTRL_GRP")
            manager.build_visibility_blend()

            # arm_vis_BC.outputR -> arm_fk_CTRL_GRP.visibility
            # arm_vis_BC.outputG -> arm_ik_CTRL_GRP.visibility

        스위치 속성의 값과 blender를 실제로 연결하는 작업은
        connect_switch_to_blends()에서 수행한다. 기존 Visibility 입력은 교체될 수 있다.
        """
        method_name = "build_visibility_blend"
        
        errors = [
                    self.check_visibility_plan()
        ]
        string = u"\n".join(error for error in errors if error)
        if string:
            raise ValueError(string)      

        blend_vis_data = self.work_plan.get("blend_vis")
        if blend_vis_data is None:
            raise ValueError(u"> fkikManager.{} : blend_vis에 작업계획이 없습니다.".format(method_name))

        for blend_node , data in blend_vis_data.items():
            start_vis_object = data.get("start_blend_object")
            end_vis_object = data.get("end_blend_object")
            blend_node = data.get("blend_vis_node")

            if not all((blend_node , start_vis_object , end_vis_object)):
                continue

            set_value_data = {
                "color1G" : {"value" : 1},
                "color2R" : {"value" : 1},
                "color1R" : {"value" : 0},  #12.22 검증 후 수정
                "color2G" : {"value" : 0}   #12.22 검증 후 수정
            }
            cnt_destination_data = [
                ("outputR" , "{start}.visibility" .format(start = start_vis_object) ),
                ("outputG" , "{end}.visibility" .format(end = end_vis_object))
            ]

            if cmds.objExists(blend_node):
                blend_node, result = self._set_attr_connect_node(  #12.22 검증 후 수정
                    node= blend_node,
                    method_name= method_name,
                    set_value_dict= set_value_data,
                    cnt_destination_list=cnt_destination_data
                )
            else:
                blend_node , result = self._create_node(  #12.22 검증 후 수정
                    names= blend_node,
                    node_type= "blendColors",
                    method_name= method_name,
                    set_value_dict= set_value_data,
                    cnt_destination_list= cnt_destination_data,
                    cnt_source_list= None
                )
            if result["error"]:  #12.22 검증 후 수정
                raise RuntimeError(u"\n".join(result["error"]))
            data["blend_vis_node"] = blend_node  #12.22 검증 후 수정

    def connect_switch_to_blends(self):
        """스위치 setRange 출력값을 등록된 블렌드 노드들의 blender에 연결한다.

        blend_plan에서 blend_node와 blend_scale_node를, blend_vis에서
        blend_vis_node를 모은다. 씬에 존재하는 노드마다 blender의 기존 입력
        연결을 해제하고 work_plan["set_range_node"].outValueX를 연결한다.
        등록됐지만 씬에 존재하지 않는 블렌드 노드는 건너뛴다.

        Returns:
            None: 등록된 블렌드 노드들의 입력 연결을 갱신한다.

        Raises:
            ValueError: 스위치 계획이 유효하지 않거나 setRange 노드가 존재하지 않는 경우.
            RuntimeError: 기존 연결 해제 또는 새 입력 연결에 실패한 경우.

        Example:
            manager.build_switch_attr()
            manager.build_transform_blend()
            manager.build_scale_blend()
            manager.build_visibility_blend()
            manager.connect_switch_to_blends()

            # arm_fkik_SR.outValueX -> arm_weight_BC.blender
            # arm_fkik_SR.outValueX -> arm_scale_BC.blender
            # arm_fkik_SR.outValueX -> arm_vis_BC.blender

        각 블렌드 노드와 setRange가 씬에 만들어진 뒤 호출해야 한다.
        기존 blender 연결을 교체하므로 다른 드라이버가 연결되어 있다면 영향을 받는다.
        """
        method_name = "connect_switch_to_blends"
        errors =[
            self.check_switch_plan()
        ]
        string = u"\n".join(error for error in errors if error)
        if string:
            raise ValueError(string)

        same_nodes = []
        setRange_node = self.work_plan.get("set_range_node")
        if not cmds.objExists(setRange_node):
            raise ValueError(u"> fkikManager.{} : set_range_node 가 존재하지않습니다.".format(method_name))

        blend_plan_data = self.work_plan.get("blend_plan")
        blend_vis_data = self.work_plan.get("blend_vis")
        nodes = []

        blend_plan_nodes =list(set([data.get("blend_node")  for  _, data in blend_plan_data.items() if data.get("blend_node")]))
        blend_scale_nodes =list(set([data.get("blend_scale_node")  for  _, data in blend_plan_data.items() if data.get("blend_scale_node")]))
        blend_vis_nodes = list(set([data.get("blend_vis_node") for _ , data in blend_vis_data.items() if data.get("blend_vis_node")]))
        nodes += blend_plan_nodes
        nodes += blend_vis_nodes
        nodes += blend_scale_nodes
        
        for node in nodes:
            if not cmds.objExists(node):
                continue

            break_result = self._break_connect_node(  #12.22 검증 후 수정
                node = node,
                method_name= method_name,
                brk_sources_list=[
                    (None , "blender")
                ]
            )
            if break_result["error"]:  #12.22 검증 후 수정
                raise RuntimeError(u"\n".join(break_result["error"]))

            _, result = self._set_attr_connect_node(  #12.22 검증 후 수정
                node=node,
                method_name=method_name,
                cnt_source_list=[
                    ("{sr}.outValueX".format(sr =setRange_node ), "blender")
                ]
            )
            if result["error"]:  #12.22 검증 후 수정
                raise RuntimeError(u"\n".join(result["error"]))




    def build_transform_blend(self):
        """FK/IK 입력 오브젝트를 Constraint와 blendColors로 블렌딩한다.

        각 출력 대상의 blend_constraint 설정을 읽어 Parent 또는 Point를 생성한다.
        Parent가 꺼져 있고 Orient가 켜져 있으면 별도의 OrientConstraint도 생성한다.
        Constraint는 maintainOffset=True로 생성된다. 가중치용 blendColors는
        기존 이름의 노드를 재사용하거나 신규 생성한다.

        blender가 0일 때 outputR=1, outputG=0이며, blender가 1일 때는
        outputR=0, outputG=1이 된다. outputR은 첫 번째 입력의 가중치(W0),
        outputG는 두 번째 입력의 가중치(W1)에 연결한다. Point와 Orient를
        함께 사용할 때도 같은 blendColors에서 각 Constraint의 가중치를 공급한다.

        Returns:
            None: Maya 씬에 생성한 노드 정보를 작업계획에 기록한다.
                constraint_node에는 Parent 또는 Point의 이름을,
                orient_constraint_node에는 생성한 Orient의 이름을 기록한다.

        Raises:
            ValueError: 대상별 작업계획이나 노드 검증에 실패한 경우.
            RuntimeError: Constraint 생성 또는 가중치 연결에 실패한 경우.

        Examples:
            manager.define_transform_constraints("arm_result_JNT", set_parentConstraint=True)
            manager.build_transform_blend()

            # 또는 Point와 Orient를 함께 사용할 수 있다.
            manager.define_transform_constraints(
                "arm_result_JNT",
                set_pointConstraint=True,
                set_orientConstraint=True
            )
            manager.build_transform_blend()

        현재 검증은 Parent 또는 Point가 활성화된 계획을 요구한다. 이 메서드는
        Constraint를 새로 생성하므로 기존 리그를 재빌드하는 경우에는 기존
        Constraint와 연결 상태를 확인해야 한다. 최종 스위치 연결은
        connect_switch_to_blends()에서 수행한다.
        """
        method_name = "build_transform_blend"    
        errors = [
            self.check_blend_plan()
        ]
        string = u"\n".join(error for error in errors if error)
        if string:
            raise ValueError(string)
        

        blend_data = self.work_plan.get("blend_plan")

        if blend_data is None:
            raise ValueError(u"> fkikManager.{} : blend_plan 에 작업계획이 없습니다.".format(method_name))


        for destination_target , data in blend_data.items():
            
            parent_check = data["blend_constraint"].get("parentConstraint")
            point_check = data["blend_constraint"].get("pointConstraint")
            orient_check = data["blend_constraint"].get("orientConstraint")

            start_blend_object = data.get("start_blend_object")
            end_blend_object = data.get("end_blend_object")
            blend_node = data.get( "blend_node")
            blend_constraint = None
            blend_orient_constraint = None
            

            if all((destination_target , start_blend_object , end_blend_object)):
                if parent_check:
                    blend_constraint = cmds.parentConstraint(start_blend_object ,end_blend_object, destination_target , mo =1)[0]
                if point_check:
                    if not parent_check:  #12.22 검증 후 수정
                        blend_constraint = cmds.pointConstraint(start_blend_object ,end_blend_object, destination_target , mo =1)[0]
                if orient_check:
                    if not parent_check:  #12.22 검증 후 수정
                        blend_orient_constraint = cmds.orientConstraint(start_blend_object ,end_blend_object, destination_target , mo =1)[0]

            
            if blend_node:
                '''
                cnt_destination_data = [
                        ("outputG" , "{blend}.{start}W0".format(blend = blend_constraint , start =start_blend_object ) ),
                        ("outputR" , "{blend}.{end}W1" .format(blend = blend_constraint ,end = end_blend_object) )
                ]
                '''
                #12.22 검증 후 수정
                '''
                cnt_destination_data = [
                        ("outputR" , "{blend}.{start}W0".format(blend = blend_constraint , start =start_blend_object ) ),
                        ("outputG" , "{blend}.{end}W1" .format(blend = blend_constraint ,end = end_blend_object) )
                ]
                '''
                #12.22 검증 후 수정
                cnt_destination_data = self._get_constraint_weight_connections(
                    blend_constraint, start_blend_object, end_blend_object, method_name
                )
                set_value_data = {
                        "color1G" : {"value" : 1},
                        "color2R" : {"value" : 1},
                        "color1R" : {"value" : 0},  #12.22 검증 후 수정
                        "color2G" : {"value" : 0}   #12.22 검증 후 수정
                    }


                if cmds.objExists(blend_node):
                    blend_node, result = self._set_attr_connect_node(  #12.22 검증 후 수정
                        node= blend_node,
                        method_name= method_name,
                        set_value_dict= set_value_data,
                        cnt_destination_list=cnt_destination_data
                    )
                else:
                    blend_node, result = self._create_node(  #12.22 검증 후 수정
                        names= blend_node,
                        node_type= "blendColors",
                        method_name= method_name,
                        set_value_dict= set_value_data,
                        cnt_destination_list=cnt_destination_data
                    )
                if result["error"]:  #12.22 검증 후 수정
                    raise RuntimeError(u"\n".join(result["error"]))
                data["blend_node"] = blend_node  #12.22 검증 후 수정

                '''
                if orient_check:
                    self._set_attr_connect_node(
                        node = blend_orient_constraint,
                        method_name= method_name,
                        set_value_dict= set_value_data,
                        cnt_destination_list=cnt_destination_data
                    )
                    self.work_plan["blend_plan"][destination_target]["orient_constraint_node"] = blend_orient_constraint
                '''
                #12.22 검증 후 수정
                if blend_orient_constraint:
                    '''
                    cnt_orient_data = [
                        ("outputR" , "{blend}.{start}W0".format(blend = blend_orient_constraint , start = start_blend_object)),
                        ("outputG" , "{blend}.{end}W1".format(blend = blend_orient_constraint , end = end_blend_object))
                    ]
                    '''
                    #12.22 검증 후 수정
                    cnt_orient_data = self._get_constraint_weight_connections(
                        blend_orient_constraint, start_blend_object, end_blend_object, method_name
                    )
                    _, result = self._set_attr_connect_node(
                        node = blend_node,
                        method_name= method_name,
                        cnt_destination_list=cnt_orient_data
                    )
                    if result["error"]:
                        raise RuntimeError(u"\n".join(result["error"]))
                    self.work_plan["blend_plan"][destination_target]["orient_constraint_node"] = blend_orient_constraint

                self.work_plan["blend_plan"][destination_target]["constraint_node"] = blend_constraint
                

    def build_switch_attr(self):
        """FK/IK 스위치 속성을 생성하고 입력값을 0~1로 변환하는 setRange를 구성한다.

        define_switch_attr()와 define_switch_range_node()에서 저장한
        object, attr, min, max, set_range_node를 사용한다.
        스위치 속성이 없으면 keyable double 속성을 생성한다. 이미 있으면
        타입, 최소 제한 및 최대 제한을 검사한다. 기존 속성이 double이면 범위만
        갱신하여 속성의 값과 기존 연결, 키프레임을 유지한다. 타입이 다르면 기존
        속성을 보존하고 ValueError를 발생시킨다.

        setRange.oldMinX/oldMaxX에는 스위치 입력 범위를 설정하고,
        minX/maxX에는 0/1을 설정한다. 스위치 속성을 setRange.valueX에 연결하며,
        동일 연결이 이미 있다면 생략한다. 기존 setRange 노드는 재사용한다.

        Returns:
            None: 실제 setRange 노드 이름을 work_plan["set_range_node"]에 저장한다.

        Raises:
            ValueError: 스위치 계획이 유효하지 않거나 기존 노드가 setRange 타입이 아닌 경우.
            RuntimeError: 속성 생성, 값 설정 또는 연결 중 Maya 오류가 발생한 경우.

        Example:
            manager.define_switch_attr("arm_CTRL", "fkik", 0, 10)
            manager.define_switch_range_node("arm_fkik_SR")
            manager.build_switch_attr()

            # arm_CTRL.fkik=0  -> arm_fkik_SR.outValueX=0
            # arm_CTRL.fkik=5  -> arm_fkik_SR.outValueX=0.5
            # arm_CTRL.fkik=10 -> arm_fkik_SR.outValueX=1

        주의:
            범위 변경 후 기존 키프레임은 유지된다. 범위가 바뀌면 setRange의 변환 결과도 바뀐다.
            모든 블렌드 노드의 blender와 연결할 때는 connect_switch_to_blends()를 사용한다.
        """
        method_name = "build_switch_attr"
        errors = [
            self.check_switch_plan()
        ]
        string = u"\n".join(error for error in errors if error)
        if string:
            raise ValueError(string)

        switch_objects = self.work_plan.get("object")
        attr = self.work_plan.get("attr")
        min_value = self.work_plan.get("min")
        max_value = self.work_plan.get("max")
        setRange = self.work_plan.get("set_range_node")

        object_attr = "{}.{}".format(switch_objects , attr)
        exist_setRange = cmds.objExists(setRange)
        if exist_setRange and not self._exist_node(setRange, "setRange"):
            raise ValueError(u"> fkikManger.{} : {}는 setRange 노드여야 합니다.".format(method_name, setRange))

        exist_attr = cmds.attributeQuery(attr , node = switch_objects , ex = True)
        if not exist_attr:
            self._set_custom_attr(
                item = switch_objects,
                attr_name= attr,
                method_name= method_name,
                min = min_value,
                max = max_value
            )
        if exist_attr:
            attr_type = cmds.getAttr(object_attr , type = True)
            has_min =cmds.attributeQuery(attr, node=switch_objects, minExists=True)
            has_max = cmds.attributeQuery(attr, node=switch_objects, maxExists=True)

            get_min_value = cmds.attributeQuery(attr, node=switch_objects, minimum=True)[0] if has_min else None
            get_max_value = cmds.attributeQuery(attr, node=switch_objects, maximum=True)[0] if has_max else None

            check_min = get_min_value == min_value
            check_max = get_max_value == max_value
            check_type =  attr_type == "double"

            check_all = all((has_max,has_min, check_max, check_min , check_type))
            '''
            if not check_all:
                cmds.deleteAttr(object_attr)
                self._set_custom_attr(
                    item = switch_objects,
                    attr_name= attr,
                    method_name= method_name,
                    min = min_value,
                    max = max_value
                )
            '''
            #12.22 검증 후 수정
            if not check_type:
                raise ValueError(u"> fkikManager.{} : {}는 double 속성이어야 합니다. 기존 속성을 유지합니다.".format(method_name, object_attr))
            if not check_all:
                self._set_custom_attr(
                    item = switch_objects,
                    attr_name= attr,
                    method_name= method_name,
                    min = min_value,
                    max = max_value
                )

        set_value_dict = {
            "oldMinX": {"value": min_value},
            "oldMaxX": {"value": max_value},
            "minX": {"value": 0},
            "maxX": {"value": 1},
        }
        cnt_source_list = [(object_attr, "valueX")]

        if exist_setRange:
            if cmds.isConnected(object_attr, setRange + ".valueX", ignoreUnitConversion=True):
                cnt_source_list = []
            setRange, result = self._set_attr_connect_node(
                node=setRange,
                method_name=method_name,
                set_value_dict=set_value_dict,
                cnt_source_list=cnt_source_list,
            )
        else:
            setRange, result = self._create_node(
                names=setRange,
                node_type="setRange",
                method_name=method_name,
                set_value_dict=set_value_dict,
                cnt_source_list=cnt_source_list,
            )

        if result["error"]:
            raise RuntimeError(u"\n".join(result["error"]))
        self.work_plan["set_range_node"] = setRange

            
    #-------------------------------------helper

    #12.22 검증 후 수정
    def _get_constraint_weight_connections(self, constraint_node, start_blend_object, end_blend_object, method_name):
        """Constraint의 실제 가중치 속성을 조회하여 블렌드 연결 계획을 반환한다.

        targetList와 weightAliasList의 대응 순서를 이용한다. 대상의 전체 DAG
        경로를 비교하여 이름에 namespace가 있거나 짧은 이름이 중복되어도
        올바른 가중치 속성을 선택한다.

        Args:
            constraint_node (str): Parent, Point, Orient 또는 ScaleConstraint 이름.
            start_blend_object (str): 블렌드값 0에 대응하는 입력 대상.
            end_blend_object (str): 블렌드값 1에 대응하는 입력 대상.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Returns:
            list: [("outputR", 첫 번째 대상의 가중치 플러그),
                   ("outputG", 두 번째 대상의 가중치 플러그)].

        Raises:
            ValueError: Constraint 타입이나 두 대상이 작업계획과 일치하지 않는 경우.

        Example:
            cnt_data = self._get_constraint_weight_connections(
                "arm_parentConstraint1", "|FK|arm_JNT", "|IK|arm_JNT", "build_transform_blend"
            )
        """
        constraint_commands = {
            "parentConstraint": cmds.parentConstraint,
            "pointConstraint": cmds.pointConstraint,
            "orientConstraint": cmds.orientConstraint,
            "scaleConstraint": cmds.scaleConstraint
        }
        constraint_command = constraint_commands.get(cmds.nodeType(constraint_node))
        if constraint_command is None:
            raise ValueError(u"> fkikManager.{} : {}는 지원되는 Constraint 타입이 아닙니다.".format(method_name, constraint_node))

        target_list = constraint_command(constraint_node, q=True, targetList=True) or []
        weight_aliases = constraint_command(constraint_node, q=True, weightAliasList=True) or []
        target_paths = [cmds.ls(target, long=True, objectsOnly=True) or [] for target in target_list]
        start_paths = cmds.ls(start_blend_object, long=True, objectsOnly=True) or []
        end_paths = cmds.ls(end_blend_object, long=True, objectsOnly=True) or []

        if len(target_list) != 2 or len(weight_aliases) != 2 or len(start_paths) != 1 or len(end_paths) != 1:
            raise ValueError(u"> fkikManager.{} : {}의 두 Constraint 대상을 확인할 수 없습니다.".format(method_name, constraint_node))
        if start_paths == end_paths or start_paths not in target_paths or end_paths not in target_paths:
            raise ValueError(u"> fkikManager.{} : {}의 입력 대상이 작업계획과 다릅니다.".format(method_name, constraint_node))

        start_alias = weight_aliases[target_paths.index(start_paths)]
        end_alias = weight_aliases[target_paths.index(end_paths)]
        return [
            ("outputR", "{}.{}".format(constraint_node, start_alias)),
            ("outputG", "{}.{}".format(constraint_node, end_alias))
        ]

    def _exist_node(self, item, node_type=None):
        """Maya 씬에서 지정한 이름이 존재하는지, 필요하면 노드 타입도 확인한다.

        Args:
            item (str): 검사할 Maya 노드의 이름.
            node_type (str or None): 예상하는 노드 타입. 문자열을 지정하면
                실제 타입과 정확하게 일치하는지 확인한다. None이면 존재 여부만 검사한다.

        Returns:
            bool: 노드가 존재하고 지정된 타입 조건을 충족하면 True, 아니면 False.

        Examples:
            self._exist_node("arm_weight_BC")
            self._exist_node("arm_weight_BC", "blendColors")
            self._exist_node("arm_fkik_SR", "setRange")
        """
        exist = cmds.objExists(item)
        if exist and isinstance(node_type, self.string_type):
            return cmds.nodeType(item) == node_type
        return exist

    def _break_connect_node(self, node, method_name, brk_sources_list=None,
                            brk_destionation_list=None):
        """지정한 Maya 노드의 입력 및 출력 연결을 해제한다.

        지정한 노드의 속성을 기준으로 들어오는 연결과 나가는 연결을 각각
        해제할 수 있다. 속성 이름 앞에는 node가 자동으로 붙으며, 외부
        플러그는 "노드이름.속성" 형식으로 전달한다.

        Args:
            node (str): 연결을 해제할 기준 노드. 이름이 중복되면 전체 경로로 지정한다.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            brk_sources_list (list, optional): (외부 출력 플러그, 기준 노드의 입력 속성)
                쌍의 목록. 외부 출력 플러그를 None으로 지정하면 해당 입력 속성에
                연결된 소스를 찾아 해제한다.
            brk_destionation_list (list, optional): (기준 노드의 출력 속성, 외부 입력 플러그)
                쌍의 목록. 외부 입력 플러그를 None으로 지정하면 해당 출력 속성에
                연결된 모든 대상을 찾아 해제한다.

        Returns:
            dict: 노드 이름(name), 노드 타입(node_type), 해제에 성공한 외부
                출력 플러그 목록(break_sources), 외부 입력 플러그 목록
                (braek_destinations), 오류 메시지 목록(error).

        Raises:
            ValueError: 노드 이름이 유효하지 않거나 노드를 하나로 찾을 수 없을 때,
                또는 연결 목록이 list 자료형이 아닐 때.

        Examples:
            1. 특정 입력 및 출력 연결만 해제한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[("rig_CTRL.scaleX", "input2X")],
                    brk_destionation_list=[("outputX", "arm_JNT.translateX")]
                )

            위 연결들이 존재하여 정상적으로 해제되면 반환값은 다음과 같다.

                {
                    "name": "arm_length_md",
                    "node_type": "multiplyDivide",
                    "break_sources": ["rig_CTRL.scaleX"],
                    "braek_destinations": ["arm_JNT.translateX"],
                    "error": []
                }

            2. 외부 플러그 이름을 모를 때 해당 속성의 연결을 자동으로 찾아 해제한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[(None, "input1X"), (None, "input2X")],
                    brk_destionation_list=[("outputX", None)]
                )

            input1X, input2X의 입력 연결과 outputX의 모든 출력 연결을 해제한다.
            지정하지 않은 속성의 연결은 유지한다.

            3. 입력 연결만 해제하고 출력 연결은 유지한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[(None, "input2X")],
                    brk_destionation_list=None
                )

            arm_length_md.input2X에 들어오는 연결을 찾아 해제한다.

            4. 출력 연결만 해제하고 입력 연결은 유지한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=None,
                    brk_destionation_list=[("outputX", None)]
                )

            arm_length_md.outputX에서 나가는 모든 연결을 해제한다.

            5. 입력과 출력 목록을 모두 None으로 지정한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=None,
                    brk_destionation_list=None
                )

            노드 정보만 반환하며 어떠한 연결도 해제하지 않는다.

        연결 목록 자체가 None 또는 빈 리스트이면 해당 방향은 처리하지 않는다.
        튜플 안의 None은 외부 플러그 위치에만 사용한다.
        자동 탐색 시 연결이 없으면 건너뛴다. 항목별 검증이나 해제에 실패하면
        error에 기록하고 다음 항목을 계속 처리한다.
        """
        if not isinstance(node, self.string_type) or not node.strip() or "." in node:
            raise ValueError( u"> fkikManger.{} : {}는 노드 이름이어야 합니다.".format(method_name, node) )

        node_matches = cmds.ls(node, long=True, objectsOnly=True) or []
        if not len(node_matches) == 1:
            raise ValueError( u"> fkikManger.{} : 씬에서 {} 노드를 하나로 찾을 수 없습니다.".format(method_name, node) )

        for arg_name, items in (
            ("brk_sources_list", brk_sources_list),
            ("brk_destionation_list", brk_destionation_list),
        ):
            if items is not None and not isinstance(items, list):
                raise ValueError( u"> fkikManger.{} : {}는 list 자료형이어야 합니다.".format(method_name, arg_name) )

        node = node_matches[0]
        print_result = {
            "name": node,
            "node_type": cmds.nodeType(node),
            "break_sources": [],
            "braek_destinations": [],
            "error": [],
        }

        def _exist_dot(item):
            return isinstance(item, self.string_type) and "." in item

        def record_error(error):
            message = u"> fkikManger.{} : 오류 내용 {}".format(method_name, error)
            print_result["error"].append(message)

        for source_item in brk_sources_list or []:
            try:
                if not isinstance(source_item, (tuple, list)) or not len(source_item) == 2:
                    raise ValueError( u"brk_sources_list : {}는 (외부 출력 플러그, 입력 속성) 쌍이어야 합니다.".format(source_item) )
                source_plug, node_attr = source_item
                node_plug = "{}.{}".format(node, node_attr)
                if not cmds.objExists(node_plug):
                    raise ValueError(u"{}는 존재하지 않습니다.".format(node_plug))

                if source_plug is None:
                    break_sources = cmds.listConnections(node_plug, s=True, d=False, p=True) or []
                elif _exist_dot(source_plug) and cmds.objExists(source_plug):
                    break_sources = [source_plug]
                else:
                    raise ValueError(u"{}는 유효한 외부 출력 플러그가 아닙니다.".format(source_plug))
            except (RuntimeError, TypeError, ValueError) as error:
                record_error(error)
                continue

            for break_source in break_sources:
                try:
                    cmds.disconnectAttr(break_source, node_plug)
                except RuntimeError as error:
                    record_error(error)
                else:
                    print_result["break_sources"].append(break_source)

        for destination_item in brk_destionation_list or []:
            try:
                if not isinstance(destination_item, (tuple, list)) or not len(destination_item) == 2:
                    raise ValueError( u"brk_destionation_list : {}는 (출력 속성, 외부 입력 플러그) 쌍이어야 합니다.".format(destination_item) )
                node_attr, destination_plug = destination_item
                node_plug = "{}.{}".format(node, node_attr)
                if not cmds.objExists(node_plug):
                    raise ValueError(u"{}는 존재하지 않습니다.".format(node_plug))

                if destination_plug is None:
                    break_destionations = cmds.listConnections(node_plug, s=False, d=True, p=True) or []
                elif _exist_dot(destination_plug) and cmds.objExists(destination_plug):
                    break_destionations = [destination_plug]
                else:
                    raise ValueError(u"{}는 유효한 외부 입력 플러그가 아닙니다.".format(destination_plug))
            except (RuntimeError, TypeError, ValueError) as error:
                record_error(error)
                continue

            for break_destionation in break_destionations:
                try:
                    cmds.disconnectAttr(node_plug, break_destionation)
                except RuntimeError as error:
                    record_error(error)
                else:
                    print_result["braek_destinations"].append(break_destionation)

        return print_result

    def _set_attr_connect_node(self, node, method_name, set_value_dict=None,
                               cnt_source_list=None, cnt_destination_list=None):
        """기존 Maya 노드의 속성값을 설정하고 입력과 출력을 연결한다.

        속성값, 입력 연결, 출력 연결 순서로 작업한다. 연결할 때 대상 속성에
        기존 입력이 있으면 새 입력으로 교체한다. 개별 작업이 실패하면
        오류를 결과에 남기고 다음 항목을 처리한다.

        Args:
            node (str): 씬에 존재하는 노드 이름. 이름이 겹치면 전체 경로를 전달한다.
            method_name (str): 오류 메시지에 표시할 호출자 이름.
            set_value_dict (dict, optional): 이 노드의 속성 이름을 키로 쓴다.
                각 값은 {"value": 값}이고 Maya 타입이 필요하면 "type"을 추가한다.
                예를 들어 {"input1": {"value": (1, 2, 3), "type": "float3"}}.
            cnt_source_list (list, optional): (외부 출력 플러그, 이 노드 입력 속성)
                쌍의 목록. 예를 들어 [("rig_CTRL.scaleX", "input2X")].
            cnt_destination_list (list, optional): (이 노드 출력 속성, 외부 입력 플러그)
                쌍의 목록. 예를 들어 [("outputX", "arm_JNT.translateX")].

        Returns:
            tuple: (node, print_result). 결과에는 노드 이름과 타입, 설정한 값,
                입력과 출력 연결, 오류 목록이 들어 있다. sources와 destinations는
                출발 플러그마다 연결에 성공한 대상 플러그를 리스트로 기록한다.
                연결 요청이 없어도 같은 형식으로 반환한다.

        Raises:
            ValueError: node가 씬에 있는 노드 하나를 가리키지 않을 때.
            TypeError: 속성 설정 계획이 딕셔너리가 아니거나 연결 계획이 목록이 아닐 때.

        Examples:
            # 기존 blendColors에 값, 입력 및 출력 연결을 한 번에 설정한다.
            node, result = self._set_attr_connect_node(
                node="arm_weight_BC",
                method_name="build_transform_blend",
                set_value_dict={
                    "color1R": {"value": 0},
                    "color1G": {"value": 1},
                    "color2R": {"value": 1},
                    "color2G": {"value": 0}
                },
                cnt_source_list=[("arm_fkik_SR.outValueX", "blender")],
                cnt_destination_list=[("outputR", "arm_fk_CTRL_GRP.visibility"),
                                      ("outputG", "arm_ik_CTRL_GRP.visibility")]
            )

            if result["error"]:
                raise RuntimeError(u"\\n".join(result["error"]))

            # 값 설정 없이 연결만 작업할 수도 있다.
            node, result = self._set_attr_connect_node(
                "arm_weight_BC", "build", set_value_dict=None,
                cnt_source_list=[("arm_fkik_SR.outValueX", "blender")]
            )

        result["set_attr"]는 전체 플러그별 설정값을, result["sources"]와
        result["destinations"]는 입력과 출력의 성공한 연결 정보를 기록한다.
        실패한 항목은 result["error"]에서 확인한다. 각 선택 인자가 None이면
        그 작업을 생략하며, 이미 성공한 작업은 이후 오류가 나도 되돌리지 않는다.
        """
        if not isinstance(node, self.string_type) or not node.strip() or "." in node:
            raise ValueError( u"> fkikManger.{} : {}는 노드 이름이어야 합니다.".format(method_name, node) )
        node_matches = cmds.ls(node, long=True, objectsOnly=True) or []
        if not len(node_matches) == 1:
            raise ValueError( u"> fkikManger.{} : 씬에서 {} 노드를 하나로 찾을 수 없습니다.".format(method_name, node) )
        self._validate_attr_connect_options(method_name, set_value_dict, cnt_source_list, cnt_destination_list)

        print_result = {
            "name": node,
            "node_type": cmds.nodeType(node_matches[0]),
            "set_attr": {},
            "sources": {},
            "destinations": {},
            "error": [],
        }
        compound_types = (
            "double2", "double3",
            "float2", "float3",
            "long2", "long3",
            "short2", "short3",
        )

        def record_error(error):
            message = u"> fkikManger.{} : 오류 내용 {}".format(method_name, error)
            print(message)
            print_result["error"].append(message)

        # 속성값을 먼저 설정해 연결 전의 초기값을 지정한다.
        for input_attr, attr_data in (set_value_dict or {}).items():
            try:
                if not isinstance(attr_data, dict):
                    raise TypeError(u"{} : dict 자료형이어야 합니다.".format(input_attr))
                if "value" not in attr_data:
                    raise ValueError(u"{} : value가 정의되지 않았습니다.".format(input_attr))

                set_value = attr_data["value"]
                set_type = attr_data.get("type")
                flags = {"type": set_type} if set_type else {}
                key_data = "{}.{}".format(node, input_attr)
                if set_type in compound_types:
                    cmds.setAttr(key_data, *set_value, **flags)
                else:
                    cmds.setAttr(key_data, set_value, **flags)
                print_result["set_attr"][key_data] = set_value
            except Exception as error:
                record_error(error)

        # 외부 출력은 전체 플러그로 받고, 이 노드의 입력에는 이름과 점을 붙인다.
        for source_item in cnt_source_list or []:
            try:
                if not isinstance(source_item, (list, tuple)) or not len(source_item) == 2:
                    raise ValueError( u"cnt_source_list: {}는 (외부 출력 플러그, 입력 속성) 쌍이어야 합니다.".format(source_item) )
                source_obj_attr, node_attr = source_item
                value_data = "{}.{}".format(node, node_attr)
                cmds.connectAttr(source_obj_attr, value_data, force=True)
                print_result["sources"].setdefault(source_obj_attr, []).append(value_data)
            except Exception as error:
                record_error(error)

        # 이 노드의 출력에는 이름과 점을 붙이고, 외부 입력은 전달받은 플러그를 쓴다.
        for destination_item in cnt_destination_list or []:
            try:
                if not isinstance(destination_item, (list, tuple)) or not len(destination_item) == 2:
                    raise ValueError( u"cnt_destination_list: {}는 (출력 속성, 외부 입력 플러그) 쌍이어야 합니다.".format(destination_item) )
                output_attr, destination = destination_item
                key_out_data = "{}.{}".format(node, output_attr)
                cmds.connectAttr(key_out_data, destination, force=True)
                print_result["destinations"].setdefault(key_out_data, []).append(destination)
            except Exception as error:
                record_error(error)

        return node, print_result

    def _create_node(self, names, node_type, method_name, set_value_dict=None,
                     cnt_source_list=None, cnt_destination_list=None):
        """Maya 노드를 만들고 속성값과 입출력 연결을 설정한다.

        Maya가 반환하는 실제 이름으로 속성과 연결을 설정한다. 요청한 이름이
        이미 있으면 Maya가 새로 붙인 이름이 반환된다.

        Args:
            names (str): Maya에 요청할 노드 이름.
            node_type (str): Maya 노드 타입. 예를 들어 "multiplyDivide" 또는 "setRange".
            method_name (str): 오류 메시지에 표시할 호출자 이름.
            set_value_dict (dict, optional): 속성 이름과 초기값 계획.
                예를 들어 {"input1X": {"value": 5}}.
            cnt_source_list (list, optional): (외부 출력 플러그, 새 노드의 입력 속성) 목록.
            cnt_destination_list (list, optional): (새 노드의 출력 속성, 외부 입력 플러그) 목록.

        Returns:
            tuple: 실제 노드 이름과 작업 결과. 결과 형식은
                self._set_attr_connect_node()와 같다. 개별 설정이나 연결
                오류는 결과의 "error"에 기록된다.

        Raises:
            ValueError: 요청한 이름이나 타입이 비었거나 Maya가 타입을 인식하지 못할 때.
            TypeError: 속성 설정 계획 또는 연결 계획의 자료형이 잘못됐을 때.
            RuntimeError: Maya에서 노드를 생성할 수 없을 때.

        Example:
            node, result = self._create_node(
                names="arm_weight_BC",
                node_type="blendColors",
                method_name="build_transform_blend",
                set_value_dict={
                    "color1R": {"value": 0}, "color1G": {"value": 1},
                    "color2R": {"value": 1}, "color2G": {"value": 0}
                },
                cnt_source_list=[("arm_fkik_SR.outValueX", "blender")],
                cnt_destination_list=[("outputR", "arm_fk_CTRL_GRP.visibility"),
                                      ("outputG", "arm_ik_CTRL_GRP.visibility")]
            )
            if result["error"]:
                raise RuntimeError(u"\\n".join(result["error"]))

        노드 생성만 필요하면 세 선택 인자를 생략하거나 None으로 전달한다.
        이름이 이미 존재하더라도 새 노드를 생성하는 명령이므로 기존 노드를
        재사용하려면 _set_attr_connect_node()를 사용한다.
        """
        for arg_name, arg_value in (("names", names), ("node_type", node_type)):
            if not isinstance(arg_value, self.string_type) or not arg_value.strip():
                raise ValueError( u"> fkikManger.{} : {}는 비어 있지 않은 문자열이어야 합니다.".format(method_name, arg_name) )

        # 계획 자료형이 잘못되면 씬에 노드를 추가하기 전에 중단한다.
        self._validate_attr_connect_options(
            method_name, set_value_dict, cnt_source_list, cnt_destination_list
        )
        node = cmds.createNode(node_type, name=names)
        actual_type = cmds.nodeType(node)
        # Maya가 등록되지 않은 타입 대신 만든 임시 노드를 지운다.
        if actual_type in ("unknown", "unknownDag", "unknownTransform") and not actual_type == node_type:
            cmds.delete(node)
            raise ValueError(u"> fkikManger.{} : {}는 등록된 Maya 노드 타입이 아닙니다.".format(method_name, node_type))

        return self._set_attr_connect_node(
            node,
            method_name,
            set_value_dict=set_value_dict,
            cnt_source_list=cnt_source_list,
            cnt_destination_list=cnt_destination_list,
        )

    def _validate_attr_connect_options(self, method_name, set_value_dict, cnt_source_list, cnt_destination_list):
        """노드의 속성 설정 및 입출력 연결 계획의 최상위 자료형을 검사한다.

        _create_node()는 Maya 노드를 생성하기 전에 호출하고,
        _set_attr_connect_node()도 씬을 편집하기 전에 호출한다.
        이 메서드는 계획의 컨테이너 타입만 검사한다. 개별 속성이나 연결 쌍의
        내용 검증은 실제 처리 메서드에서 수행한다.

        Args:
            method_name (str): 오류 메시지에 표시할 호출자 이름.
            set_value_dict (dict or None): 설정할 속성값의 딕셔너리.
            cnt_source_list (list or None): (외부 출력 플러그, 현재 노드 입력 속성) 목록.
            cnt_destination_list (list or None): (현재 노드 출력 속성, 외부 입력 플러그) 목록.

        Returns:
            None: 입력 자료형이 모두 허용되는 경우.

        Raises:
            TypeError: None이 아닌 입력을 지정된 컨테이너 타입으로 받지 않은 경우.

        Examples:
            self._validate_attr_connect_options(
                "build", {"color1G": {"value": 1}}, None,
                [("outputG", "arm_ik_CTRL_GRP.visibility")]
            )
            self._validate_attr_connect_options("build", None, None, None)
        """
        validation_data = (
            ("set_value_dict", set_value_dict, dict),
            ("cnt_source_list", cnt_source_list, list),
            ("cnt_destination_list", cnt_destination_list, list),
        )
        for arg_name, arg_value, arg_type in validation_data:
            if arg_value is not None and not isinstance(arg_value, arg_type):
                raise TypeError( u"> fkikManger.{} : {}는 {} 자료형이어야 합니다.".format(method_name, arg_name, arg_type.__name__) )

    def _set_custom_attr(self , item , attr_name, method_name  , min =0 , max = 10 ):
        """Maya 노드에 숫자 속성을 만들거나 기존 속성의 제한을 변경한다.

        새 속성은 키프레임을 줄 수 있는 ``double``로 생성한다. 기존 속성은
        최소·최대 제한만 변경한다. 이 메서드는 씬을 편집하고, 계획 저장은
        호출하는 쪽에서 별도로 수행한다. fkikManager에서는 build_switch_attr()가
        등록된 스위치 설정을 실제 속성으로 만들 때 이 메서드를 사용한다.

        Args:
            item (str): 속성을 소유할 기존 Maya 노드 이름.
            attr_name (str): 추가하거나 수정할 속성의 이름.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            min (int 또는 float 또는 None): 최소 제한. ``None``이면 제한을 제거한다.
            max (int 또는 float 또는 None): 최대 제한. ``None``이면 제한을 제거한다.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 대상이나 제한값이 잘못되었거나 최소값이 최대값보다 큰 경우.

        Examples:
            self._set_custom_attr("arm_CTRL", "fkik", "build_switch_attr", 0, 10)
            self._set_custom_attr("arm_CTRL", "offset", "build", None, None)

        첫 번째 예제는 0~10 범위의 double 속성을 만들거나 기존 제한을 갱신한다.
        두 번째 예제는 최소·최대 제한을 사용하지 않는 속성을 구성한다.
        """

        self._exist_object_raise(item , method_name)
        self._exist_object_raise( attr_name , method_name , False , True)

        if min is not None:
            self._float_raise(min, method_name)
        if max is not None:
            self._float_raise(max, method_name)


        if min is not None and max is not None:
            if min > max:
                raise ValueError( u"> fkikManger._set_custom_attr : min {} 이 max {} 보다 큽니다.".format(min, max) )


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
        """딕셔너리나 목록을 내부 항목까지 복사한다.

        예를 들어 switch_object_plan을 복사하면 내부의 blend_constraint도 함께 복사된다.
        복사본의 constraint 노드 이름을 수정해도 다른 joint의 계획은 그대로 유지된다.

        Args:
            data (object): 복사할 값. 일반적으로 작업계획의 기본 딕셔너리.

        Returns:
            object: 원본과 별도로 수정할 수 있는 깊은 복사본.

        Example:
            plan = self._copy_data(self.switch_object_plan)
            plan["blend_constraint"]["parentConstraint"] = True

            # 기본 계획의 parentConstraint 값은 False로 유지된다.
        """
        return copy.deepcopy(data)

    def _float_raise(self , value , method_name):
        """값이 길이나 범위에 사용할 수 있는 숫자인지 검사한다.

        정수와 실수를 허용한다. Python에서 True와 False는 숫자처럼 계산할 수
        있지만 이 검사는 두 값을 제외한다. ``0``은 유효한 숫자다.

        Args:
            value (object): 검사할 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 값이 int 또는 float가 아니거나 bool인 경우.

        Examples:
            self._float_raise(0, "define_switch_attr")
            self._float_raise(2.5, "define_switch_attr")
            self._float_raise(True, "define_switch_attr")  # ValueError
        """
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(u"> fkikManger.{} : value 는 int , float 만 입력됩니다.".format(method_name))

    def _bool_raise(self , names , method_name):
        """값이 True 또는 False인지 확인한다.

        ``1``, ``0``, ``'True'``는 각각 숫자나 문자열이므로 이 검사를 통과하지 않는다.

        Args:
            names (object): 검사할 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 값이 bool 타입이 아닌 경우.

        Examples:
            self._bool_raise(True, "define_transform_constraints")
            self._bool_raise(False, "define_transform_constraints")
            self._bool_raise(1, "define_transform_constraints")  # ValueError
        """

        if not isinstance(names , bool):
            raise ValueError(u"> fkikManger.{} : {} 입력은 True , False 만 가능합니다." .format(method_name , names))

    def _check_item(self, item , method_name , var_string , check_None = True , check_exist = True, check_str =True, run_print = True , run_raise = False):
        """입력값을 검사하고 발견한 첫 오류를 문자열로 돌려준다.

        None, 문자열 타입, Maya 객체 존재 여부 순서로 검사한다. 첫 오류에서
        메시지를 만들고, 다음 검사를 건너뛴다. 여러 항목의 오류를 모으려면
        ``run_print=False, run_raise=False``로 호출하면 된다.

        Args:
            item (object): 검사할 Maya 노드 이름, 플러그 또는 일반 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            var_string (str): 검사할 항목의 이름. 예를 들어 ``'switch_control.object'``.
            check_None (bool): True이면 ``None``을 오류로 처리한다.
            check_exist (bool): True이면 Maya의 ``objExists()``로 존재 여부를 확인한다.
                존재 검사를 켜면 입력값이 문자열인지도 먼저 확인한다.
            check_str (bool): True이면 입력값이 문자열인지 검사한다.
            run_print (bool): True이면 오류 메시지를 출력한다. 예외 옵션이 우선한다.
            run_raise (bool): True이면 오류가 생길 때 ValueError를 발생시킨다.

        Returns:
            str: 검사에 실패하면 첫 오류 메시지. 모두 통과하면 빈 문자열 ``''``.

        Raises:
            ValueError: 검사에 실패했고 ``run_raise``가 True인 경우.

        Examples:
            # 이미 존재해야 하는 대상 검증. 오류 문자열만 반환한다.
            message = self._check_item(
                "arm_CTRL", "check_switch_plan", "object",
                run_print=False, run_raise=False
            )

            # 추후 생성할 노드 이름 검증. 잘못된 입력은 예외를 낸다.
            self._check_item(
                "arm_fkik_SR", "define_switch_range_node", "node_name",
                check_exist=False, run_raise=True
            )

            # None을 검사하여 오류 메시지를 얻는다.
            message = self._check_item(
                None, "check_switch_plan", "object", run_print=False
            )

        check_None=False이어도 문자열 또는 존재 검사가 활성화되어 있으면
        None은 해당 검사에서 실패한다. 문자열 검사는 타입만 확인하므로
        빈 문자열이나 공백에 대한 검사는 필요한 호출부에서 수행한다.
        """
        print_string = ""

        if check_None and item is None:
            print_string = u"> fkikManger.{} : {}이 None입니다.".format(method_name, var_string , item)
        elif (check_str or check_exist) and not isinstance(item, self.string_type):
            print_string = u"> fkikManger.{} : {}는 문자열이어야 합니다.".format(method_name, var_string , item)
        elif check_exist and not cmds.objExists(item):
            print_string = u"> fkikManger.{} : {}는 존재하지 않습니다.".format(method_name,var_string , item)


        if print_string:
            if run_raise:
                raise ValueError(print_string)
            if run_print:
                print(print_string)


        return print_string

    def _exist_object_raise(self , item,  method_name , check_exist = True , check_str = True):
        """문자열인지 또는 Maya 씬에 존재하는지 검사하고 실패 시 예외를 낸다.

        미래에 만들 노드 이름을 받는 메서드는 ``check_exist=False``로 호출한다.
        기존 컨트롤이나 플러그를 받아야 할 때에는 존재 검사도 사용한다.

        Args:
            item (object): 검사할 이름. 플러그 예시는 ``'arm_CTRL.scaleX'``.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            check_exist (bool): True이면 Maya 씬에서 해당 이름을 찾는다.
            check_str (bool): True이면 입력값이 문자열인지 확인한다.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 켜져 있는 검사 조건을 만족하지 못한 경우.

        Examples:
            self._exist_object_raise("arm_CTRL", "build_switch_attr")
            self._exist_object_raise("fkik", "build_switch_attr", False, True)

        두 번째 예제의 "fkik"은 생성 예정 속성명이며 문자열 타입만 검사한다.
        """

        if check_str:
            if not isinstance(item, self.string_type):
                raise ValueError(u"> fkikManger.{} : {} 는 문자열 이어야합니다."  .format(method_name,item))
        if check_exist:
            if not cmds.objExists(item ):
                raise ValueError(u"> fkikManger.{} : {} 는 존재하지않습니다." .format(method_name,item))

    def is_dag(self , node_name):
        """Maya 노드가 부모·자식 계층에 속할 수 있는 타입인지 확인한다.

        DAG는 Maya에서 transform, joint, shape처럼 계층을 이루는 노드를 뜻한다.
        화면에서 숨겨진 노드도 계층에 속할 수 있다. 이름이 존재하지 않으면
        경고를 출력한다.

        Args:
            node_name (str): 검사할 Maya 노드 이름.

        Returns:
            bool: 노드 타입에 ``dagNode``가 포함되어 있으면 True.

        Examples:
            manager.is_dag("arm_result_JNT")  # 존재하는 joint이면 True
            manager.is_dag("arm_CTRL")       # 존재하는 transform이면 True
            manager.is_dag("arm_weight_BC")  # blendColors이면 False
        """
        if not cmds.objExists(node_name):
            print("Warning: '{}' 오브젝트가 존재하지 않습니다.".format(node_name))
            return False

        inherited_types = cmds.nodeType(node_name, inherited=True)

        return "dagNode" in inherited_types


class followManager():
    def __init__(self):
        pass



class chainConnectManager():
    """서로 다른 체인의 소스 오브젝트와 최종 연결 대상을 매핑하고 연결한다.

    FK/IK, Bend 등 조인트 개수가 서로 다른 리깅 체인의 결과를 하나의 Detail
    대상에 전달하기 위한 연결 관리자이다. 사용자 정의 키를 통해 소스 체인을
    구분하며, 각 대상에 필요한 소스만 등록할 수 있다. 현재 구현은 매핑 정보
    표시와 Scale 변화량 합산 연결을 지원한다.

    Example:
        # 1. 연결 대상 등록
        manager = chainConnectManager()
        details = ["detail_shoulder1", "detail_shoulder2", "detail_wrist"]

        for destination in details:
            manager.define_part(destination)

        # 2. 대상별 소스 매핑
        manager.add_part_key(details[0], "fkik", "fkik_shoulder")
        manager.add_part_key(details[0], "bend", "bend_shoulder1")
        manager.add_part_key(details[1], "fkik", None)
        manager.add_part_key(details[1], "bend", "bend_shoulder2")
        manager.add_part_key(details[2], "fkik", "fkik_wrist")
        manager.add_part_key(details[2], "bend", None)

        # 3. 대상별 Scale 합산 노드 등록
        for destination in details:
            manager.define_multi_scale(destination, destination + "_scale_PMA")

        # 4. 작업계획 출력 및 Scale 연결 생성
        manager.check_plan()
        manager.build_plusMinusAverage_scale()

    예제의 소스와 대상 오브젝트는 씬에 미리 존재해야 한다. 체인 이름은
    사용자가 자유롭게 지정하며 destination_object와 scale_node는 예약 키이다.
    Scale 값은 기본값 1을 기준으로 변화량을 합산하므로 중립 Scale이 유지된다.
    """
    def __init__(self):
        """체인 간 연결 정보를 저장할 기본 작업계획을 초기화한다.

        Attributes:
            connect_plans (dict): 연결할 대상 오브젝트 이름을 키로 사용하는 작업계획.
                각 값에는 대상 이름, Scale 노드 이름, 사용자 정의 소스 키가 들어간다.
            section_part (dict): 새로운 연결 대상을 등록할 때 복사하는 기본 데이터.
                destination_object와 scale_node는 내부에서 사용하는 예약 키이다.
            same_key_sets (set): add_part_key()로 등록된 사용자 정의 소스 키의 집합.
                Scale 빌드 시 각 대상에서 어떤 키의 값을 소스로 읽을지 결정한다.

        Example:
            manager = chainConnectManager()
            print(manager.connect_plans)  # {}
        """
        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str

        self.connect_plans = {}
        self.section_part ={
            "destination_object" : None,
            "scale_node" : None,
            "matrix_plan" : {
                "multMatrix_node" : None,
                "decomposeMatrix_node" : None,
                "source_matrix_type" : None,
                "source_keys" : None,  #12.23 검증 후 수정
                "extra_matrix" : [],
                "translate" : False,
                "rotate" : False,
                "scale" : False,

            }
        }
        self.matrix_types = (
            "matrix",
            "inverseMatrix",
            "parentInverseMatrix",
            "parentMatrix",
            "worldInverseMatrix",
            "worldMatrix"
            )
        self.same_key_sets = set()
        self.source_key_order = []  #12.23 검증 후 수정

    def define_part(self ,destination_object):
        """소스 체인들의 결과를 전달받을 오브젝트를 연결 대상으로 등록한다.

        destination_object를 connect_plans의 키로 사용하고 section_part를
        깊은 복사하여 대상별 독립적인 작업계획을 생성한다. 동일한 대상을
        다시 등록하면 기존 계획을 유지한다.

        Args:
            destination_object (str): 씬에 존재하는 최종 연결 대상 오브젝트 이름.
                이름이 중복되는 DAG 노드는 전체 경로 사용을 권장한다.

        Returns:
            None: 결과는 connect_plans에 저장된다.

        Raises:
            ValueError: 대상 이름이 None 또는 문자열이 아니거나 씬에 존재하지 않는 경우.

        Example:
            manager.define_part("detail_shoulder1")

            # connect_plans["detail_shoulder1"]
            # {
            #     "destination_object": "detail_shoulder1",
            #     "scale_node": None
            # }

        이후 add_part_key()로 소스 체인의 이름과 대응 오브젝트를 등록한다.
        """
        method_name = "define_part"

        self._check_item(
            item= destination_object,
            method_name= method_name,
            var_string= "destination_object",
            check_exist=True,
            check_str= True,
            check_None= True,
            run_print= True,
            run_raise= True
        )

        if destination_object in self.connect_plans:
            return

        data = self._copy_data(self.section_part)
        data["destination_object" ] = destination_object
        self.connect_plans.update({destination_object :data })

    def add_part_key(self , destination_object , key_name , value_name = None):
        """등록된 연결 대상에 사용자 정의 소스 키와 대응 오브젝트를 지정한다.

        fkik, bend, twist 등 원하는 이름을 key_name으로 사용할 수 있다.
        키를 미리 클래스 내부에 정의할 필요가 없다. 값은 씬의 소스 오브젝트
        이름 또는 None으로 저장한다. None은 해당 위치에 소스가 없다는 의미다.
        같은 대상에 같은 키를 다시 등록하면 그 키의 값만 갱신된다.
        사용한 키 이름은 same_key_sets에도 추가된다.

        Args:
            destination_object (str): define_part()으로 등록한 연결 대상.
            key_name (str): 연결 소스의 역할을 나타내는 사용자 정의 이름.
                비어 있거나 기본 키(destination_object, scale_node)와 같을 수 없다.
            value_name (str or None): 대응되는 실제 Maya 소스 오브젝트 이름.
                None이면 해당 소스를 사용하지 않는다. 기본값은 None.

        Returns:
            None: connect_plans[destination_object]에 키와 값을 기록한다.

        Raises:
            ValueError: 대상이 등록되지 않았거나 키 이름이 유효하지 않은 경우,
                또는 None이 아닌 소스 이름이 문자열이 아니거나 씬에 존재하지 않는 경우.

        Examples:
            manager.add_part_key("detail_shoulder1", "fkik", "fkik_shoulder")
            manager.add_part_key("detail_shoulder1", "bend", "bend_shoulder1")

            # 중간 Detail 조인트는 Bend 소스만 사용할 수 있다.
            manager.add_part_key("detail_shoulder2", "fkik", None)
            manager.add_part_key("detail_shoulder2", "bend", "bend_shoulder2")

            # 이전에 등록한 소스의 값을 None으로 바꿀 수도 있다.
            manager.add_part_key("detail_shoulder1", "bend", None)
        """
        method_name = "add_part_key"
        self._check_key_dict(destination_object , self.connect_plans ,  method_name , True)
        self._check_item(
            item= key_name,
            method_name=  method_name,
            var_string= "key_name",
            check_exist=False,
            check_str= True,
            check_None= True,
            run_print= True,
            run_raise= True
        )

        #12.23 검증 후 수정
        if not key_name.strip():
            raise ValueError(u"> chainConnectManager.{} : key_name이 비어 있습니다.".format(method_name))
        if key_name in self.section_part:
            raise ValueError(u"> chainConnectManager.{} : {}는 기본 키이므로 변경할 수 없습니다.".format(method_name, key_name))

        if value_name is not None:
            self._check_item(
                item= value_name,
                method_name=  method_name,
                var_string= "value_name",  #12.23 검증 후 수정
                check_exist=True,
                check_str= True,
                check_None= True,
                run_print= True,
                run_raise= True
            )

        self.connect_plans[destination_object].update(
            {key_name : value_name}
        )
        self.same_key_sets.add(key_name)
        #12.23 검증 후 수정
        if key_name not in self.source_key_order:
            self.source_key_order.append(key_name)

    def define_multi_scale(self ,destination_object , node_name ):
        """연결 대상의 Scale 변화량을 합산할 plusMinusAverage 노드 이름을 등록한다.

        실제 노드 생성 및 입력 연결은 build_plusMinusAverage_scale()에서 수행한다.
        대상별로 별도의 Scale 노드 이름을 사용한다. 동일한 대상에 다시 호출하면
        노드 이름 설정을 갱신한다.
        해당 대상의 Matrix Scale 연결이 활성화되어 있으면 등록할 수 없다.

        Args:
            destination_object (str): define_part()으로 등록한 연결 대상.
            node_name (str): 생성하거나 재사용할 plusMinusAverage 노드 이름.
                아직 Maya 씬에 존재하지 않는 이름도 지정할 수 있다.

        Returns:
            None: 해당 대상의 scale_node 값을 저장한다.

        Raises:
            ValueError: 대상이 등록되지 않았거나 노드명이 문자열이 아니거나 비어 있는 경우,
                다른 작업계획과 노드명이 중복되거나 Matrix Scale 연결이 활성화된 경우.

        Example:
            manager.define_multi_scale("detail_shoulder1", "detail_shoulder1_scale_PMA")
            manager.build_plusMinusAverage_scale()
        """
        method_name = "define_multi_scale"  #12.23 검증 후 수정
        self._check_key_dict(destination_object , self.connect_plans ,  method_name , True)
        self._check_item(
            item= node_name,
            method_name=  method_name,
            var_string= "node_name",  #12.23 검증 후 수정
            check_exist=False,
            check_str= True,
            check_None= True,
            run_print= True,
            run_raise= True
        )
        #12.23 검증 후 수정
        if not node_name.strip():
            raise ValueError(u"> chainConnectManager.{} : node_name이 비어 있습니다.".format(method_name))
        #12.23 검증 후 수정
        if self.connect_plans[destination_object]["matrix_plan"].get("scale"):
            raise ValueError(u"> chainConnectManager.{} : {}의 Matrix Scale 연결과 충돌합니다.".format(method_name, destination_object))
        for target, data in self.connect_plans.items():
            if target != destination_object and data.get("scale_node") == node_name:
                raise ValueError(u"> chainConnectManager.{} : {}는 {}의 Scale 노드로 이미 사용 중입니다.".format(method_name, node_name, target))
            if node_name in (data["matrix_plan"].get("multMatrix_node"), data["matrix_plan"].get("decomposeMatrix_node")):  #12.23 검증 후 수정
                raise ValueError(u"> chainConnectManager.{} : {}는 {}의 Matrix 노드로 이미 사용 중입니다.".format(method_name, node_name, target))

        self.connect_plans[destination_object].update(
                {"scale_node" : node_name}
                )

    def define_matrix_node_plan(self, destination_object , multMatrix_name , decomposeMatrix_node ):
        """대상 오브젝트의 Matrix 계산에 사용할 두 노드의 이름을 등록한다.

        Args:
            destination_object (str): define_part()으로 등록한 연결 대상.
            multMatrix_name (str): 소스 행렬을 곱할 multMatrix 노드 이름.
            decomposeMatrix_node (str): 곱한 행렬을 TRS로 분해할 노드 이름.

        Returns:
            None: 두 노드 이름을 대상의 matrix_plan에 저장한다.

        Raises:
            ValueError: 대상이 등록되지 않았거나 노드 이름이 유효하지 않은 경우,
                두 노드의 이름이 같거나 다른 연결 계획과 노드명이 중복되는 경우.

        Example:
            manager.define_matrix_node_plan("detail_CTRL", "detail_MM", "detail_DM")

        노드는 build_multMatrix()에서 생성하거나 재사용한다.
        """
        method_name = "define_matrix_node_plan"  #12.23 검증 후 수정
        self._check_key_dict(destination_object , self.connect_plans ,  method_name , True)
        self._check_item(
            item=  multMatrix_name,
            method_name=  method_name,
            var_string= "multMatrix_name", 
            check_exist=False,
            check_str= True,
            check_None= True,
            run_print= True,
            run_raise= True
        )
        self._check_item(
            item=  decomposeMatrix_node,
            method_name=  method_name,
            var_string= "decomposeMatrix_node", 
            check_exist=False,
            check_str= True,
            check_None= True,
            run_print= True,
            run_raise= True
        )
        #12.23 검증 후 수정
        if not multMatrix_name.strip() or not decomposeMatrix_node.strip():
            raise ValueError(u"> chainConnectManager.{} : Matrix 노드 이름이 비어 있습니다.".format(method_name))
        #12.23 검증 후 수정
        if multMatrix_name == decomposeMatrix_node:
            raise ValueError(u"> chainConnectManager.{} : multMatrix와 decomposeMatrix의 이름은 서로 달라야 합니다.".format(method_name))
        for target, data in self.connect_plans.items():
            for node_name in (multMatrix_name, decomposeMatrix_node):
                if data.get("scale_node") == node_name:
                    raise ValueError(u"> chainConnectManager.{} : {}는 {}의 Scale 노드로 이미 사용 중입니다.".format(method_name, node_name, target))
                if target != destination_object and node_name in (data["matrix_plan"].get("multMatrix_node"), data["matrix_plan"].get("decomposeMatrix_node")):
                    raise ValueError(u"> chainConnectManager.{} : {}는 {}의 Matrix 노드로 이미 사용 중입니다.".format(method_name, node_name, target))
        self.connect_plans[destination_object]["matrix_plan"]["multMatrix_node"] = multMatrix_name
        self.connect_plans[destination_object]["matrix_plan"]["decomposeMatrix_node"] = decomposeMatrix_node

    def define_matrix_setting(self ,destination_object , matrix_type , set_translate = True , set_rotate = True , set_scale = True , source_keys = None ):  #12.23 검증 후 수정
        """행렬 계산에 사용할 소스 속성과 연결할 TRS 채널을 등록한다.

        모든 소스에 동일한 matrix_type을 사용한다. source_keys의 순서대로
        소스 행렬을 곱하며, None이면 add_part_key()에서 키를 최초 등록한
        순서를 사용한다. 설정은 대상의 matrix_plan에 저장된다.

        Args:
            destination_object (str): define_part()으로 등록한 대상.
            matrix_type (str): matrix, inverseMatrix, parentMatrix,
                parentInverseMatrix, worldMatrix, worldInverseMatrix 중 하나.
            set_translate (bool): decomposeMatrix.outputTranslate 연결 여부.
            set_rotate (bool): decomposeMatrix.outputRotate 연결 여부.
            set_scale (bool): decomposeMatrix.outputScale 연결 여부.
                plusMinusAverage Scale을 등록한 대상은 False로 설정해야 한다.
            source_keys (list or tuple or None): 곱셈에 사용할 등록된 소스 키의
                순서 있는 목록. 기본값 None이면 키 최초 등록 순서를 사용한다.

        Returns:
            None: Matrix 설정을 작업계획에 저장한다.

        Raises:
            ValueError: 대상이 미등록 상태이거나 Matrix 종류, bool 설정 또는
                source_keys가 유효하지 않은 경우, Scale 연결 계획이 충돌하는 경우.

        Example:
            manager.define_matrix_setting(
                "detail_CTRL", "matrix",
                set_translate=True, set_rotate=True, set_scale=False,
                source_keys=["fkik", "bend"]
            )

            # matrixIn[0]에는 fkik, matrixIn[1]에는 bend의 행렬을 연결한다.
        """
        method_name = "define_matrix_setting"
        self._check_key_dict(destination_object , self.connect_plans ,  method_name , True)
        for task_name, task in [("set_translate",set_translate) , ("set_rotate",set_rotate) , ("set_scale",set_scale)]: 
            self._bool_raise(
                task , method_name
            )
        if not isinstance(matrix_type , self.string_type):
            raise ValueError(u">  chainConnectManager.{} : matrix_type 는 문자열만 입력 가능합니다.".format(method_name))
        if not matrix_type in self.matrix_types :
            raise ValueError(u"> chainConnectManager.{} : matrix_type 는 {} 중 하나이어야합니다." .format(method_name , self.matrix_types))
        #12.23 검증 후 수정
        if set_scale and self.connect_plans[destination_object].get("scale_node"):
            raise ValueError(u"> chainConnectManager.{} : {}의 plusMinusAverage Scale 연결과 충돌합니다.".format(method_name, destination_object))
        
        '''
        self.connect_plans[destination_object]["translate"] = set_translate 
        self.connect_plans[destination_object]["rotate"] = set_rotate 
        self.connect_plans[destination_object]["scale"] = set_scale
        self.connect_plans[destination_object]["source_matrix_type"] = matrix_type
        '''
        #12.23 검증 후 수정
        if source_keys is not None:
            if not isinstance(source_keys, (list, tuple)):
                raise ValueError(u"> chainConnectManager.{} : source_keys는 list 또는 tuple이어야 합니다.".format(method_name))
            for source_key in source_keys:
                if not isinstance(source_key, self.string_type) or source_key not in self.same_key_sets:
                    raise ValueError(u"> chainConnectManager.{} : {!r}는 등록된 소스 키가 아닙니다.".format(method_name, source_key))
            source_keys = list(source_keys)

        self.connect_plans[destination_object]["matrix_plan"].update({
            "translate": set_translate,
            "rotate": set_rotate,
            "scale": set_scale,
            "source_matrix_type": matrix_type,
            "source_keys": source_keys
        })

    def define_extra_matrix(self, destination_object, index, value=None, source=None):
        """Matrix 곱셈 순서에 삽입할 고정 행렬 또는 소스 플러그를 등록한다.

        Args:
            destination_object (str): define_part()으로 등록한 연결 대상.
            index (int): 최종 matrixIn 배열에서 추가 행렬이 들어갈 위치.
                0부터 시작하며 음수는 허용하지 않는다.
            value (list or tuple or om.MMatrix or None): 고정된 4x4 행렬.
                16개의 숫자로 구성된 값이나 MMatrix를 전달한다.
                초기 역행렬처럼 등록 시점의 행렬을 상수로 저장할 때 사용한다.
            source (str or None): 실시간 행렬을 공급할 Maya 플러그.
                예를 들어 "subs2.inverseMatrix" 또는 "offset.worldMatrix[0]".

        Returns:
            None: 대상의 matrix_plan["extra_matrix"]에 계획을 저장한다.

        Raises:
            ValueError: 대상이 등록되지 않았거나 index가 유효하지 않은 경우,
                value와 source를 동시에 지정하거나 모두 생략한 경우,
                행렬값 또는 Matrix 플러그가 유효하지 않은 경우.

        Examples:
            initial_inverse = om.MMatrix(cmds.getAttr("subs2.matrix")).inverse()
            manager.define_extra_matrix("detail2", 1, value=initial_inverse)
            manager.define_extra_matrix(
                "detail2", 3, source="offset.parentInverseMatrix[0]"
            )

        같은 index를 다시 등록하면 기존 항목을 교체한다. 등록 단계에서는
        씬을 변경하지 않는다. 최종 입력 개수와 인덱스의 관계는 빌드 단계에서
        확인해야 한다.
        """
        method_name = "define_extra_matrix"
        self._check_key_dict(destination_object, self.connect_plans, method_name, True)

        if isinstance(index, bool) or not isinstance(index, int) or index < 0:
            raise ValueError(u"> chainConnectManager.{} : index는 0 이상의 정수여야 합니다.".format(method_name))

        if (value is None) == (source is None):
            raise ValueError(u"> chainConnectManager.{} : value 또는 source 중 하나만 입력해야 합니다.".format(method_name))

        data = {"index": index}

        if value is not None:
            if isinstance(value, om.MMatrix):
                value = list(value)
            if not isinstance(value, (list, tuple)) or len(value) != 16:
                raise ValueError(u"> chainConnectManager.{} : value는 16개의 숫자로 구성된 Matrix여야 합니다.".format(method_name))
            for element in value:
                self._float_raise(element, method_name)
            data["value"] = list(value)

        if source is not None:
            self._check_item(
                item=source,
                method_name=method_name,
                var_string="source",
                check_exist=True,
                check_str=True,
                run_raise=True
            )
            if "." not in source or cmds.getAttr(source, type=True) not in ("matrix", "fltMatrix"):
                raise ValueError(u"> chainConnectManager.{} : {}는 Matrix 플러그여야 합니다.".format(method_name, source))
            data["source"] = source

        extra_matrix = self.connect_plans[destination_object]["matrix_plan"]["extra_matrix"]
        for i, matrix_data in enumerate(extra_matrix):
            if matrix_data.get("index") == index:
                extra_matrix[i] = data
                return

        extra_matrix.append(data)




    def check_plan(self , run_print = True):
        """현재 등록된 연결 계획을 정렬된 문자열 표로 구성한다.

        destination_object를 첫 번째 열로 사용한다. 각 대상의 딕셔너리에 있는
        나머지 키를 자동으로 수집하므로 사용자가 추가한 체인 이름도 표에 나타난다.
        없는 키 또는 None 값은 "None"으로 표시한다. 열별 최대 문자열 길이를
        구하고 ljust()로 정렬한다.

        Args:
            run_print (bool): True이면 결과 표를 출력한다. 기본값은 True.
                False이면 출력 없이 문자열만 반환한다.

        Returns:
            str: 제목, 구분선, 각 연결 대상의 데이터 행을 포함한 문자열.

        Examples:
            manager.check_plan()
            table = manager.check_plan(run_print=False)

            destination_object | scale_node          | fkik          | bend
            -------------------+---------------------+---------------+---------------
            detail_shoulder1   | shoulder1_scale_PMA | fkik_shoulder | bend_shoulder1
            detail_shoulder2   | shoulder2_scale_PMA | None          | bend_shoulder2

        이 메서드는 등록된 계획을 표시한다. 실제 Maya 연결의 유효성이나
        충돌 여부를 검사하지는 않는다.
        """
        method_name = "check_plan"

        

        columns = ["destination_object"] #열 방향 ↓
        rows = [] #행 방향 →
        widths = [] # 글자길이 계산

        #columns
        for data in self.connect_plans.values():
            for key in data:
                if key not in columns:
                    columns.append(key)

        #row
        for data in self.connect_plans.values():
            row = [str(data.get(key)) for key in columns]
            rows.append(row)
        
        for i, column in enumerate(columns):
            width = max([len(column)] + [len(row[i]) for row in rows])
            widths.append(width)
        #[("fkik", 8), ("bend", 9)]
        
        lines = [
                " | ".join(column.ljust(width) for column, width in zip(columns, widths)),
                "-+-".join("-" * width for width in widths)
            ]
        
        for row in rows:
            lines.append(
                " | ".join(value.ljust(width) for value, width in zip(row, widths))
            )
        result = "\n".join(lines)

        if run_print:
            print(result)

        return result

    def build_multMatrix(self):
        """소스 행렬을 multMatrix로 곱하고 분해한 TRS를 대상에 연결한다.

        define_matrix_node_plan()과 define_matrix_setting()에서 등록한
        matrix_plan을 사용한다. 지정한 순서대로 소스의 matrix_type 속성을
        matrixIn 배열에 연결하고 matrixSum을 decomposeMatrix에 전달한다.
        translate, rotate, scale 중 True로 지정한 채널을 대상에 연결한다.

        define_extra_matrix()로 등록한 추가 행렬은 index 순으로 정렬한 뒤
        기본 소스 목록의 해당 위치에 삽입한다. source 항목은 실시간 연결로,
        value 항목은 고정 행렬값으로 처리한다. 추가 행렬 뒤에 있는 소스는
        뒤쪽 인덱스로 이동하며 최종 목록의 순서대로 matrixIn을 설정한다.

        기존 노드는 재사용하며 이전 Matrix 입력 배열을 정리한다. Matrix
        계획이 없는 대상과 None 소스는 건너뛴다. 등록된 소스가 씬에 없으면
        오류를 발생시킨다. 대상의 rotateOrder를 inputRotateOrder에 연결한다.
        Maya가 다른 이름으로 노드를 생성하면 실제 이름을 계획에 저장한다.

        Returns:
            None: Maya 씬 및 대상별 matrix_plan에 작업 결과를 반영한다.

        Raises:
            ValueError: Matrix 계획이 불완전하거나 등록된 소스 또는 플러그가 없을 때.
                추가 행렬의 삽입 위치가 현재 입력 목록 범위를 벗어날 때.
            RuntimeError: Maya 노드 생성, 연결 해제 또는 연결 작업에 실패할 때.

        Example:
            manager.define_part("detail_CTRL")
            manager.add_part_key("detail_CTRL", "fkik", "fkik_JNT")
            manager.add_part_key("detail_CTRL", "bend", "bend_JNT")
            manager.define_matrix_node_plan("detail_CTRL", "detail_MM", "detail_DM")
            manager.define_matrix_setting("detail_CTRL", "matrix", set_scale=False,
                                          source_keys=["fkik", "bend"])
            initial_inverse = om.MMatrix(cmds.getAttr("bend_JNT.matrix")).inverse()
            manager.define_extra_matrix("detail_CTRL", 2, value=initial_inverse)
            manager.build_multMatrix()

            # matrixIn[0]: fkik_JNT.matrix
            # matrixIn[1]: bend_JNT.matrix
            # matrixIn[2]: bend_JNT의 등록 시점 역행렬(고정값)

            # 실시간 Matrix 플러그도 추가할 수 있다.
            manager.define_extra_matrix("detail_CTRL", 3, source="offset.matrix")
            manager.build_multMatrix()

        지정한 행렬을 그대로 사용한다. 좌표계에 필요한 보정 행렬 및
        연결 순서는 사용자가 작업계획에서 결정한다.
        """
        method_name = "build_multMatrix" 

        main_data = self.connect_plans
        same_keys = self.source_key_order  #12.23 검증 후 수정
        transform_attr_task = ("translate" , "rotate" , "scale")
        cnt_destiontion_decompose_task = [
            ("outputTranslate" , "translate" ),
            ("outputRotate" , "rotate"),
            ("outputScale" , "scale")
        ]
        for key , data in main_data.items():
            destination = data.get("destination_object")  #12.23 검증 후 수정
            exist_destination = cmds.objExists(destination)
            exist_attr = exist_destination and all(cmds.attributeQuery(attr , node = destination , ex = True) for attr in transform_attr_task)
            exist_multi_matrix = data["matrix_plan"].get("multMatrix_node" )
            exist_decomposeMatrix = data["matrix_plan"].get("decomposeMatrix_node")


            if not all((exist_destination , exist_attr)):
                continue

            matrix_type = data["matrix_plan"].get("source_matrix_type" )
            #12.23 검증 후 수정
            if not any((exist_multi_matrix, exist_decomposeMatrix, matrix_type)):
                continue
            if not all((exist_multi_matrix, exist_decomposeMatrix, matrix_type)):
                raise ValueError(u"> chainConnectManager.{} : {}의 Matrix 작업계획이 완성되지 않았습니다.".format(method_name, key))

            source_keys = data["matrix_plan"].get("source_keys")
            if source_keys is None:
                source_keys = same_keys
            #12.23 검증 후 수정
            get_values_items = [ data.get(key, None) for key in source_keys if data.get(key) is not None ]
            for item in get_values_items:
                if not cmds.objExists(item):
                    raise ValueError(u"> chainConnectManager.{} : {}의 소스 {}가 씬에 존재하지 않습니다.".format(method_name, destination, item))
        
            
            '''
            cnt_source_mult_matrix = [ ("{}.{}" .format(item , matrix_type) ,"matrixIn[{}]".format(i) )  for  i , item in enumerate(get_values_items) if not item is None]
            '''
            #12.23 검증 후 수정
            matrix_items = [{"source": "{}.{}".format(item, matrix_type)} for item in get_values_items]
            extra_matrix = data["matrix_plan"].get("extra_matrix", [])

            for matrix_data in sorted(extra_matrix, key=lambda x: x["index"]):
                index = matrix_data["index"]
                if index > len(matrix_items):
                    raise ValueError(u"> chainConnectManager.{} : {}의 Matrix 추가 인덱스 {}가 범위를 벗어났습니다.".format(method_name, destination, index))
                matrix_items.insert(index, matrix_data)

            cnt_source_mult_matrix = []
            set_value_data = {}
            for i, matrix_data in enumerate(matrix_items):
                attr = "matrixIn[{}]".format(i)
                if "source" in matrix_data:
                    cnt_source_mult_matrix.append((matrix_data["source"], attr))
                elif "value" in matrix_data:
                    set_value_data[attr] = {
                        "value": matrix_data["value"],
                        "type": "matrix"
                    }
            #12.23 검증 후 수정
            for source_plug, input_attr in cnt_source_mult_matrix:
                if not cmds.objExists(source_plug):
                    raise ValueError(u"> chainConnectManager.{} : {}는 존재하지 않습니다.".format(method_name, source_plug))
            cnt_destination_decompose_data = []
            for  destination_attr , source_attr in cnt_destiontion_decompose_task:
                if data["matrix_plan"].get(source_attr) == True:  #12.23 검증 후 수정
                    cnt_destination_decompose_data.append(
                        (destination_attr , "{}.{}".format(destination , source_attr) )  #12.23 검증 후 수정
                    )
            

            
            if cmds.objExists(exist_multi_matrix) and cmds.objectType(data["matrix_plan"].get("multMatrix_node" )) == "multMatrix":  #12.23 검증 후 수정
                indices = cmds.getAttr(exist_multi_matrix + ".matrixIn", multiIndices=True) or []
                old_source_attr = [(None , "matrixIn[{}]" .format(num)) for num in indices ] if indices else []

                break_result = self._break_connect_node(  #12.23 검증 후 수정
                    node = exist_multi_matrix,
                    method_name=method_name,
                    brk_sources_list= old_source_attr
                )
                if break_result["error"]:
                    raise RuntimeError(u"\n".join(break_result["error"]))
                #12.23 검증 후 수정: 연결 해제 후 남은 배열 요소도 제거한다.
                indices = cmds.getAttr(exist_multi_matrix + ".matrixIn", multiIndices=True) or []
                for num in indices:
                    cmds.removeMultiInstance("{}.matrixIn[{}]".format(exist_multi_matrix, num), b=True)

                exist_multi_matrix, result = self._set_attr_connect_node(  #12.23 검증 후 수정
                    node = exist_multi_matrix,
                    method_name= method_name,
                    set_value_dict= set_value_data,  #12.23 검증 후 수정
                    cnt_source_list= cnt_source_mult_matrix
                )

            else:
                exist_multi_matrix , result = self._create_node(  #12.23 검증 후 수정
                    names = exist_multi_matrix,
                    node_type="multMatrix",
                    set_value_dict= set_value_data,  #12.23 검증 후 수정
                    cnt_source_list= cnt_source_mult_matrix,
                    method_name= method_name
                )

            #12.23 검증 후 수정
            data["matrix_plan"]["multMatrix_node"] = exist_multi_matrix
            if result["error"]:
                raise RuntimeError(u"\n".join(result["error"]))
            cnt_source_decompose_matrix= [
                (exist_multi_matrix + ".matrixSum" ,"inputMatrix" ),
                (destination + ".rotateOrder", "inputRotateOrder")  #12.23 검증 후 수정
            ]

            if cmds.objExists(exist_decomposeMatrix) and cmds.objectType(data["matrix_plan"].get("decomposeMatrix_node")) == "decomposeMatrix":  #12.23 검증 후 수정
                break_result = self._break_connect_node(  #12.23 검증 후 수정
                    node =  exist_decomposeMatrix,
                    method_name= method_name,
                    brk_sources_list= [
                        (None , "inputMatrix")
                    ]
                )
                if break_result["error"]:
                    raise RuntimeError(u"\n".join(break_result["error"]))

                #12.23 검증 후 수정: 비활성화한 채널의 기존 연결을 해제한다.
                for destination_attr, source_attr in cnt_destiontion_decompose_task:
                    if not data["matrix_plan"].get(source_attr):
                        source_plug = "{}.{}".format(exist_decomposeMatrix, destination_attr)
                        destination_plug = "{}.{}".format(destination, source_attr)
                        if cmds.isConnected(source_plug, destination_plug):
                            cmds.disconnectAttr(source_plug, destination_plug)

                exist_decomposeMatrix, result = self._set_attr_connect_node(  #12.23 검증 후 수정
                    node =exist_decomposeMatrix,
                    method_name= method_name,
                    set_value_dict= None,
                    cnt_source_list= cnt_source_decompose_matrix,
                    cnt_destination_list= cnt_destination_decompose_data
                )
            else:
                exist_decomposeMatrix , result = self._create_node(  #12.23 검증 후 수정
                    names= exist_decomposeMatrix,
                    node_type="decomposeMatrix",
                    method_name= method_name,
                    set_value_dict= None,
                    cnt_source_list=cnt_source_decompose_matrix,
                    cnt_destination_list= cnt_destination_decompose_data
                )
            #12.23 검증 후 수정
            data["matrix_plan"]["decomposeMatrix_node"] = exist_decomposeMatrix
            if result["error"]:
                raise RuntimeError(u"\n".join(result["error"]))











    

    def build_plusMinusAverage_scale(self):
        """등록된 여러 소스의 Scale 변화량을 합산하여 대상의 Scale을 구동한다.

        scale_node가 지정된 대상마다 same_key_sets에 해당하는 소스 값을 수집한다.
        None과 scale 속성이 없는 소스는 제외한다. 등록된 소스가 씬에 없으면
        오류를 발생시킨다.
        대상에 scale 속성이 있을 때 다음 작업을 수행한다.

            1. 소스의 scale을 plusMinusAverage.input3D 배열에 연결한다.
            2. 소스 개수를 N이라고 할 때 보정값 1 - N을 각 축에 추가한다.
            3. operation을 1(Sum)로 설정하고 output3D를 대상의 scale에 연결한다.
            4. 같은 이름의 plusMinusAverage가 있으면 input3D의 기존 배열 요소를
               연결과 함께 제거하고 현재 작업계획대로 다시 구성한다.
            5. 실제 생성 또는 재사용한 노드 이름을 scale_node에 저장한다.

        계산식:
            result_scale = 1 + sum(source_scale - 1)

            소스 없음          -> 1
            입력 Scale 1, 1    -> 1
            입력 Scale 2, 3    -> 4
            입력 Scale 0.5, 1  -> 0.5

        위 수식은 X, Y, Z 각 축에 독립적으로 적용된다. Scale 곱셈과는 다른
        변화량 합산 방식이다.

        Returns:
            None: Maya 씬에 노드와 연결을 구성하고 작업계획을 갱신한다.

        Raises:
            ValueError: 노드 이름이나 연결 설정 등 helper 입력 검증에 실패하는 경우.
            RuntimeError: 노드 생성, 기존 배열 요소 제거, 속성 설정 또는 연결 오류가 발생하는 경우.

        Example:
            manager.define_part("detail_shoulder1")
            manager.add_part_key("detail_shoulder1", "fkik", "fkik_shoulder")
            manager.add_part_key("detail_shoulder1", "bend", "bend_shoulder1")
            manager.define_multi_scale("detail_shoulder1", "shoulder1_scale_PMA")
            manager.build_plusMinusAverage_scale()

            # fkik_shoulder.scale -> shoulder1_scale_PMA.input3D[...]
            # bend_shoulder1.scale -> shoulder1_scale_PMA.input3D[...]
            # shoulder1_scale_PMA.output3D -> detail_shoulder1.scale

        주의:
            재사용할 노드의 모든 input3D 요소가 현재 계획으로 교체되며, 대상의
            기존 Scale 입력도 교체될 수 있다. 동일한 Maya 소스를 여러 키에 넣으면
            각각의 입력으로 합산된다. 대상의 Scale과 소스 Scale 사이에 순환
            연결이 생기지 않도록 계획을 구성해야 한다.
        """
        method_name = "build_plusMinusAverage_scale"  #12.23 검증 후 수정

        main_data = self.connect_plans
        same_keys = list(self.same_key_sets)

        for main_key , data in main_data.items():
            scale_node = data.get("scale_node")
            if scale_node is None:
                continue

            destination = data.get("destination_object")
            #12.23 검증 후 수정
            get_values_items = [ data.get(key, None) for key in same_keys if data.get(key) is not None ]
            for item in get_values_items:
                if not cmds.objExists(item):
                    raise ValueError(u"> chainConnectManager.{} : {}의 소스 {}가 씬에 존재하지 않습니다.".format(method_name, destination, item))
            exist_destination = cmds.attributeQuery("scale" ,node = destination , ex =1)
            

            if exist_destination:
                
                pre_cnt_data = [item + ".scale" for item in get_values_items if cmds.attributeQuery("scale" , node = item , ex =1) and not item is None]
                scaleLength = len(pre_cnt_data)

                cnt_source_data = []
                for  i , item in enumerate(pre_cnt_data):
                    tuple_data = (item  , "input3D[{}]" .format(i))
                    cnt_source_data.append(tuple_data)

                set_value_data = {
                    "input3D[{}].input3Dx" .format(scaleLength) : {"value" : 1 - scaleLength},  #12.23 검증 후 수정
                    "input3D[{}].input3Dy" .format(scaleLength) : {"value" : 1 - scaleLength},  #12.23 검증 후 수정
                    "input3D[{}].input3Dz" .format(scaleLength) : {"value" : 1 - scaleLength},  #12.23 검증 후 수정
                    "operation" : {"value" : 1}
                }
                cnt_destination_data = [
                    ("output3D" , "{}.scale" .format(destination))  #12.23 검증 후 수정
                ]

                if cmds.objExists(scale_node) and cmds.objectType(scale_node) == "plusMinusAverage" :
                    '''
                    indices = cmds.getAttr(scale_node + ".input3D", multiIndices=True) or []
                    count = len(indices)
                    plusMinusAverage_indexs = [(None , "input3D[{}]" .format(i)) for i in range(count)]

                    self._break_connect_node(
                        node = scale_node,
                        method_name=method_name,
                        brk_sources_list=plusMinusAverage_indexs
                    )
                    '''
                    #12.23 검증 후 수정
                    indices = cmds.getAttr(scale_node + ".input3D", multiIndices=True) or []
                    for i in indices:
                        cmds.removeMultiInstance(
                            "{}.input3D[{}]".format(scale_node, i),
                            b=True
                        )

                    scale_node, result = self._set_attr_connect_node(  #12.23 검증 후 수정
                        node = scale_node,
                        method_name= method_name,
                        set_value_dict= set_value_data,
                        cnt_source_list= cnt_source_data,
                        cnt_destination_list= cnt_destination_data
                    )

                else:
                    scale_node , result = self._create_node(  #12.23 검증 후 수정
                        names = scale_node,
                        method_name= method_name,
                        node_type=  "plusMinusAverage",
                        set_value_dict= set_value_data,
                        cnt_source_list= cnt_source_data,
                        cnt_destination_list= cnt_destination_data

                    )
                #12.23 검증 후 수정
                data["scale_node"] = scale_node
                if result["error"]:
                    raise RuntimeError(u"\n".join(result["error"]))

                    



                

                











    def _check_key_dict(self , key_name , dict_data ,method_name = None  , run_raise = False):
        """딕셔너리 자료형과 지정한 키의 존재 여부를 검사한다.

        Args:
            key_name (object): 확인할 딕셔너리 키. 해시 가능한 값이어야 한다.
            dict_data (dict): 키를 검색할 딕셔너리.
            method_name (str or None): 오류 메시지에 표시할 호출 메서드 이름.
                None 또는 빈 값이면 "_check_key_dict"를 사용한다.
            run_raise (bool): True이면 검증 실패 시 예외를 발생시킨다.

        Returns:
            bool: dict_data가 dict이고 key_name이 존재하면 True.
                검증 실패 시 run_raise가 False이면 False.

        Raises:
            ValueError: run_raise=True이고 자료형, 키 또는 존재 여부 검증에 실패한 경우.

        Examples:
            self._check_key_dict("fkik", {"fkik": None})  # True
            self._check_key_dict("bend", {"fkik": None})  # False
            self._check_key_dict([], {"fkik": None})      # False

            self._check_key_dict(
                "detail_shoulder1", self.connect_plans, "add_part_key", True
            )

        값이 None인 키도 존재하는 키로 판단한다.
        """
        method_name = method_name or "_check_key_dict"
        error = ""

        if not isinstance(dict_data, dict):
            error = u"> chainConnectManager.{} : dict_data는 dict 자료형이어야 합니다.".format(method_name)

        #12.23 검증 후 수정
        else:
            try:
                if key_name not in dict_data:
                    error = u"> chainConnectManager.{} : {} 키가 존재하지 않습니다.".format(method_name, key_name)
            except TypeError:
                error = u"> chainConnectManager.{} : {!r}는 딕셔너리 키로 사용할 수 없습니다.".format(method_name, key_name)

        if error:
            if run_raise:
                raise ValueError(error)
            return False

        return True

        


    def _copy_data(self, data):
        """딕셔너리나 목록을 내부 항목까지 복사한다.

        연결 대상별로 section_part 등의 기본 계획을 복사할 때 사용한다.
        복사본에 체인 이름이나 연결 설정을 추가해도 원본과 다른 계획에 영향을 주지 않는다.

        Args:
            data (object): 복사할 값. 일반적으로 작업계획의 기본 딕셔너리.

        Returns:
            object: 원본과 별도로 수정할 수 있는 깊은 복사본.

        Example:
            plan = self._copy_data(self.section_part)
            plan["destination_object"] = "detail_shoulder1"

            # self.section_part의 destination_object는 None으로 유지된다.
        """
        return copy.deepcopy(data)

    def _float_raise(self , value , method_name):
        """연결 계획의 숫자 입력값이 int 또는 float인지 검사한다.

        정수와 실수를 허용한다. Python에서 True와 False는 숫자처럼 계산할 수
        있지만 이 검사는 두 값을 제외한다. ``0``은 유효한 숫자다.

        Args:
            value (object): 검사할 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 값이 int 또는 float가 아니거나 bool인 경우.

        Examples:
            self._float_raise(0, "example")
            self._float_raise(2.5, "example")
            self._float_raise(True, "example")  # ValueError
        """
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(u"> chainConnectManager.{} : value는 int 또는 float여야 합니다. 입력값: {!r}".format(method_name, value))

    def _bool_raise(self , names , method_name):
        """값이 True 또는 False인지 확인한다.

        ``1``, ``0``, ``'True'``는 각각 숫자나 문자열이므로 이 검사를 통과하지 않는다.

        Args:
            names (object): 검사할 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 값이 bool 타입이 아닌 경우.

        Examples:
            self._bool_raise(True, "example")
            self._bool_raise(False, "example")
            self._bool_raise(1, "example")  # ValueError
        """

        if not isinstance(names , bool):
            raise ValueError(u"> chainConnectManager.{} : bool(True 또는 False) 자료형만 입력할 수 있습니다. 입력값: {!r}".format(method_name, names))

    def _check_item(self, item , method_name , var_string , check_None = True , check_exist = True, check_str =True, run_print = True , run_raise = False):
        """입력값을 검사하고 발견한 첫 오류를 문자열로 돌려준다.

        None, 문자열 타입, Maya 객체 존재 여부 순서로 검사한다. 첫 오류에서
        메시지를 만들고, 다음 검사를 건너뛴다. 여러 항목의 오류를 모으려면
        ``run_print=False, run_raise=False``로 호출하면 된다.

        Args:
            item (object): 검사할 Maya 노드 이름, 플러그 또는 일반 값.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            var_string (str): 검사할 항목의 이름. 예를 들어 ``'destination_object'``.
            check_None (bool): True이면 ``None``을 오류로 처리한다.
            check_exist (bool): True이면 Maya의 ``objExists()``로 존재 여부를 확인한다.
                존재 검사를 켜면 입력값이 문자열인지도 먼저 확인한다.
            check_str (bool): True이면 입력값이 문자열인지 검사한다.
            run_print (bool): True이면 오류 메시지를 출력한다. 예외 옵션이 우선한다.
            run_raise (bool): True이면 오류가 생길 때 ValueError를 발생시킨다.

        Returns:
            str: 검사에 실패하면 첫 오류 메시지. 모두 통과하면 빈 문자열 ``''``.

        Raises:
            ValueError: 검사에 실패했고 ``run_raise``가 True인 경우.

        Examples:
            # 이미 존재해야 하는 대상 검증. 오류 문자열만 반환한다.
            message = self._check_item(
                "detail_shoulder1", "example", "destination_object",
                run_print=False, run_raise=False
            )

            # 사용자 정의 체인 이름 검증. 씬에 존재할 필요는 없다.
            self._check_item(
                "shoulder_bend", "example", "chain_name",
                check_exist=False, run_raise=True
            )

            # None을 검사하여 오류 메시지를 얻는다.
            message = self._check_item(
                None, "example", "destination_object", run_print=False
            )

        check_None=False이어도 문자열 또는 존재 검사가 활성화되어 있으면
        None은 해당 검사에서 실패한다. 문자열 검사는 타입만 확인하므로
        빈 문자열이나 공백에 대한 검사는 필요한 호출부에서 수행한다.
        """
        print_string = ""

        if check_None and item is None:
            print_string = u"> chainConnectManager.{} : {} 값이 None입니다.".format(method_name, var_string)
        elif (check_str or check_exist) and not isinstance(item, self.string_type):
            print_string = u"> chainConnectManager.{} : {}는 문자열이어야 합니다. 입력값: {!r}".format(method_name, var_string, item)
        elif check_exist and not cmds.objExists(item):
            print_string = u"> chainConnectManager.{} : {}에 지정한 {!r} 오브젝트 또는 플러그가 존재하지 않습니다.".format(method_name, var_string, item)


        if print_string:
            if run_raise:
                raise ValueError(print_string)
            if run_print:
                print(print_string)


        return print_string

    def _exist_object_raise(self , item,  method_name , check_exist = True , check_str = True):
        """문자열인지 또는 Maya 씬에 존재하는지 검사하고 실패 시 예외를 낸다.

        체인 이름이나 생성 예정 노드처럼 문자열만 검사할 때는
        ``check_exist=False``로 호출한다. 실제 연결에 사용할 소스 및 대상
        오브젝트나 플러그는 존재 검사도 사용한다.

        Args:
            item (object): 검사할 이름. 플러그 예시는 ``'bend_shoulder1.scaleX'``.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            check_exist (bool): True이면 Maya 씬에서 해당 이름을 찾는다.
            check_str (bool): True이면 입력값이 문자열인지 확인한다.

        Returns:
            None: 별도 값을 반환하지 않는다.

        Raises:
            ValueError: 켜져 있는 검사 조건을 만족하지 못한 경우.

        Examples:
            self._exist_object_raise("detail_shoulder1", "example")
            self._exist_object_raise("shoulder_bend", "example", False, True)

        첫 번째 예제는 대상 오브젝트의 존재 여부도 검사한다.
        두 번째 예제는 사용자 정의 체인 이름의 문자열 타입만 검사한다.
        """

        if check_str:
            if not isinstance(item, self.string_type):
                raise ValueError(u"> chainConnectManager.{} : 입력값은 문자열이어야 합니다. 입력값: {!r}".format(method_name, item))
        if check_exist:
            if not cmds.objExists(item ):
                raise ValueError(u"> chainConnectManager.{} : {!r} 오브젝트 또는 플러그가 존재하지 않습니다.".format(method_name, item))

    

    def _create_node(self, names, node_type, method_name, set_value_dict=None,
                     cnt_source_list=None, cnt_destination_list=None):
        """Maya 노드를 만들고 속성값과 입출력 연결을 설정한다.

        Maya가 반환하는 실제 이름으로 속성과 연결을 설정한다. 요청한 이름이
        이미 있으면 Maya가 새로 붙인 이름이 반환된다.

        Args:
            names (str): Maya에 요청할 노드 이름.
            node_type (str): Maya 노드 타입. 예를 들어 "multiplyDivide" 또는 "setRange".
            method_name (str): 오류 메시지에 표시할 호출자 이름.
            set_value_dict (dict, optional): 속성 이름과 초기값 계획.
                예를 들어 {"input1X": {"value": 5}}.
            cnt_source_list (list, optional): (외부 출력 플러그, 새 노드의 입력 속성) 목록.
            cnt_destination_list (list, optional): (새 노드의 출력 속성, 외부 입력 플러그) 목록.

        Returns:
            tuple: 실제 노드 이름과 작업 결과. 결과 형식은
                self._set_attr_connect_node()와 같다. 개별 설정이나 연결
                오류는 결과의 "error"에 기록된다.

        Raises:
            ValueError: 요청한 이름이나 타입이 비었거나 Maya가 타입을 인식하지 못할 때.
            TypeError: 속성 설정 계획 또는 연결 계획의 자료형이 잘못됐을 때.
            RuntimeError: Maya에서 노드를 생성할 수 없을 때.

        Example:
            node, result = self._create_node(
                names="shoulder1_scale_PMA",
                node_type="plusMinusAverage",
                method_name="build_plusMinusAverage_scale",
                set_value_dict={
                    "operation": {"value": 1},
                    "input3D[2].input3Dx": {"value": -1},
                    "input3D[2].input3Dy": {"value": -1},
                    "input3D[2].input3Dz": {"value": -1}
                },
                cnt_source_list=[("fkik_shoulder.scale", "input3D[0]"),
                                 ("bend_shoulder1.scale", "input3D[1]")],
                cnt_destination_list=[("output3D", "detail_shoulder1.scale")]
            )
            if result["error"]:
                raise RuntimeError(u"\\n".join(result["error"]))

        노드 생성만 필요하면 세 선택 인자를 생략하거나 None으로 전달한다.
        이름이 이미 존재하더라도 새 노드를 생성하는 명령이므로 기존 노드를
        재사용하려면 _set_attr_connect_node()를 사용한다.
        """
        for arg_name, arg_value in (("names", names), ("node_type", node_type)):
            if not isinstance(arg_value, self.string_type) or not arg_value.strip():
                raise ValueError( u"> chainConnectManager.{} : {}는 비어 있지 않은 문자열이어야 합니다.".format(method_name, arg_name) )  #12.23 검증 후 수정

        # 계획 자료형이 잘못되면 씬에 노드를 추가하기 전에 중단한다.
        self._validate_attr_connect_options(
            method_name, set_value_dict, cnt_source_list, cnt_destination_list
        )
        node = cmds.createNode(node_type, name=names)
        actual_type = cmds.nodeType(node)
        # Maya가 등록되지 않은 타입 대신 만든 임시 노드를 지운다.
        if actual_type in ("unknown", "unknownDag", "unknownTransform") and not actual_type == node_type:
            cmds.delete(node)
            raise ValueError(u"> chainConnectManager.{} : {}는 등록된 Maya 노드 타입이 아닙니다.".format(method_name, node_type))

        return self._set_attr_connect_node(
            node,
            method_name,
            set_value_dict=set_value_dict,
            cnt_source_list=cnt_source_list,
            cnt_destination_list=cnt_destination_list,
        )


    def _break_connect_node(self, node, method_name, brk_sources_list=None,
                            brk_destionation_list=None):
        """지정한 Maya 노드의 입력 및 출력 연결을 해제한다.

        지정한 노드의 속성을 기준으로 들어오는 연결과 나가는 연결을 각각
        해제할 수 있다. 속성 이름 앞에는 node가 자동으로 붙으며, 외부
        플러그는 "노드이름.속성" 형식으로 전달한다.

        Args:
            node (str): 연결을 해제할 기준 노드. 이름이 중복되면 전체 경로로 지정한다.
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            brk_sources_list (list, optional): (외부 출력 플러그, 기준 노드의 입력 속성)
                쌍의 목록. 외부 출력 플러그를 None으로 지정하면 해당 입력 속성에
                연결된 소스를 찾아 해제한다.
            brk_destionation_list (list, optional): (기준 노드의 출력 속성, 외부 입력 플러그)
                쌍의 목록. 외부 입력 플러그를 None으로 지정하면 해당 출력 속성에
                연결된 모든 대상을 찾아 해제한다.

        Returns:
            dict: 노드 이름(name), 노드 타입(node_type), 해제에 성공한 외부
                출력 플러그 목록(break_sources), 외부 입력 플러그 목록
                (braek_destinations), 오류 메시지 목록(error).

        Raises:
            ValueError: 노드 이름이 유효하지 않거나 노드를 하나로 찾을 수 없을 때,
                또는 연결 목록이 list 자료형이 아닐 때.

        Examples:
            1. 특정 입력 및 출력 연결만 해제한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[("rig_CTRL.scaleX", "input2X")],
                    brk_destionation_list=[("outputX", "arm_JNT.translateX")]
                )

            위 연결들이 존재하여 정상적으로 해제되면 반환값은 다음과 같다.

                {
                    "name": "arm_length_md",
                    "node_type": "multiplyDivide",
                    "break_sources": ["rig_CTRL.scaleX"],
                    "braek_destinations": ["arm_JNT.translateX"],
                    "error": []
                }

            2. 외부 플러그 이름을 모를 때 해당 속성의 연결을 자동으로 찾아 해제한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[(None, "input1X"), (None, "input2X")],
                    brk_destionation_list=[("outputX", None)]
                )

            input1X, input2X의 입력 연결과 outputX의 모든 출력 연결을 해제한다.
            지정하지 않은 속성의 연결은 유지한다.

            3. 입력 연결만 해제하고 출력 연결은 유지한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=[(None, "input2X")],
                    brk_destionation_list=None
                )

            arm_length_md.input2X에 들어오는 연결을 찾아 해제한다.

            4. 출력 연결만 해제하고 입력 연결은 유지한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=None,
                    brk_destionation_list=[("outputX", None)]
                )

            arm_length_md.outputX에서 나가는 모든 연결을 해제한다.

            5. 입력과 출력 목록을 모두 None으로 지정한다.

                result = self._break_connect_node(
                    node="arm_length_md",
                    method_name="build",
                    brk_sources_list=None,
                    brk_destionation_list=None
                )

            노드 정보만 반환하며 어떠한 연결도 해제하지 않는다.

        연결 목록 자체가 None 또는 빈 리스트이면 해당 방향은 처리하지 않는다.
        튜플 안의 None은 외부 플러그 위치에만 사용한다.
        자동 탐색 시 연결이 없으면 건너뛴다. 항목별 검증이나 해제에 실패하면
        error에 기록하고 다음 항목을 계속 처리한다.
        """
        if not isinstance(node, self.string_type) or not node.strip() or "." in node:
            raise ValueError( u"> chainConnectManager.{} : {}는 노드 이름이어야 합니다.".format(method_name, node) )

        node_matches = cmds.ls(node, long=True, objectsOnly=True) or []
        if not len(node_matches) == 1:
            raise ValueError( u"> chainConnectManager.{} : 씬에서 {} 노드를 하나로 찾을 수 없습니다.".format(method_name, node) )

        for arg_name, items in (
            ("brk_sources_list", brk_sources_list),
            ("brk_destionation_list", brk_destionation_list),
        ):
            if items is not None and not isinstance(items, list):
                raise ValueError( u"> chainConnectManager.{} : {}는 list 자료형이어야 합니다.".format(method_name, arg_name) )

        node = node_matches[0]
        print_result = {
            "name": node,
            "node_type": cmds.nodeType(node),
            "break_sources": [],
            "braek_destinations": [],
            "error": [],
        }

        def _exist_dot(item):
            return isinstance(item, self.string_type) and "." in item

        def record_error(error):
            message = u"> chainConnectManager.{} : 오류 내용 {}".format(method_name, error)
            print_result["error"].append(message)

        for source_item in brk_sources_list or []:
            try:
                if not isinstance(source_item, (tuple, list)) or not len(source_item) == 2:
                    raise ValueError( u"brk_sources_list : {}는 (외부 출력 플러그, 입력 속성) 쌍이어야 합니다.".format(source_item) )
                source_plug, node_attr = source_item
                node_plug = "{}.{}".format(node, node_attr)
                if not cmds.objExists(node_plug):
                    raise ValueError(u"{}는 존재하지 않습니다.".format(node_plug))

                if source_plug is None:
                    break_sources = cmds.listConnections(node_plug, s=True, d=False, p=True) or []
                elif _exist_dot(source_plug) and cmds.objExists(source_plug):
                    break_sources = [source_plug]
                else:
                    raise ValueError(u"{}는 유효한 외부 출력 플러그가 아닙니다.".format(source_plug))
            except (RuntimeError, TypeError, ValueError) as error:
                record_error(error)
                continue

            for break_source in break_sources:
                try:
                    cmds.disconnectAttr(break_source, node_plug)
                except RuntimeError as error:
                    record_error(error)
                else:
                    print_result["break_sources"].append(break_source)

        for destination_item in brk_destionation_list or []:
            try:
                if not isinstance(destination_item, (tuple, list)) or not len(destination_item) == 2:
                    raise ValueError( u"brk_destionation_list : {}는 (출력 속성, 외부 입력 플러그) 쌍이어야 합니다.".format(destination_item) )
                node_attr, destination_plug = destination_item
                node_plug = "{}.{}".format(node, node_attr)
                if not cmds.objExists(node_plug):
                    raise ValueError(u"{}는 존재하지 않습니다.".format(node_plug))

                if destination_plug is None:
                    break_destionations = cmds.listConnections(node_plug, s=False, d=True, p=True) or []
                elif _exist_dot(destination_plug) and cmds.objExists(destination_plug):
                    break_destionations = [destination_plug]
                else:
                    raise ValueError(u"{}는 유효한 외부 입력 플러그가 아닙니다.".format(destination_plug))
            except (RuntimeError, TypeError, ValueError) as error:
                record_error(error)
                continue

            for break_destionation in break_destionations:
                try:
                    cmds.disconnectAttr(node_plug, break_destionation)
                except RuntimeError as error:
                    record_error(error)
                else:
                    print_result["braek_destinations"].append(break_destionation)

        return print_result

    def _set_attr_connect_node(self, node, method_name, set_value_dict=None,
                               cnt_source_list=None, cnt_destination_list=None):
        """기존 Maya 노드의 속성값을 설정하고 입력과 출력을 연결한다.

        속성값, 입력 연결, 출력 연결 순서로 작업한다. 연결할 때 대상 속성에
        기존 입력이 있으면 새 입력으로 교체한다. 개별 작업이 실패하면
        오류를 결과에 남기고 다음 항목을 처리한다.

        Args:
            node (str): 씬에 존재하는 노드 이름. 이름이 겹치면 전체 경로를 전달한다.
            method_name (str): 오류 메시지에 표시할 호출자 이름.
            set_value_dict (dict, optional): 이 노드의 속성 이름을 키로 쓴다.
                각 값은 {"value": 값}이고 Maya 타입이 필요하면 "type"을 추가한다.
                예를 들어 {"input1": {"value": (1, 2, 3), "type": "float3"}}.
            cnt_source_list (list, optional): (외부 출력 플러그, 이 노드 입력 속성)
                쌍의 목록. 예를 들어 [("rig_CTRL.scaleX", "input2X")].
            cnt_destination_list (list, optional): (이 노드 출력 속성, 외부 입력 플러그)
                쌍의 목록. 예를 들어 [("outputX", "arm_JNT.translateX")].

        Returns:
            tuple: (node, print_result). 결과에는 노드 이름과 타입, 설정한 값,
                입력과 출력 연결, 오류 목록이 들어 있다. sources와 destinations는
                출발 플러그마다 연결에 성공한 대상 플러그를 리스트로 기록한다.
                연결 요청이 없어도 같은 형식으로 반환한다.

        Raises:
            ValueError: node가 씬에 있는 노드 하나를 가리키지 않을 때.
            TypeError: 속성 설정 계획이 딕셔너리가 아니거나 연결 계획이 목록이 아닐 때.

        Example:
            node, result = self._set_attr_connect_node(
                node="shoulder1_scale_PMA",
                method_name="build_plusMinusAverage_scale",
                set_value_dict={"operation": {"value": 1}},
                cnt_source_list=[("fkik_shoulder.scale", "input3D[0]")],
                cnt_destination_list=[("output3D", "detail_shoulder1.scale")]
            )
            if result["error"]:
                raise RuntimeError(u"\\n".join(result["error"]))

        설정값, 입력 연결, 출력 연결은 각각 None을 지정하여 생략할 수 있다.
        오류가 발생해도 이전에 성공한 작업은 되돌리지 않는다.
        """
        if not isinstance(node, self.string_type) or not node.strip() or "." in node:
            raise ValueError( u"> chainConnectManager.{} : {}는 노드 이름이어야 합니다.".format(method_name, node) )
        node_matches = cmds.ls(node, long=True, objectsOnly=True) or []
        if not len(node_matches) == 1:
            raise ValueError( u"> chainConnectManager.{} : 씬에서 {} 노드를 하나로 찾을 수 없습니다.".format(method_name, node) )
        self._validate_attr_connect_options(method_name, set_value_dict, cnt_source_list, cnt_destination_list)

        print_result = {
            "name": node,
            "node_type": cmds.nodeType(node_matches[0]),
            "set_attr": {},
            "sources": {},
            "destinations": {},
            "error": [],
        }
        compound_types = (
            "double2", "double3",
            "float2", "float3",
            "long2", "long3",
            "short2", "short3",
        )

        def record_error(error):
            message = u"> chainConnectManager.{} : 오류 내용 {}".format(method_name, error)
            print(message)
            print_result["error"].append(message)

        # 속성값을 먼저 설정해 연결 전의 초기값을 지정한다.
        for input_attr, attr_data in (set_value_dict or {}).items():
            try:
                if not isinstance(attr_data, dict):
                    raise TypeError(u"{} : dict 자료형이어야 합니다.".format(input_attr))
                if "value" not in attr_data:
                    raise ValueError(u"{} : value가 정의되지 않았습니다.".format(input_attr))

                set_value = attr_data["value"]
                set_type = attr_data.get("type")
                flags = {"type": set_type} if set_type else {}
                key_data = "{}.{}".format(node, input_attr)
                if set_type in compound_types:
                    cmds.setAttr(key_data, *set_value, **flags)
                else:
                    cmds.setAttr(key_data, set_value, **flags)
                print_result["set_attr"][key_data] = set_value
            except Exception as error:
                record_error(error)

        # 외부 출력은 전체 플러그로 받고, 이 노드의 입력에는 이름과 점을 붙인다.
        for source_item in cnt_source_list or []:
            try:
                if not isinstance(source_item, (list, tuple)) or not len(source_item) == 2:
                    raise ValueError( u"cnt_source_list: {}는 (외부 출력 플러그, 입력 속성) 쌍이어야 합니다.".format(source_item) )
                source_obj_attr, node_attr = source_item
                value_data = "{}.{}".format(node, node_attr)
                cmds.connectAttr(source_obj_attr, value_data, force=True)
                print_result["sources"].setdefault(source_obj_attr, []).append(value_data)
            except Exception as error:
                record_error(error)

        # 이 노드의 출력에는 이름과 점을 붙이고, 외부 입력은 전달받은 플러그를 쓴다.
        for destination_item in cnt_destination_list or []:
            try:
                if not isinstance(destination_item, (list, tuple)) or not len(destination_item) == 2:
                    raise ValueError( u"cnt_destination_list: {}는 (출력 속성, 외부 입력 플러그) 쌍이어야 합니다.".format(destination_item) )
                output_attr, destination = destination_item
                key_out_data = "{}.{}".format(node, output_attr)
                cmds.connectAttr(key_out_data, destination, force=True)
                print_result["destinations"].setdefault(key_out_data, []).append(destination)
            except Exception as error:
                record_error(error)

        return node, print_result

    def _validate_attr_connect_options(self, method_name, set_value_dict, cnt_source_list, cnt_destination_list):
        """속성 설정 계획과 입출력 연결 계획의 컨테이너 자료형을 검사한다.

        _create_node()에서 노드 생성 전에, _set_attr_connect_node()에서 속성 및
        연결 처리 전에 사용한다. None은 해당 작업을 생략하겠다는 뜻이다.

        Args:
            method_name (str): 오류 메시지에 표시할 호출 메서드 이름.
            set_value_dict (dict or None): 현재 노드의 속성별 값 설정 딕셔너리.
            cnt_source_list (list or None): (외부 출력 플러그, 현재 노드 입력 속성) 목록.
            cnt_destination_list (list or None): (현재 노드 출력 속성, 외부 입력 플러그) 목록.

        Returns:
            None: 설정 및 연결 계획의 자료형이 올바른 경우.

        Raises:
            TypeError: None이 아닌 입력이 지정된 자료형에 해당하지 않는 경우.

        Example:
            self._validate_attr_connect_options(
                "build_plusMinusAverage_scale",
                {"operation": {"value": 1}},
                [("fkik_shoulder.scale", "input3D[0]")],
                [("output3D", "detail_shoulder1.scale")]
            )

        개별 속성명, 설정값 및 연결 쌍의 내용은 실제 처리 메서드에서 검사한다.
        """
        validation_data = (
            ("set_value_dict", set_value_dict, dict),
            ("cnt_source_list", cnt_source_list, list),
            ("cnt_destination_list", cnt_destination_list, list),
        )
        for arg_name, arg_value, arg_type in validation_data:
            if arg_value is not None and not isinstance(arg_value, arg_type):
                raise TypeError( u"> chainConnectManager.{} : {}는 {} 자료형이어야 합니다.".format(method_name, arg_name, arg_type.__name__) )


