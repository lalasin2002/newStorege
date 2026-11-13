# -*- coding: utf-8 -*-
import maya.cmds as cmds
import re , pprint ,copy , os


class transformKeep():
    def __init__(self ):

        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str
        self.workDict = {}
        self.detailDict = {
            "translate" : None,
            "rotate" : None,
            "scale" : None,
            "shear" : None,
            "rotatePivot" : None,
            "scalePivot" : None,
            "rotatePivotTranslate" : None,
            "scalePivotTranslate" : None,
            "parent" : None,
            "connections" : None,
            "origPath" : None,
            "nameSpace" : None,
            "fileExt" : None
        }

        self.extTask = [
            (".ma" , "mayaAscii"),
            (".mb" , "mayaBinary")
        ]


    def setTarget(self , target):
        methodName = "setTarget"
        self._checkExist(target, methodName)
        data = self.detailDict.copy()
        self.workDict[target] = data


    def getOrigObjectPath(self , target , nameSpace = None):
        methodName = "getOrigObjectPath"
        insertPath = None
        path = None
        ext = None
        self._checkExist(target , methodName)
        if target not in self.workDict:
            raise ValueError("> transformKeep.{} : 작업 계획에 '{}' 오브젝트가 존재하지 않습니다.".format(methodName, target))
        if nameSpace and not isinstance(nameSpace , self.string_type):
            raise ValueError("> transformKeep.{} : nameSpace는 문자열 이어야합니다.".format(methodName))

        isPathAttr = cmds.attributeQuery('origObjectPath' , node = target , ex =1)
        if isPathAttr:
            path = cmds.getAttr(target + ".origObjectPath" )
        else:
            print ("> transformKeep.{} : {}.origObjectPath 가 존재하지않습니다." .format(methodName , target))

        check , path = self._checkPath(path )

        if check:
            insertPath = path
            fileExt = os.path.splitext(path)[1]
            count = 0 
            for shortExt , fullExt in self.extTask:
                if shortExt == fileExt:
                    ext = self.extTask[count]
                    break
                count +=1

        else:
            insertPath = None

        updateDict = {
            "origPath" : insertPath,
            "nameSpace" : nameSpace,
            "fileExt" : ext
        }
        self.workDict[target].update(updateDict)

        


    def getDataFromTarget(self , target):
        methodName = "getDataFromTarget"
        self._checkExist(target, methodName)
        
    

        if target not in self.workDict:
            raise ValueError("> transformKeep.{} : 작업 계획에 '{}' 오브젝트가 존재하지 않습니다.".format(methodName, target))

        connections = cmds.listConnections(target, s=True, d=False, p=True, c=True) or []
        sourceData = []
        if connections and len(connections) > 0:
            for i in range(0, len(connections), 2):
                source = connections[i]
                destination = connections[i + 1]
                sourceData.append((source, destination))


        getTranslate = cmds.getAttr(target + ".translate")[0] or None
        getRotate = cmds.getAttr(target + ".rotate")[0] or None
        getScale = cmds.getAttr(target + ".scale")[0] or None
        getShear = cmds.getAttr(target + ".shear")[0] or None
        getRotatePivot = cmds.getAttr(target + ".rotatePivot")[0] or None
        getScalePivot = cmds.getAttr(target + ".scalePivot")[0] or None
        getRotatePivotTranslate = cmds.getAttr(target + ".rotatePivotTranslate")[0] or None
        getScalePivotTranslate = cmds.getAttr(target + ".scalePivotTranslate")[0] or None
        getParent =None

        isParent = cmds.listRelatives(target , parent = True ,f =1) or []
        if isParent:
            getParent = isParent[0]

        updateDict = self.detailDict.copy()
        updateDict.update({
            "translate" : getTranslate,
            "rotate" : getRotate,
            "scale" : getScale,
            "shear" : getShear,
            "rotatePivot" : getRotatePivot,
            "scalePivot" : getScalePivot,
            "rotatePivotTranslate" : getRotatePivotTranslate,
            "scalePivotTranslate" : getScalePivotTranslate,
            "parent" : getParent,
            "connections" : sourceData

        })
        self.workDict[target] = updateDict

    def setTodefault(self , target):
        methodName = "setTodefault"
        self._checkExist(target, methodName)

        if target not in self.workDict:
            raise ValueError("> transformKeep.{} : 작업 계획에 '{}' 오브젝트가 존재하지 않습니다.".format(methodName, target))


        sourceData = self.workDict[target].get("connections") or []
        parent = self.workDict[target].get("parent")
        if parent:
            try:
                cmds.parent(target , w = 1)
            except Exception as e:
                print ("> transformKeep.{} : '{}' 오브젝트를 월드로 설정할 수 없습니다. 오류 내용: \n{}".format(methodName, target , e))

        if sourceData and len(sourceData) > 0:
            for source , destination in sourceData:
                try:
                    cmds.disconnectAttr(source , destination)
                except Exception as e:
                    print ("> transformKeep.{} : '{}' 오브젝트의 '{}' 속성을 초기화할 수 없습니다. 오류 내용: \n{}".format(methodName, target , attr , e))

        for attr in ["translate" , "rotate"  , "shear" , "rotatePivot" , "scalePivot" , "rotatePivotTranslate" , "scalePivotTranslate"]:
            try:
                cmds.setAttr(target + "." + attr , (0,0,0) , type = "double3")
            except Exception as e:
                print ("> transformKeep.{} : '{}' 오브젝트의 '{}' 속성을 초기화할 수 없습니다. 오류 내용: \n{}".format(methodName, target , attr , e))


        cmds.setAttr(target + ".scale" , (1,1,1) , type = "double3")

    def importFile(self , target):
        methodName = "importFile"
        self._checkExist(target , methodName)
        if target not in self.workDict:
            raise ValueError("> transformKeep.{} : 작업 계획에 '{}' 오브젝트가 존재하지 않습니다.".format(methodName, target))

        path = self.workDict[target].get("origPath")
        nameSpace = self.workDict[target].get("nameSpace")
        fileExtData = self.workDict[target].get("fileExt")
        parentDag = self.workDict[target].get("parent")


        extType = None
        importNodes = None
        
        if fileExtData:
            extType = fileExtData[1]
        #if nameSpace:
        #    nameSpace = nameSpace


        checkPath , _ = self._checkPath(path , methodName )
        if checkPath:
            fileFlag = {
                "i" : 1,
                "type" : extType,
                "ignoreVersion" : 1,
                "ra" : True,
                "returnNewNodes" : True,
                "mergeNamespacesOnClash" : False,
                "options" : "v=0;",
                "pr" : 1,
                "namespace" : nameSpace
            }
            importNodes = cmds.file(path , **fileFlag )
            importNodes = [x for x in importNodes if cmds.nodeType(x) == "transform"]
            importNodes = [x for x in importNodes if not cmds.listRelatives(x, parent=True)]
            print ("importNode" , importNodes)
            cmds.refresh()


        if parentDag and importNodes:
            parentResult = cmds.parent(importNodes[0] , parentDag)
            importNodes = cmds.ls(parentResult[0], long=True)



        if importNodes:
            return importNodes
        else:
            return None




    def setToOrig(self , target):
        methodName = "setToOrig"
        self._checkExist(target, methodName)
        if target not in self.workDict:
            raise ValueError("> transformKeep.{} : 작업 계획에 '{}' 오브젝트가 존재하지 않습니다.".format(methodName, target))

        data = self.workDict[target]
        parent = data.get("parent")
        if parent:
            cmds.parent(target , parent)
        cmds.setAttr(target + ".translate" , *data.get("translate") , type = "double3")
        cmds.setAttr(target + ".rotate" , *data.get("rotate") , type = "double3")
        cmds.setAttr(target + ".scale" , *data.get("scale") , type ="double3")
        cmds.setAttr(target + ".shear" , *data.get("shear") , type = "double3")
        cmds.setAttr(target + ".rotatePivot" , *data.get("rotatePivot") , type = "double3")
        cmds.setAttr(target + ".scalePivot" , *data.get("scalePivot") , type = "double3")
        cmds.setAttr(target + ".rotatePivotTranslate" , *data.get("rotatePivotTranslate") , type = "double3")
        cmds.setAttr(target + ".scalePivotTranslate" , *data.get("scalePivotTranslate") , type = "double3")

        sourceData = data.get("connections") or []
        if sourceData and len(sourceData) > 0:
            for source , destination in sourceData:
                try:
                    cmds.connectAttr(source , destination , f = 1)
                except Exception as e:
                    print ("> transformKeep.{} : '{}' 오브젝트의 '{}' 속성을 복원할 수 없습니다. 오류 내용: \n{}".format(methodName, target , attr , e))

    def setToOther(self , target , other):
        methodName = "setToOther"
        self._checkExist(target, methodName)
        self._checkExist(other, methodName)
        if target not in self.workDict:
            raise ValueError("> transformKeep.{} : 작업 계획에 '{}' 오브젝트가 존재하지 않습니다.".format(methodName, target))


        #-----------------------------------------define-----------------------------------------#
        currentParent = cmds.listRelatives(other, parent=True, fullPath=True) or []
        currentParent = currentParent[0] if currentParent else None
        data = self.workDict[target]
        parent = data.get("parent")
        sourceData = data.get("connections") or []
        
        
        

        # -----------------------------------------setAttr-----------------------------------------#


        cmds.setAttr(other + ".translate" , *data.get("translate") , type = "double3")
        cmds.setAttr(other + ".rotate" , *data.get("rotate") , type = "double3")
        cmds.setAttr(other + ".scale" , *data.get("scale") , type ="double3")
        cmds.setAttr(other + ".shear" , *data.get("shear") , type = "double3")
        cmds.setAttr(other + ".rotatePivot" , *data.get("rotatePivot") , type = "double3")
        cmds.setAttr(other + ".scalePivot" , *data.get("scalePivot") , type = "double3")
        cmds.setAttr(other + ".rotatePivotTranslate" , *data.get("rotatePivotTranslate") , type = "double3")
        cmds.setAttr(other + ".scalePivotTranslate" , *data.get("scalePivotTranslate") , type = "double3")

        if parent != currentParent:
            if parent:
                other = cmds.parent(other, parent)[0]
            else:
                other = cmds.parent(other, world=True)[0]

        other = cmds.ls(other, long=True)[0]


        if sourceData and len(sourceData) > 0:
            for source , destination in sourceData:
                try:
                    attrName = destination.split(".", 1)[1]
                    otherAttr = "{}.{}".format(other, attrName)

                    cmds.connectAttr(source, otherAttr, f=True)

                except Exception as e:
                    print("> transformKeep.{} : {} -> {} 연결 실패: {}".format(    methodName, source, destination, e ))



    #-----------------------------------------------------build --------------------------------------#

    def defineObjects(self , nameSpace = None , fullpath = False):
        selects = cmds.ls(sl =1 , l = fullpath)
        for item in selects:
            self.setTarget(item)
            self.getDataFromTarget(item)
            self.getOrigObjectPath(item , nameSpace)


        printData = pprint.pformat(self.workDict , width= 80)
        return self.workDict , printData



    def build(self ):
        methodName = "build"
        if not self.workDict:
            raise ValueError("> transformKeep.build : 작업 계획이 존재하지 않습니다.")

        for target , data in  self.workDict.items():
            self._checkExist(target, methodName)
            importData = self.importFile(target)

            if importData and len(importData) >0:
                self.setToOther(target , importData[0])

                splitName = target.split("|")[-1]

                getName = self.uniqueName(splitName)
                if cmds.objExists(target):
                    cmds.delete(target)

                cmds.rename(importData[0] , getName)

            





    def removeNameSpace(self , name_string):
        if cmds.namespace(exists=name_string):
            cmds.namespace(removeNamespace=name_string, mergeNamespaceWithRoot=True)


            




    

    #-----------------------------------------helper-----------------------------------------#
    def _checkExist(self, target , methodName = None):
        if not isinstance(target, self.string_type):
            raise ValueError("> transformKeep.{} : target 는 문자열이어야합니다. ".format(methodName))
        if not cmds.objExists(target):
            raise ValueError("> transformKeep.{} : '{}' 오브젝트가 존재하지 않습니다.".format(methodName, target))


        
    def _checkPath (self , path_string ,  methodName = None):
        if not isinstance(path_string , self.string_type):
            raise ValueError("> transformKeep.{} : path_string 는 경로의 문자열 이어야합니다.")
        abs_path = os.path.abspath(path_string)
        isPath = os.path.exists(abs_path)
        if not isPath:
            print ("> transformKeep.{} : 현 드라이브에 경로의 파일이 존재하지않습니다. 경로 :\n{}" .format(methodName ,abs_path ))
            return None
        else:
            return True , abs_path

    def uniqueName(self, Name, maxLoop=2500):

        string_type = None
        try:
            string_type = basestring
        except NameError:
            string_type = str
            
        returnName = Name
        
        if isinstance(Name, string_type):
            # 숫자 추출을 위한 정규식
            isIntPattern = r"(.*?)([0-9]+)(.*?)$"
            isInt = re.search(isIntPattern, Name)
            
            if isInt:
                match_prefix = isInt.group(1)
                match_num = isInt.group(2)
                match_suffix = isInt.group(3)
                
                count = int(match_num)
                padding_length = len(match_num) # ★ 기존 숫자의 패딩 자릿수 저장
                
                formatName = match_prefix + "{}" + match_suffix
                
                for x in range(count, maxLoop + count):
                    formatted_num = str(x).zfill(padding_length) 
                    returnName = formatName.format(formatted_num)
                    
                    if not cmds.objExists(returnName):
                        break
            else:
                formatName = Name + "{}"
                for x in range(0, maxLoop):
                    formatted_num = str(x) if x > 0 else ""
                    returnName = formatName.format(formatted_num)
                    if not cmds.objExists(returnName):
                        break

        return returnName
        


def show():
    work = transformKeep()
    nameSpace = 'sceneOptimizeElement'
    _ , printData = work.defineObjects(nameSpace , True)

    work.build()



    work.removeNameSpace(nameSpace)




show()