# -*- coding: utf-8 -*-

import maya.cmds as cmds
import maya.mel as mel
import maya.OpenMaya as om
from collections import OrderedDict
import re

def uniqueName(Name , maxLoop = 2500 ):
    """
    Maya 씬 내에서 고유한 이름을 생성합니다.

    주어진 이름을 기반으로, 이미 존재하는 경우 숫자 접미사를 붙여
    중복되지 않는 새 이름을 찾아 반환합니다.

    Args:
        Name (str): 기본으로 사용할 이름 문자열.
        maxLoop (int, optional): 고유 이름을 찾기 위해 시도할 최대 반복 횟수. 기본값은 100.

    Returns:
        str: Maya 씬 내에서 고유성이 보장된 이름.
    """
    string_type = None
    try:
        string_type = basestring
    except NameError:
        string_type = str
    returnName = None
    formatName = None
    count = 0
    if isinstance(Name , string_type ):

        hasFormatPattern = r"\{.*?\}"
        hasFormat = re.search(hasFormatPattern , Name)
        
        isIntPattern = r"(.*?)([0-9]+)(.*?)"
        isInt = re.search(isIntPattern , Name)
        if isInt:
            matchs = isInt.groups()
            count = int(isInt.group(2))
            joinName = []
            for x in matchs:
                if x == isInt.group(2):
                    x = "{}"
                    joinName.append(x)
                    continue
                joinName.append(x)
            formatName = "".join(joinName)
        else:
            formatName = Name + "{}"
        
        for x in range(count , maxLoop + count):
            count = x if x > 0 else ""

            returnName = formatName.format("" if count == 0 else count )
            if not cmds.objExists(returnName):
                break

    return returnName


def create_crv_from_meshEdge(Edge , Name = "" ): #2025-06-13 추가
    """
    선택한 메쉬의 특정 엣지(Edge)로부터 커브를 생성하는 유틸리티 노드를 만듭니다.

    Args:
        Edge (str): 'pCube1.e[100]'과 같은 엣지 컴포넌트 이름.
        Name (str, optional): 생성될 'curveFromMeshEdge' 노드의 이름. 지정하지 않으면
                              오브젝트 이름을 기반으로 자동 생성됩니다.

    Returns:
        str: 성공적으로 생성된 'curveFromMeshEdge' 노드의 이름.
    """

    string_type = None
    try:
        string_type = basestring
    except NameError:
        string_type = str

    IntPattern = r"\[(\d+)\]"
    Geo = None
    EdgeIndex = None
    NodeName = None
    IsEdge = cmds.filterExpand(Edge , selectionMask= 32 , expand= 1) 
    if not isinstance(Edge ,string_type) and IsEdge:
        raise TypeError(">> Invalid input: 'Edge' must be a meshEdge.")
    Geo = cmds.ls(Edge , objectsOnly=1)[0]
    Search = re.search(IntPattern , IsEdge[0])
    if Search:
        Match = Search.group(1)
        EdgeIndex = int(Match)
    
    if Name == "":
        Name = "{}_CFME" .format(Geo)  #Geo + "_CFME"
    Count = 0 
    while True:
        NodeName = "{}{}" .format(Name , "" if Count== 0 else Count)
        if not cmds.objExists(NodeName):
            break
        Count += 1
    
    Node = cmds.createNode("curveFromMeshEdge" , n = NodeName)
    cmds.setAttr(Node + ".edgeIndex[0]" , EdgeIndex)
    cmds.connectAttr(Geo + ".worldMesh[0]" , Node + ".inputMesh" ,f=1)

    return Node


def createPocif_from_meshEdge(Edge, Parameter =0.5, Names = ["curveFromMeshEdge" , "pointOnCurveInfo" , ""] ):
    """
    메쉬의 특정 엣지(Edge) 위 한 지점의 정보를 읽는 노드 네트워크를 생성합니다.

    이 함수는 먼저 'create_CurveFromMeshEdge'를 호출하여 엣지로부터 동적인 커브를
    생성합니다. 그 다음, 'pointOnCurveInfo' 노드를 만들어 해당 커브 위의 특정 지점
    (Parameter)에 대한 위치 정보를 실시간으로 읽어옵니다.
    선택적으로, 이 위치에 로케이터를 생성하고 연결하여 시각적으로 표시할 수 있습니다.

    Args:
        Edge (str): 
            정보를 읽어올 기준이 되는 엣지 컴포넌트 이름. (예: 'pCube1.e[100]')
        
        Parameter (float, optional): 
            엣지 위의 위치를 나타내는 값. 0.0은 엣지의 시작점, 1.0은 끝점을 의미합니다.
            기본값은 0.5 (중간 지점)입니다.
            
        Names (list, optional): 
            생성될 유틸리티 노드들의 기본 이름 리스트.
            [0]: 'curveFromMeshEdge' 노드 이름
            [1]: 'pointOnCurveInfo' 노드 이름 순서입니다.
            [2]: 생성될 로케이터 이름 ""경우 생성되지않음
            

    Returns:
        dict: 
            생성된 모든 주요 노드들의 이름을 담은 딕셔너리.
            
            {
                "pocif": (str) 생성된 pointOnCurveInfo 노드,\n
                "cfme": (str) 생성된 curveFromMeshEdge 노드,\n
                "locator": (str or None) 생성된 로케이터의 트랜스폼 노드,\n
                "locator_shape": (str or None) 생성된 로케이터의 쉐잎 노드\n
            }
    """
    returnDic = {}
    Loc = None
    LocShape = None
    CFME = create_crv_from_meshEdge(Edge , Names[0])
    PocifName = uniqueName(Names[1])
    Pocif = cmds.createNode("pointOnCurveInfo" , n = PocifName)
    cmds.setAttr(Pocif + ".turnOnPercentage" ,1)
    cmds.setAttr(Pocif + ".parameter", Parameter)
    cmds.connectAttr(CFME + ".outputCurve" , Pocif + ".inputCurve" , f=1)

    if not Names[2] == "":
        LocName = uniqueName(Names[2])
        Loc = cmds.spaceLocator( n = LocName)[0]
        LocShape = cmds.listRelatives(Loc , s =1)[0]

        for x in "XYZ":
            cmds.connectAttr(Pocif + ".position{}" .format(x) , Loc + ".translate{}" .format(x) , f =1)

    returnDic = {
        "pocif" : Pocif,
        "cfme" : CFME,
        "locator" : Loc,
        "locator_shape" : LocShape
    }

    return returnDic

def create_pointOnSurface_from_meshEdge(startEdge , endEdge  , Names = ["start_curveFromMeshEdge" , "end_curveFromMeshEdge" , "startEnd_loft" , "startEnd_surFace"] ):
    """
    두 메쉬 엣지(startEdge, endEdge)를 기반으로 Loft(로프트)된 서피스를 생성하고,
    해당 서피스 위의 특정 지점 정보를 읽는 노드 네트워크를 구성합니다.

    이 함수는 두 엣지로부터 각각 동적인 커브를 생성한 뒤, 이 커브들을 로프트하여
    하나의 서피스를 만듭니다. 그 다음, 'pointOnSurfaceInfo' 노드를 생성하여
    서피스 위의 특정 파라미터(기본값: U=0.5, V=0.5)에 대한 정보를 실시간으로
    읽어올 수 있도록 설정합니다.

    Args:
        startEdge (str): 로프트의 시작 커브가 될 엣지 컴포넌트 이름.
                         (예: 'pCube1.e[100]')
        endEdge (str): 로프트의 끝 커브가 될 엣지 컴포넌트 이름.
                       (예: 'pCube1.e[102]')
        Names (list, optional):
            생성될 유틸리티 노드들의 기본 이름 리스트.
            [0]: 시작 엣지용 'curveFromMeshEdge' 노드 이름
            [1]: 끝 엣지용 'curveFromMeshEdge' 노드 이름
            [2]: 'loft' 노드 이름
            [3]: 'pointOnSurfaceInfo' 노드 이름

    Returns:
        dict:
            생성된 모든 주요 노드들의 이름을 담은 딕셔너리.
            {
                "start_cfme": (str) 시작 엣지로부터 생성된 curveFromMeshEdge 노드,
                "end_cfme": (str) 끝 엣지로부터 생성된 curveFromMeshEdge 노드,
                "loft": (str) 생성된 loft 노드,
                "posif": (str) 생성된 pointOnSurfaceInfo 노드
            }
    """
    startCFME = create_crv_from_meshEdge(startEdge,  Names[0] )
    endCFME = create_crv_from_meshEdge(endEdge, Names[1] )
    LoftName = uniqueName(Names[2])
    SurFaceName = None
    SurFaceInfo = None
    returnDic = {}

    Loft = cmds.createNode("loft", n = LoftName)
    cmds.connectAttr( "{}.outputCurve" .format(startCFME ) , "{}.inputCurve[0]" .format(Loft), f=1)
    cmds.connectAttr( "{}.outputCurve" .format(endCFME ) , "{}.inputCurve[1]" .format(Loft),f=1)
    if not Names == "":
        SurFaceName = uniqueName(Names[3])
        SurFaceInfo = cmds.createNode("pointOnSurfaceInfo" , n = SurFaceName)
        #cmds.setAttr("{}.turnOnPercentage" .format(SurFaceInfo), 1)
        for x in "UV":
            cmds.setAttr(SurFaceInfo + ".parameter{}" .format(x) , 0.5)
        cmds.connectAttr("{}.outputSurface" .format(Loft), "{}.inputSurface" .format(SurFaceInfo) ,f =1 )


    returnDic = {
        "start_cfme" : startCFME,
        "end_cfme" : endCFME,
        "loft" : Loft,
        "posif" : SurFaceInfo
    }
    return returnDic

def getSurfaceUV(item , Surface , inputAttr = ".worldSpace[0]"):
    deposeMatrix = cmds.createNode("decomposeMatrix" , n = "{}_deposeMatrix" .format(item))
    closestPointOnSurface = cmds.createNode("closestPointOnSurface" , n = "{}_closestPointOnSurface" .format(item))
    cmds.connectAttr(item + ".worldMatrix[0]" , deposeMatrix + ".inputMatrix" , f =1)
    cmds.connectAttr(deposeMatrix + ".outputTranslate" , closestPointOnSurface + ".inPosition" , f =1)
    cmds.connectAttr(Surface + inputAttr ,closestPointOnSurface + ".inputSurface")
    
    getUV = []
    for x in "UV":
        getUV.append(cmds.getAttr(closestPointOnSurface + ".parameter{}" .format(x)))

    if getUV:
        cmds.delete(deposeMatrix , closestPointOnSurface)
    return getUV









selectEdges = cmds.ls(sl =1 ,fl =1 )
selectItem = cmds.ls(sl =1 ,o =1 , type = "transform")

nameformat = selectItem[-1]
nameData = [ "{}_start_curveFromMeshEdge".format(nameformat) ,
             "{}_end_curveFromMeshEdge".format(nameformat) ,
             "{}_startEnd_loft".format(nameformat) ,
             "{}_startEnd_surFace".format(nameformat)
             ]
data = create_pointOnSurface_from_meshEdge(selectEdges[0] , selectEdges[1] ,nameData )
surfaceShp = data["loft"]




parameterUV = getSurfaceUV(selectItem[0], surfaceShp , ".outputSurface")
rivetLoc = cmds.spaceLocator(n = "{}_rivet" .format(selectItem[0]))[0]

for i , axis in enumerate("UV"):
    cmds.setAttr("{}.parameter{}" .format(data["posif"] , axis) , parameterUV[i])
cmds.connectAttr(data["posif"] + ".position" , rivetLoc + ".translate" , f =1)


search = re.search(r"(.+)_(L|M|R)")
if search:
    matchs = search.groups(1)
    if matchs[-1] == "R":
        cmds.setAttr(rivetLoc + ".scaleX" , -1)



###사용 방법
# 작업전 필수 사항
# 1. 리벳을 붙힐 오브젝트를 복사 (중복이름없이 처리)
# 2. 복사한 오브젝트의 해당되는 컨트롤러 위치에서 가까운 엣지 2개를 선택
# 3. shift + select로 컨트롤러를 선택
# 4. 스크립트 실행 




























