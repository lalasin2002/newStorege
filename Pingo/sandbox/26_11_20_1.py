# -*- coding: utf-8 -*-
import maya.cmds as cmds
import maya.mel as mel
import maya.api.OpenMaya as om
import re



def get_vtxCenter_sequence_point(input_firstVtxs , conversionTuple=True):
    """
    시작 버텍스에서 인접 버텍스를 단계적으로 탐색하고,
    각 단계의 버텍스 중심 위치를 반환합니다.

    Args:
        input_firstVtxs  (list): 시작 버텍스 리스트.
        conversionTuple (bool): True면 tuple, False면 list 반환.

    Returns:
        list: 각 버텍스 그룹의 World Position.
    """

    firstVtxs = cmds.ls(input_firstVtxs, fl=True, long=True)


    if not firstVtxs:
        return []

    pattern = r"^(.*)\.vtx\[(\d+)\]$"
    mesh_name = None
    mesh_shape = None
    start_id = set()

    for vtx in firstVtxs:
        #print (match.group())
        match = re.match(pattern, vtx)

        if not match:
            raise ValueError(u"> get_vtxCenter_sequence_point : {} 은 버텍스가 아닙니다.".format(vtx))
        
        current_mesh = match.group(1) #mesh 이름만 떼오기
        if mesh_name is None:
            mesh_name = current_mesh

        if not mesh_name == current_mesh:
            raise ValueError(u"> get_vtxCenter_sequence_point : 서로 다른 Mesh의 Vertex가 선택되었습니다.")

        start_id.add( int(match.group(2))) #인덱스 넘버만 떼오기

    if cmds.nodeType(mesh_name) == "mesh": #메쉬가 맞는지 검증
        mesh_shape = mesh_name
    else:
        shapes = cmds.listRelatives(mesh_name , s=1 , ni=1 ,typ= "mesh" , fullPath = True) or []
        # ni - noIntermediate : 중간 객체 탐색여부

        if not shapes:
            raise ValueError("> get_vtxCenter_sequence_point : {} mesh shape이 없습니다." .format(mesh_name))

        mesh_shape =shapes[0]

    selection = om.MSelectionList()
    selection.add(mesh_shape)
    dagPath = selection.getDagPath(0) #0 은 그 리스트의 인덱스
    # MDagPath는 Maya의 계층 구조에서 특정 오브젝트까지 도달하는 경로를 나타내는 객체

    meshFn = om.MFnMesh(dagPath) 
    # MFnMesh -> Mesh Function Set()
    # Mesh의 버텍스, 엣지, 폴리곤 등의 정보를 조회하거나 수정할 수 있는 기능을 제공하는 클래스

    vertexIt = om.MItMeshVertex(dagPath)
    # MItMeshVertex -> Mesh Vertex Iterator
    # 메쉬의 버텍스를 하나씩 탐색하기 위한 클래스

    # MFnMesh : 메쉬 전체의 좌표, 폴리곤, 엣지 등 데이터 조회 및 수정
    # vertexIt : 메쉬의 특정 버텍스를 지정하여 그 버텍스의 정보와 연결 관계 조사


    points = meshFn.getPoints(om.MSpace.kWorld)
    # 메쉬에 존재하는 모든 버텍스의 월드 좌표를 한 번에 가져옵니다.
    # print시
    # [maya.api.OpenMaya.MPoint(-709.92022705078125, 2325.03369140625, 87.55338287353515625, 1), maya.api.OpenMaya.MPoint(-662.2235107421875,...]
    # World Space Vertex Positions

    result = []
    current = set(start_id)
    visited = set(start_id)
    
    while current:
        center = om.MVector()

        for index in current:
            point = points[index] # pos = cmds.pointPosition("pCube1.vtx[index]", world=True) 와 같음
            #print (point) #x y z w
            center += om.MVector(point.x, point.y, point.z)
        center = center / float(len(current))
        pos = (center.x, center.y, center.z)

        if conversionTuple:
            result.append(pos)
        else:
            result.append(list(pos))

        next_vtxs = set()
        #vertexIt = om.MItMeshVertex(dagPath)
        for index in current:
            vertexIt.setIndex(index) #조사할 vtx index 설정
            connected = vertexIt.getConnectedVertices() # 그 버텍스와 엣지로 연결된 버텍스 번호 
            next_vtxs.update(connected)

        
        current = next_vtxs - visited
        visited.update(current)



    return result



    




    #lengthCount = selection.length()
    
    #print ( "selection.getSelectionStrings()-" ,selection.getSelectionStrings())
    #print ( "selection.length()-", lengthCount)
    #print ( "selection.getDagPath(0)-", dagPath)




get_vtxCenter_sequence_point(cmds.ls(fl =1,sl =1))
