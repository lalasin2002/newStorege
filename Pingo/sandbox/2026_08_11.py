# -*- coding: utf-8 -*-
import maya.cmds as cmds

list = ['LF_Leg_ScaleDefault', 'LC_Leg_ScaleDefault', 'LB_Leg_ScaleDefault', 'RF_Leg_ScaleDefault', 'RC_Leg_ScaleDefault', 'RB_Leg_ScaleDefault']

target ="anim_globalMove03"


for x in list:
    cmds.scaleConstraint(target, x, mo=1, weight=1)