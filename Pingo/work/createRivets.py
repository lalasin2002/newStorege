import maya.cmds as cmds
import maya.mel as mel



def create_foli(Name , Geo = None , ParameterUV = (0.5 , 0.5)): #2025
    """
    지오메트리(메쉬 또는 NURBS 서피스)에 부착되는 폴리클(Follicle) 노드를 생성합니다.

    이 함수는 지정된 UV 좌표에 폴리클을 생성하고, 이를 대상 지오메트리에 연결하여
    지오메트리가 변형될 때 폴리클이 표면을 따라 움직이도록 합니다.
    폴리클은 주로 헤어, 리깅, 오브젝트 부착 등에 사용됩니다.

    Args:
        Name (str): 생성될 폴리클의 기본 이름.
        Geo (str, optional): 폴리클을 부착할 대상 지오메트리(메쉬 또는 NURBS 서피스)의 이름.
                             None이면 연결 없이 폴리클만 생성됩니다. 기본값은 None.
        ParameterUV (tuple or list, optional):
            폴리클이 위치할 서피스의 UV 좌표. (U, V) 형식으로 제공합니다.
            값의 범위는 일반적으로 0.0에서 1.0 사이입니다. 기본값은 (0.5, 0.5) (중앙).

    Returns:
        list: [폴리클 트랜스폼 노드 이름, 폴리클 쉐잎 노드 이름] 리스트.
    """
    FoliShp = cmds.createNode( "follicle", n = Name + "Shape" )
    FoliTransForm = cmds.listRelatives(FoliShp , p = 1 , type= "transform")[0]
    FoliTransForm = cmds.rename(FoliTransForm, Name)
    returnList = [FoliTransForm ,  FoliShp]

    cmds.connectAttr("{}.outTranslate" .format(FoliShp) , "{}.translate".format(FoliTransForm) , f=1)
    cmds.connectAttr("{}.outRotate" .format(FoliShp) , "{}.rotate".format(FoliTransForm) , f=1)
    Shp = None
    OutputAttr = ".outMesh"
    InputAttr = ".inputMesh"

    # 지오메트리가 제공되었는지 확인
    if Geo and cmds.objExists(Geo):
        # 입력된 지오메트리의 쉐잎 노드를 찾음
        if cmds.objectType(Geo) == "transform":
            Shp = cmds.listRelatives(Geo , s =1 )[0]
        else:
            Shp = Geo # 이미 쉐잎 노드일 경우
        
        # 지오메트리 타입에 따라 연결할 속성을 결정 (NURBS 또는 메쉬)
        if cmds.objectType(Shp) == "nurbsSurface":
            OutputAttr = ".local"
            InputAttr = ".inputSurface"
        
        # 지오메트리의 아웃풋과 월드 매트릭스를 폴리클에 연결
        cmds.connectAttr("{}{}" .format(Geo , OutputAttr) , "{}{}" .format(FoliShp , InputAttr) ,f =1)
        cmds.connectAttr("{}.worldMatrix[0]" .format(Geo ) , "{}.inputWorldMatrix" .format(FoliShp ) ,f =1)
        
    # 파라미터 UV 값 설정
    for  i, Axis in enumerate("UV"):
        cmds.setAttr("{}.parameter{}" .format(FoliShp , Axis) , ParameterUV[i])
        
    return returnList


def getParamMash(item , mesh):
    decompose = cmds.createNode("decomposeMatrix")
    closet = cmds.createNode("closestPointOnMesh")
    cmds.connectAttr( mesh + ".worldMesh[0]" , closet + ".inMesh" ,f =1)
    cmds.connectAttr(item + ".worldMatrix[0]" ,decompose   + ".inputMatrix" ,f =1 )
    cmds.connectAttr(decompose  + ".outputTranslate" , closet  + ".inPosition" ,f =1)
    
    getUV = []
    for x in "UV":
        getUV.append(cmds.getAttr(closet + ".parameter{}" .format(x) ))
    try:

        cmds.delete(closet )
    except:
        pass
    try:
        cmds.delete(decompose)
    except:
        pass
    
    
    return getUV
    
    
selects = cmds.ls(sl=1)
shp = "follow_meshShape"
foliGrp = cmds.createNode("transform" , n = "follicles")
rivetGrp = cmds.createNode("transform" , n = "rivets")

for x in selects:
    loc = cmds.spaceLocator(n = x + "_rivet")[0]
    parameterUV = tuple(getParamMash(x , shp))
    follicleData = create_foli(x +"_foli" , shp , parameterUV)
    cmds.parentConstraint(  follicleData[0] , loc  , mo=0 )
    
    cmds.parent(loc , rivetGrp)
    cmds.parent(follicleData[0] ,foliGrp  )
    
    
    
    
    