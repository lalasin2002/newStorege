# -*- coding: utf-8 -*-
import maya.cmds as cmds
import maya.api.OpenMaya as om
import pprint ,json


def getUnknownPlugIns():
    unknown_plugins = cmds.unknownPlugin(q=True, list=True) or []
    return unknown_plugins

def isPlugIn(plugIn):
    '''
    -plugIn : 플러그인 이름
    -플러그인 존재여부 확인
    '''
    if plugIn in getUnknownPlugIns():
        return True
    else:
        return False





def isDag(node_name):
    '''
    주어진 노드가 DAG(Directed Acyclic Graph) 노드인지, 즉 씬 뷰에 존재하는 오브젝트인지 판별합니다.

    Args:
        node_name (str): 판별할 마야 노드의 이름.

    Returns:
        bool: DAG 노드이면 True, 아니면 False.

    Example:
        >>> result = isDag("pCube1")
    '''
    if not cmds.objExists(node_name):
        print("Warning: '{}' 오브젝트가 존재하지 않습니다.".format(node_name))
        return False
        
    inherited_types = cmds.nodeType(node_name, inherited=True)
    
    return "dagNode" in inherited_types


def getInfo_unknownPlugIns(plugIn):
    if not isPlugIn(plugIn):
        print (">> {} 은 존재하지않은 unknownPlugIn 입니다.".format(plugIn) )
        return
    plugInfoData_temp = {
                        "version" : None,
                        "nodeTypes" : [],
                        "dataTypes" : []
                        }
    plugInfoData_temp["version"] = cmds.unknownPlugin(plugIn, q=True, version=True)
    plugInfoData_temp["nodeTypes"] = cmds.unknownPlugin(plugIn, q=True, nodeTypes=True) or []
    plugInfoData_temp["dataTypes"] = cmds.unknownPlugin(plugIn, q=True, dataTypes=True) or []

    return plugInfoData_temp


def getNode_unknownPlugIns(node , checks = ["unknown", "unknownDag", "unknownTransform"]):

    if not cmds.objExists(node):
        print (">> {} 는 존재하지않습니다." .format(node))
        return None

    nodeType = cmds.nodeType(node)
    if nodeType not in checks:
        print (">> {} 은 검색리스트에 포함되어있지않습니다. 검색 리스트 : {}" .format(node , checks) )
        return None

    node_temp = {
        "mayaType": nodeType,
        "realType": None,
        "plugIn": None, 
        "source_connections": [],
        "destination_connections": [],
        "parent": None,
        "children": [],
        "referenced": False
    }

    node_temp["realType"] = cmds.unknownNode(node , q =True , realClassName = True)
    node_temp["source_connections"] = cmds.listConnections(node, s =True , d = False) or []
    node_temp["destination_connections"] = cmds.listConnections(node, s =False , d = True) or []
    node_temp["plugIn"] = cmds.unknownNode(node,q=True,plugin=True)
    if isDag(node):
        parent = cmds.listRelatives(node , p=True , fullpath = True) or []
        child = cmds.listRelatives(node , c=True , fullPath = True) or []

        node_temp["parent"] = parent[0] if parent else None
        node_temp["children"] = child if child else []

    node_temp["referenced"] = cmds.referenceQuery(node , isNodeReferenced = True)

    return node_temp


def getSceneUsage_unknownPlugIns(plugIn):
    if not isPlugIn(plugIn):
        print (">> {} 은 존재하지않은 unknownPlugIn 입니다.".format(plugIn) )
        return

    
    # dataTypes는 실제 Scene 사용 정보가 아니므로 sceneUsage에서 제외
    sceneUsage_temp = {
                        "nodes" : {}
                        }

    unknownTypes = ["unknown", "unknownDag", "unknownTransform"]
    unknownNodes = []

    for nodeType in unknownTypes:
        unknownNodes.extend(
            cmds.ls(type=nodeType) or []
        )

    for node in unknownNodes:
        try:
            sourcePlugIn = cmds.unknownNode(
                node,
                q=True,
                plugin=True
            )
        except RuntimeError:
            continue

        if sourcePlugIn != plugIn:
            continue

        node_info = getNode_unknownPlugIns(node)

        if node_info:
            sceneUsage_temp["nodes"][node] = node_info

    return sceneUsage_temp

def isRemovable_unknownNode(nodeData):

    # Reference에서 들어온 node
    if nodeData.get("referenced", False):
        return False

    # Input connection 존재
    if nodeData.get("source_connections", []):
        return False

    # Output connection 존재
    if nodeData.get("destination_connections", []):
        return False

    # DAG parent 존재
    if nodeData.get("parent"):
        return False

    # DAG child 존재
    if nodeData.get("children", []):
        return False

    return True

    
def getStatus_unknownPlugIns(plugIn, sceneUsageData=None, plugInfoData=None):
    if not isPlugIn(plugIn):
        print (">> {} 은 존재하지않은 unknownPlugIn 입니다.".format(plugIn) )
        return

    status_temp = {
                    "used" : None,
                    "removable" : None,
                    "reason" : []
                    }

    if sceneUsageData is None:
        sceneUsageData = getSceneUsage_unknownPlugIns(plugIn)
    if plugInfoData is None:
        plugInfoData = getInfo_unknownPlugIns(plugIn)

    
    nodes = sceneUsageData.get("nodes", {})
    dataTypes = plugInfoData.get("dataTypes", [])


    if not nodes:
        if dataTypes:
            status_temp["used"] = None
            status_temp["removable"] = None

            status_temp["reason"].append(
                u"unknown node는 없지만 dataType 정보가 존재하여 삭제 여부를 판단할 수 없습니다."
            )

        else:
            status_temp["used"] = False
            status_temp["removable"] = True

            status_temp["reason"].append(
                u"해당 plugIn의 unknown node 및 dataType 정보가 존재하지 않습니다."
            )

        return status_temp


    status_temp["used"] = True
    nonRemovableNodes = []

    for node, nodeData in nodes.items():

        if not isRemovable_unknownNode(nodeData):
            nonRemovableNodes.append(node)

    if nonRemovableNodes:
        status_temp["removable"] = False
        status_temp["reason"].append(
            u"삭제하기 어려운 unknown node가 존재합니다."
        )
        status_temp["reason"].append(
            u"Nodes : {}".format(nonRemovableNodes)
        )
    else:

        status_temp["removable"] = True
        status_temp["reason"].append(
            u"모든 unknown node가 Scene에서 고립되어 있습니다."
        )


    return status_temp


def getData_unknownPlugIns(plugIn):
    if not isPlugIn(plugIn):
        print (">> {} 은 존재하지않은 unknownPlugIn 입니다.".format(plugIn) )
        return

    
    search_date = { 
                    "plugInfo" : None,
                    "sceneUsage" : None,
                    "status" : None
                    }

    plugInfoData = getInfo_unknownPlugIns(plugIn)
    sceneUsageData = getSceneUsage_unknownPlugIns(plugIn)


    statusData = getStatus_unknownPlugIns(
        plugIn,
        sceneUsageData=sceneUsageData,
        plugInfoData=plugInfoData
    )

    if plugInfoData:
        search_date["plugInfo"] = plugInfoData
    if sceneUsageData:
        search_date["sceneUsage"] = sceneUsageData
    if statusData:
        search_date["status"] = statusData

    return search_date



def searchRun():

    print_str = ""
    plugins = getUnknownPlugIns()
    
    total_data = {}
    
    for plug in plugins:
        data = getData_unknownPlugIns(plug)
        total_data[plug] = data
    
    
    print_str += "__"*20 + u"unknown_plugIn_data" + "__"*20 + "\n"
    print_str += "\n"
    print_str += json.dumps(
        total_data,
        indent=4,
        ensure_ascii=False
    )
    print_str += "\n"
    print_str += "__"*40 + "\n"
    
    
    delete_list = []

    
    for plug, data in total_data.items():
        check = data["status"]["removable"]
        if check:
            delete_list.append(plug)
    
        print_str += ">> {} : removable {}\n".format(
            plug,
            check
        )
    
    
    print_str += "\n"
    print_str += "delete_list : {}\n".format(delete_list)
    
    return  delete_list, total_data , print_str




def show():
    deletes, data ,print_str = searchRun()
    print (print_str)
    for plugIn in deletes:
        nodeData = data[plugIn]["sceneUsage"]["nodes"]
        unknownNodes = list(nodeData.keys())
        
        if unknownNodes:
            cmds.delete(unknownNodes)
            print(u">> {} : unknown nodes 삭제 {}".format( plugIn,unknownNodes))

        try:
            cmds.unknownPlugin(plugIn,remove=True)

            print(u">> {} : unknownPlugIn 제거 완료".format( plugIn))

        except RuntimeError as error:

            print(u">> {} : unknownPlugIn 제거 실패".format( plugIn))
            print(u">> {}".format(error))
        
        
        
    
    