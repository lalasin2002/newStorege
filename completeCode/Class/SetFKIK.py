# -*- coding: utf-8 -*-
import maya.cmds as cmds

class SetFKIK():
    """
    Maya에서 FK/IK 스위치 시스템을 설정하는 클래스입니다.
    FK 조인트, IK 조인트, 최종 FK/IK 조인트 간의 블렌딩을 제어하며,
    선택적으로 컨트롤러나 기타 오브젝트의 가시성 및 스케일 블렌딩을 처리합니다.
    """
    def __init__(self , item , Attr , Scale_Bool = True):
        """
        SetFKIK 클래스를 초기화합니다.

        Args:
            item (str): FK/IK 스위치를 위한 커스텀 속성을 추가할 메인 컨트롤러나 오브젝트의 이름입니다.
            Attr (str): 'item' 오브젝트에 추가될 FK/IK 스위치 속성의 이름입니다.
            Scale_Bool (bool, optional): 스케일 블렌딩을 설정할지 여부를 결정합니다. 기본값은 **True**입니다.
        """
        self.Scale_Bool = Scale_Bool
        self.Axis = ['X' , 'Y' , 'Z']
        self.RGB = ['R' , 'G' , 'B']
        self.Attr = Attr
        self.item = item
        self.Num_Bool = False
        self.Vis_Bool = False
        self.BlendNode = None

        self.Switch = self.item + '.{}' .format(self.Attr)
        # 이미 존재하는 속성에서 min/max 값을 쿼리합니다.
        # 이 부분은 'item'에 'Attr' 속성이 이미 있고 min/max 값이 설정되어 있다고 가정합니다.
        self.Min = cmds.addAttr(self.Switch ,q =1 , min =1)
        self.Max = cmds.addAttr(self.Switch ,q =1 , max =1)

    def _nodeName(self, item, purpose, nodeType):
        """Return {direction}_{part}_{purpose}_{nodeType}."""
        leafName = item.rsplit("|", 1)[-1]
        namespace = ""
        if ":" in leafName:
            namespace, leafName = leafName.rsplit(":", 1)
            namespace += ":"

        nameTokens = leafName.split("_")
        direction = nameTokens[0] if nameTokens else "node"
        part = nameTokens[1] if len(nameTokens) > 1 else "item"
        return "{}{}_{}_{}_{}".format(
            namespace,
            direction,
            part,
            purpose.strip("_"),
            nodeType.strip("_")
        )

    def _connectConstraintWeights(self, constraintNode, constraintType, blendNode):
        """Connect the FK/IK blend outputs to two constraint weights."""
        constraintCommand = getattr(cmds, constraintType)
        weightAliases = constraintCommand(
            constraintNode,
            q = True,
            weightAliasList = True
        ) or []

        if len(weightAliases) != 2:
            raise RuntimeError(
                "{} weight count is not 2: {}".format(
                    constraintNode,
                    weightAliases
                )
            )

        cmds.connectAttr(
            blendNode + ".outputR",
            "{}.{}".format(constraintNode, weightAliases[0]),
            f = True
        )
        cmds.connectAttr(
            blendNode + ".outputG",
            "{}.{}".format(constraintNode, weightAliases[1]),
            f = True
        )


    def Jnt_Array(self , FK_lst , IK_lst , FKIK_lst):
        """
        FK, IK, 그리고 최종 FK/IK 조인트 목록을 클래스에 등록합니다.
        목록들의 길이가 일치하는지 확인하여 유효성을 검사합니다.

        Args:
            FK_lst (list): FK 리그를 구성하는 조인트 이름의 리스트입니다.
            IK_lst (list): IK 리그를 구성하는 조인트 이름의 리스트입니다.
            FKIK_lst (list): 최종적으로 블렌딩된 FK/IK 애니메이션을 받을 조인트 이름의 리스트입니다.
        """
        self.FK_lst = FK_lst
        self.IK_lst = IK_lst
        self.FKIK_lst = FKIK_lst

        # 조인트 목록들의 길이가 모두 같은지 확인합니다.
        if len(self.FKIK_lst) == len(self.FK_lst):
            if len(self.FKIK_lst) == len(self.IK_lst):
                self.Num_Bool = True
            else:
                self.Num_Bool = False
        else:
            self.Num_Bool = False

    def Vis_Array(self, FK_Vis , IK_Vis ):
        """
        FK 및 IK 컨트롤러나 오브젝트의 가시성 제어를 위한 대상을 등록합니다.
        지정된 대상의 가시성 속성에 '.visibility'를 추가합니다.

        Args:
            FK_Vis (str): FK 컨트롤러(또는 관련 오브젝트)의 가시성을 제어할 대상의 이름입니다.
            IK_Vis (str): IK 컨트롤러(또는 관련 오브젝트)의 가시성을 제어할 대상의 이름입니다.
        """
        self.FK_Vis = FK_Vis
        self.IK_Vis = IK_Vis
        self.Vis_Bool = False # 초기값 설정

        # 가시성 대상이 비어있지 않은지 확인합니다.
        if self.FK_Vis != '' and self.IK_Vis != '':
            self.Vis_Bool = True

        if self.Vis_Bool == True:
            # 가시성 속성의 전체 경로를 구성합니다.
            self.FK_Vis = self.FK_Vis + '.visibility'
            self.IK_Vis = self.IK_Vis + '.visibility'


    def BuildConstraint(self):
        """
        메인 FK/IK blend, parentConstraint, visibility 연결을 생성합니다.

        Returns:
            str or None: 생성된 메인 blendColors 노드입니다.
        """
        if self.Num_Bool == True: # 조인트 목록의 유효성 검사 통과 시
            # 메인 블렌드 컬러 노드를 생성하여 FK/IK 전환을 제어합니다.
            blendName = self._nodeName(self.item, "fkik", "blendColors")
            BC = cmds.createNode('blendColors' , n = blendName)
            # color1과 color2의 RGB 값을 0으로 초기화합니다.
            Clean1 = [ cmds.setAttr(BC + '.color1{}' .format(x), 0)   for x in   self.RGB ]
            Clean2 = [ cmds.setAttr(BC + '.color2{}'.format(x), 0) for x in self.RGB]

            # IK (R)와 FK (G) 블렌딩을 위한 컬러 값을 설정합니다.
            cmds.setAttr(BC + '.color1G',1) # IK가 활성화될 때 (blender=0) G 채널 출력
            cmds.setAttr(BC + '.color2R',1) # FK가 활성화될 때 (blender=1) R 채널 출력

            # 드라이븐 키프레임을 설정하여 스위치 속성으로 블렌더를 제어합니다.
            cmds.setAttr(self.Switch, self.Min) # 스위치 최소값일 때
            cmds.setAttr(BC + '.blender' , 0) # 블렌더를 0으로 설정
            cmds.setDrivenKeyframe(BC + '.blender' , cd = self.Switch, itt = 'linear' , ott ='linear') # 키프레임 생성

            cmds.setAttr(self.Switch, self.Max) # 스위치 최대값일 때
            cmds.setAttr(BC + '.blender' , 1) # 블렌더를 1로 설정
            cmds.setDrivenKeyframe(BC + '.blender', cd=self.Switch, itt='linear', ott='linear') # 키프레임 생성

            cmds.setAttr(self.Switch, self.Min) # 스위치 속성 값을 기본값(최소값)으로 다시 설정

            # 각 FK/IK 조인트 쌍에 대해 parentConstraint를 생성하고 블렌딩을 연결합니다.
            animCurves = cmds.listConnections(
                BC + '.blender',
                d = False,
                s = True,
                type = 'animCurve'
            ) or []
            if animCurves:
                animCurveType = cmds.nodeType(animCurves[0])
                cmds.rename(
                    animCurves[0],
                    self._nodeName(self.item, "fkik", animCurveType)
                )

            for x in range(len(self.FKIK_lst)):
                # FK 조인트와 IK 조인트를 최종 FK/IK 조인트에 부모 제약합니다.
                parentConstraintName = self._nodeName(
                    self.FKIK_lst[x],
                    "fkik",
                    "parentConstraint"
                )
                CP = cmds.parentConstraint(
                    self.FK_lst[x],
                    self.IK_lst[x],
                    self.FKIK_lst[x],
                    mo = True,
                    n = parentConstraintName
                )[0]

                # blendColors 노드의 출력을 parentConstraint의 가중치에 연결합니다.
                # outputR (FK)을 FK 조인트의 가중치에, outputG (IK)를 IK 조인트의 가중치에 연결합니다.
                self._connectConstraintWeights(CP, "parentConstraint", BC)


            # 가시성 제어 대상이 설정된 경우 가시성 블렌딩을 연결합니다.
            if self.Vis_Bool == True:
                cmds.connectAttr(BC + '.outputR' , self.FK_Vis ,f =1) # FK 가시성 연결
                cmds.connectAttr(BC + '.outputG', self.IK_Vis, f=1) # IK 가시성 연결


            self.BlendNode = BC
            return BC

        return None

    def BuildScaleBlend(self, blendNode = None):
        """FK/IK scale을 blendColors를 통해 최종 joint에 연결합니다."""
        if self.Num_Bool != True or self.Scale_Bool != True:
            return []

        if blendNode is None:
            blendNode = getattr(self, "BlendNode", None)

        # 다른 시점에 BuildScaleBlend()만 호출해도 기존 메인 노드를 찾습니다.
        if not blendNode:
            blendName = self._nodeName(self.item, "fkik", "blendColors")
            if cmds.objExists(blendName):
                blendNode = blendName

        if not blendNode or not cmds.objExists(blendNode):
            raise ValueError(
                "Main FK/IK blendColors node does not exist. "
                "Run BuildConstraint() first."
            )

        scaleBlendNodes = []

        # IK scale은 color1, FK scale은 color2에 연결합니다.
        # 메인 FK/IK blend 값으로 두 scale을 전환한 뒤 FKIK joint에 전달합니다.
        for x in range(len(self.FKIK_lst)):
            scaleBlendName = self._nodeName(
                self.FKIK_lst[x],
                "fkik_scale",
                "blendColors"
            )
            scaleBlend = cmds.createNode(
                "blendColors",
                n = scaleBlendName
            )
            scaleBlendNodes.append(scaleBlend)

            cmds.connectAttr(
                blendNode + ".blender",
                scaleBlend + ".blender",
                f = True
            )

            for axis, color in zip(self.Axis, self.RGB):
                cmds.connectAttr(
                    self.IK_lst[x] + ".scale" + axis,
                    scaleBlend + ".color1" + color,
                    f = True
                )
                cmds.connectAttr(
                    self.FK_lst[x] + ".scale" + axis,
                    scaleBlend + ".color2" + color,
                    f = True
                )
                cmds.connectAttr(
                    scaleBlend + ".output" + color,
                    self.FKIK_lst[x] + ".scale" + axis,
                    f = True
                )

        return scaleBlendNodes

    def Build(self):
        """Constraint와 scale blend를 순서대로 모두 생성합니다."""
        blendNode = self.BuildConstraint()

        if blendNode and self.Scale_Bool == True:
            self.BuildScaleBlend(blendNode)

        return blendNode





ax = "RF"

cmds.select("{}_hip_fk_JNT".format(ax) , hierarchy=1)
FKs = cmds.ls(sl =1 , type = "joint")
cmds.select(cl =1)
cmds.select("{}_hip_ik_JNT".format(ax) , hierarchy=1)
Iks = cmds.ls(sl =1 , type = "joint")
cmds.select(cl =1)
cmds.select("{}_hip_fkik_JNT".format(ax) , hierarchy=1)
FKIks = cmds.ls(sl =1 , type = "joint")
FKIK = SetFKIK("{}_hip_fkik_JNT".format(ax) , "fkikBlend")
FKIK.Jnt_Array(FKs , Iks , FKIks)
FKIK.Vis_Array("{}_hip_fk_GRP".format(ax) , "{}_hip_ik_GRP".format(ax))
FKIK.Build()
