import maya.cmds as cmds
import maya.mel as mel
import pprint , re , copy ,  math
import maya.api.OpenMaya as om

#['outerLid_L', 'outerLid_R', 'Lip_R', 'Lip_L', 'lowerLip_M', 'upperLip_M']
def insertGrp(target, names=[], match=True, keepParent=True):
    '''
    대상 오브젝트와 기존 부모 노드 사이에 지정된 이름의 새로운 그룹 계층을 순차적으로 끼워 넣습니다.

    Args:
        target (str): 그룹을 씌울 기존 자식 대상 오브젝트 이름.
        names (list, optional): 생성할 중간 그룹 노드들의 이름 리스트. 기본값은 [].
        match (bool, optional): 생성되는 새 그룹들의 트랜스폼을 target 오브젝트의 위치/회전에 맞출지 여부. 기본값은 True.
        keepParent (bool, optional): 기존 target의 부모 계층을 유지하여, 새로 만들어진 가장 상위 그룹을 그 부모 아래에 넣을지 여부. 기본값은 True.

    Returns:
        list: 새롭게 생성된 중간 그룹 노드들의 리스트.
    '''
    Groups = []
    isParent = None
    matrix = None
    
    if keepParent:
        isParent = cmds.listRelatives(target, p=1, fullPath=1)

    if match:
        matrix = cmds.xform(target, q=1, ws=1, m=1)
        
    child = None
    for x in names:
        if child is None:
            child = target 

        grp = cmds.createNode("transform", n=x)
        if matrix:
            cmds.xform(grp, ws=1, m=matrix)
            
        cmds.parent(child, grp)
        Groups.append(grp)
        child = grp

    if isParent:
        cmds.parent(Groups[-1], isParent[0])

    return Groups

#----

def getWorkList():
    selects = cmds.ls(sl =1)
    pattern = r"(outer|inner|upper|lower|corner)(Lip|Lid)([A-Za-z]?[0-9]?)_(L|R|M)$"

    matchs = []
    notMatchs = []

    for x in selects:
        match = re.search(pattern , x)
        if match:
            matchs.append(x)
        else:
            notMatchs.append(x)
    

    return matchs, notMatchs

def makeObject(workPlan):
    if not isinstance(workPlan , dict):
        raise ValueError("{} is not a dict, expected a dictionary.".format(workPlan))

    for ctrlName , data in workPlan.items():
        childData = data.get("childs")
        mainGroup = data.get( 'mainGroup')

        if not mainGroup:
            print (ctrlName ,mainGroup)
            continue
        if not childData:
            print (ctrlName , childData)
            continue

        if not cmds.objExists(mainGroup):
            mainGroup = cmds.createNode("transform" , n = mainGroup)





        existedData = None
        

        for childType , detailData in childData.items():
            groupData = detailData.get("groupData")
            setMatrixData = detailData.get("matrix")
            objectName = detailData.get('objectName')
            parentTarget = detailData.get('parentTarget')
            rootGroup = detailData.get('rootGroup')

            objectItem = objectName
            if not cmds.objExists(objectItem):
                objectItem = cmds.spaceLocator(n = objectName)[0]

            objectGroups = groupData
            if len(groupData)> 0:
                if not all(cmds.objExists(x) for x in groupData):
                    objectGroups = insertGrp(objectItem ,groupData )
                cmds.xform(objectGroups[-1] , ws =1 , m =  setMatrixData)
                
            try:
                cmds.parent(rootGroup ,parentTarget )
            except:
                pass







    




def work(scaleDefualt = True):
    workList , notMatchList = getWorkList()

    workPlan = {  }

    detailDict = {"objectName" : None ,
                "groupData" : [],
                "parentTarget" : None,
                "rootGroup" : None,
                "matrix" : None,
                }

    if workList:
        for  i , x in enumerate(workList):
            
            IsRivet = x + "_rivet"
            if not cmds.objExists(IsRivet):
                print ("---{} , {} rivet not exist---" .format(i, IsRivet))
                continue
            if not cmds.objExists(x):
                print ("---{} , {} object not exist---" .format(i, x))
                continue


            settingGroup = "{}_settingGroup" .format(x)
            toHalfName = "{}_toHalf" .format(x)
            fromRivetName = "{}_fromRivet" .format(x)
            fromHalfName = "{}_fromHalf" .format(x)
            connectStaticName = "{}_connectStatic" .format(x)

            wolks = [("toHalf" , toHalfName),( "fromRivet" , fromRivetName),( "fromHalfName" , fromHalfName) ]

            workPlan[x] = {"childs" : {} ,"mainGroup" : None }
            #workPlan["mainGroup"] = settingGroup

            getMatrix =[]
            for keyname , names in wolks:
                dictData = detailDict.copy()
                getMatrix = cmds.xform(x, q=1, ws=1, m=1)
                if scaleDefualt:
                    controlMatrix = om.MTransformationMatrix(om.MMatrix(getMatrix))
                    controlMatrix.setScale((1 ,1 , 1) , om.MSpace.kTransform)
                    getMatrix  = list(controlMatrix.asMatrix())


                grp = ["{}_group".format(names)] 
                dictData["objectName"] = names
                dictData["groupData"] = grp
                dictData["parentTarget"] = settingGroup
                dictData["rootGroup"] = grp[-1]
                dictData["matrix"] = getMatrix
                workPlan[x]["childs"][keyname] = dictData
                

            staticData = detailDict.copy()
            staticData["objectName"] = connectStaticName
            staticData["matrix"] = getMatrix
            staticData["parentTarget"] = settingGroup
            staticData["rootGroup"] = connectStaticName
            workPlan[x]["childs"]["connectStatic"] = staticData

            workPlan[x]["mainGroup"] = settingGroup

    makeObject(workPlan)
    #pprint.pprint(workPlan)
    for ctrlName  , data in workPlan.items():
        axis = None
        defaultName = None
        setValueBmd = 0.5
        search = re.search(r"(.+)_(L|R|M)" , ctrlName)

        if search:
            matchs = search.groups(1)
            axis = matchs[-1]
            defaultName = matchs[0]
        

        if axis is None or defaultName is None:
            continue

        #if axis == "R":
        #    setValueBmd = setValueBmd *-1


        rivet = "{}_rivet" .format(ctrlName)
        attachNode = "{}AttachMM_{}" .format(defaultName , axis)
        



        #makingObject
        mainGroup = data["mainGroup"]
        fromRivet = data["childs"]["fromRivet"]["objectName"]
        fromHalf = data["childs"][ "fromHalfName" ]["objectName"]
        toHalf = data["childs"]["toHalf"]["objectName"]
        connectStatic = data["childs"]["connectStatic"]["objectName"]

        #outerObject
        is_rivet = cmds.objExists(rivet)
        is_attachNode= cmds.objExists(attachNode)
        if not is_rivet:
            print ("{} : {} does not existed" .format(ctrlName , rivet))
            continue
        if not is_attachNode:
            print ("{} : {} does not existed" .format(ctrlName , attachNode))
            continue


        #deposeMatrix_connectMap
        deposeMatrix_connectMap = [ (".outputTranslate" , ".translate" ) ,
                                    (".outputRotate"    , ".rotate")     ,
                                    (".outputScale"     , ".scale")
        ]

        #createNode

        fromRivet_multMx = cmds.createNode("multMatrix" ,n =  "{}{}".format(fromRivet , "_multMatrix"))
        toHalf_multMx = cmds.createNode("multMatrix" ,n =  "{}{}".format(toHalf ,"_multMatrix"))

        fromRivet_decomposeMx = cmds.createNode("decomposeMatrix" , n = "{}{}" .format(fromRivet , "_decomposeMatrix"))
        #toHalf_decomposeMx = cmds.createNode("decomposeMatrix" , n = "{}{}" .format(toHalf , "_decomposeMatrix"))
        

        fromHalf_trans_md = cmds.createNode("multiplyDivide" , n = "{}{}".format(fromHalf , "_translate_multiplyDivide"))
        fromHalf_rotate_md = cmds.createNode("multiplyDivide" , n = "{}{}".format(fromHalf , "_rotate_multiplyDivide"))
        #correct_axis_md = cmds.createNode("multiplyDivide" , n = "{}{}".format(fromHalf , "_axis_multiplyDivide"))
        #addAttr

        isAttr = cmds.attributeQuery('inputBmd' , node = mainGroup , ex =1)
        connectBmdName= "{}.inputBmd".format(mainGroup)
        if not isAttr:
            cmds.addAttr(mainGroup, ln='inputBmd', defaultValue=setValueBmd, k=1 )


        


        #connect process
        
        cmds.connectAttr(fromRivet + ".worldMatrix[0]" , fromRivet_multMx +  ".matrixIn[0]" ,f=1 )
        cmds.connectAttr(toHalf + ".worldMatrix[0]" , toHalf_multMx +  ".matrixIn[0]" ,f=1 )

        cmds.connectAttr(fromRivet_multMx +  ".matrixSum " , fromRivet_decomposeMx + ".inputMatrix" ,f=1)
        
        for sourceAttr , destinationAttr in deposeMatrix_connectMap:
            cmds.connectAttr(fromRivet_decomposeMx + sourceAttr  , connectStatic + destinationAttr , f=1)


        for ax in "XYZ":
            cmds.connectAttr(connectBmdName ,fromHalf_trans_md + ".input2{}" .format(ax) ,f=1 )
            cmds.connectAttr(connectBmdName ,fromHalf_rotate_md + ".input2{}" .format(ax) ,f=1 )

            #cmds.setAttr(correct_axis_md + ".input2{}" .format(ax) , 1)
            #if ax == "Z" and axis == "R":
            #    cmds.setAttr(correct_axis_md + ".input2{}" .format(ax) , -1)

            #cmds.connectAttr(connectBmdName  , correct_axis_md + ".input1{}" .format(ax) , f=1)


            #cmds.connectAttr(correct_axis_md + ".output{}" .format(ax) , fromHalf_trans_md + ".input2{}".format(ax) , f=1)


            cmds.connectAttr(fromHalf + ".translate{}" .format(ax) , fromHalf_trans_md + ".input1{}".format(ax) , f=1)
            cmds.connectAttr(fromHalf + ".rotate{}" .format(ax) , fromHalf_rotate_md + ".input1{}".format(ax) , f=1)

            cmds.connectAttr(fromHalf_trans_md + ".output{}" .format(ax) , toHalf + ".translate{}".format(ax) , f=1)
            cmds.connectAttr(fromHalf_rotate_md + ".output{}" .format(ax) , toHalf + ".rotate{}".format(ax) , f=1)

        cmds.pointConstraint(rivet , fromRivet , mo =1)
        cmds.pointConstraint(connectStatic , fromHalf , mo =1)
        cmds.orientConstraint(connectStatic , fromHalf , mo =1)
        cmds.orientConstraint(rivet , fromRivet , mo =1)

        #for ax in "XYZ":
        #    getRot = cmds.getAttr(fromHalf + ".rotate{}" .format(ax))
        #    cmds.setAttr( orientConstraint + ".offset{}" .format(ax) , -getRot)

        

        cmds.connectAttr(toHalf + ".matrix" , attachNode + ".matrixIn[3]")

        #cmds.connectAttr(toHalf_multMx +  ".matrixSum " , fromRivet_decomposeMx + ".inputMatrix" ,f=1)









            
    


        
work(False)





        
        
