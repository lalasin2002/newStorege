import maya.cmds as cmds
import maya.mel as mel
import os, time, shutil
import maya.api.OpenMaya as om

class setup_multMarix():
    def __init__(self , names = None):
        try:
            self.string_type = basestring
        except NameError:
            self.string_type = str
        self.logs= ""
        self.creatNodeFlags = {}
        self.date = {}
        self.current_multMatrix = None
        self.current_decompose = None
        self.names = names 
        '''
        self.defaultValuePlan = { 
                                    "setAttr": {},
                                    "source" :  {},
                                  "destination" : {},
                                 }
        '''


        self.setName(self.names)

        

    def setName(self, names = None , log = False):
        self.names = names
        setFlag = {}
        if isinstance(self.names ,self.string_type ):
            setFlag = {"name" : self.names}
        self.creatNodeFlags.update(setFlag)
        if log:
            self.logs += "> setup_multMarix.setName : {}\n" .format(self.names)

    def createNode(self , names = None):
        if names and isinstance(names ,self.string_type ):
            self.setName(names)

        node = cmds.createNode("multMatrix" , **self.creatNodeFlags)
        self.current_multMatrix = node 
        return node 

    def getOffsetMatrix(self, target_and_attr , inverseTarget_and_attr  ):
        exists = [target_and_attr , inverseTarget_and_attr]
        for item in exists:
            if not cmds.objExists(item):
                raise ValueError("> setup_multMarix.getOffsetMatrix : Object or attribute does not exist: {}".format(item))

        targetValue_matrix = cmds.getAttr(target_and_attr)
        inverseTargetValue_matrix = cmds.getAttr(inverseTarget_and_attr)

        targetMatrix = om.MMatrix(targetValue_matrix)
        inverseMatrix = om.MMatrix(inverseTargetValue_matrix)

        offsetMatrix = targetMatrix * inverseMatrix

        return list(offsetMatrix)


        






#test
make =setup_multMarix()

getM = make.getOffsetMatrix("L_ankle_matrixElement.worldMatrix[0]" , "L_ankleIk_PV_matrixStatic.worldInverseMatrix[0]")
node = make.createNode("L_hipPV_ankle_multMatrix222")
cmds.setAttr(node + ".matrixIn[0]" , getM , type = "matrix")
        
        

            

        






