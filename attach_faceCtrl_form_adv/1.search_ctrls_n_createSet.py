# -*- coding: utf-8 -*-

import maya.cmds as cmds
import maya.mel as mel
import maya.OpenMaya as om
from collections import OrderedDict
import re

list = ['innerLid_L',
 'innerLid_R',
 'outerLid_L',
 'outerLid_R',
 'upperLid_L',
 'upperLid_R',
 'lowerLid_L',
 'lowerLid_R',
 'Lip_R',
 'Lip_L',
 'lowerLip_M',
 'upperLip_M',
 'upperLid2_L',
 'upperLid2_R',
 'upperLid3_L',
 'upperLid3_R',
 'upperLid4_L',
 'upperLid4_R',
 'lowerLid4_L',
 'lowerLid4_R',
 'lowerLid3_L',
 'lowerLid3_R',
 'lowerLid2_L',
 'lowerLid2_R',
 'lowerLid1_L',
 'lowerLid1_R',
 'upperLid1_L',
 'upperLid1_R',
 'lowerLipC_L',
 'lowerLipB_L',
 'lowerLipA_L',
 'lowerLipC_R',
 'lowerLipB_R',
 'lowerLipA_R',
 'upperLipC_L',
 'upperLipB_L',
 'upperLipA_L',
 'upperLipC_R',
 'upperLipB_R',
 'upperLipA_R',
 'cornerLip_L',
 'cornerLip_R']


existing = []
notExisting = []
for x in list:
    if cmds.objExists(x):
        existing.append(x)
    else:
        notExisting.append(x)


newSet = cmds.sets(existing , n = "faceCtrlSet")


print ("---Existing Ctrl")
for ctrl in existing:
    print (ctrl)
print ("---Not Existing Ctrl")
for ctrl in notExisting:
    print (ctrl)

