# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import maya.api.OpenMaya as om
import maya.cmds as cmds
import os,sys ,re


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



selects = cmds.ls(sl =1)

names = []
for x in selects:
    search = re.search(r"([L:M:R]_)([a-zA-Z]+)([0-9]?)" ,x)
    if search:
        match_string = search.groups()
        names.append( (match_string[0]  ,match_string[1] ))




nodeName_field = "{ax}{main}_{sub}" .format(
    ax = names[0][0],
    main = names[0][1],
    sub = names[1][1]
)
multMatrixSetup = setup_multMarix(nodeName_field + "_Ik_multMatrix")


getOffsetMatrix = multMatrixSetup.getOffsetMatrix(selects[0] + ".worldMatrix[0]" , selects[1] + ".worldInverseMatrix[0]")

node = multMatrixSetup.createNode()
node = cmds.setAttr(node + ".matrixIn[0]" , *getOffsetMatrix , type = "matrix")
cmds.connectAttr(selects[1] + ".worldMatrix[0]" , node + ".matrixIn[1]" , f =1)

