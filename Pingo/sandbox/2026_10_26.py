# -*- coding: utf-8 -*-
import maya.cmds as cmds

class SetDrivenKey:
    def __init__(self):
        self.relationships = []
    
    def addDriven(self, driver_attr, driver_value, driven_attr, driven_value):
        '''
        -driver_attr : 드라이버 + Attr\n
        -driver_value : 드라이버 값\n
        -driven_attr : 드라이븐 + Attr\n
        driven_value : 드라이븐 값\n
        '''
        self.relationships.append({
            'driver': driver_attr,
            'driver_value': driver_value,
            'driven': driven_attr,
            'driven_value': driven_value
        })
        
    def setKey(self, defaultsetDrive = True):
        '''
        -셋드라이버 키 세팅
        '''
        if not self.relationships:
            cmds.warning("No relationships added!")
            return
            
        for rel in self.relationships:
            # Set 0
            if defaultsetDrive:
                cmds.setDrivenKeyframe(rel['driven'], 
                                    cd=rel['driver'], 
                                    dv=0, 
                                    v=0)
            
            # Set valuqes
            cmds.setDrivenKeyframe(rel['driven'], 
                                 cd=rel['driver'], 
                                 dv=rel['driver_value'], 
                                 v=rel['driven_value'])
            
            # animation curve
            anim_curve = cmds.listConnections(rel['driven'], type='animCurve')
            if anim_curve:
                cmds.keyTangent(anim_curve, itt='linear', ott='linear')







driver = "L_ankleIk_PV_Ctrl"
driverAttr = "follow"
driven = "L_ankleIk_PV_follow_blendMatrix"
targetIndexs = cmds.getAttr(driven + ".target" , multiIndices=True) or []
driverAttrEnumData = cmds.attributeQuery(driverAttr ,node = driver ,listEnum=True)[0].split(":")

workData = list(zip(driverAttrEnumData , targetIndexs))
count = 0 
for enum , targetIndex in workData:
    SD = SetDrivenKey()
    SD.addDriven("{}.{}" .format(driver , driverAttr) , count , driven + ".target[{}].useMatrix".format(targetIndex) , 1)

    exceptList = [x for x in targetIndexs if x != targetIndex ]
    print (exceptList)
    for other in exceptList:
        SD.addDriven("{}.{}" .format(driver , driverAttr) , count , driven + ".target[{}].useMatrix".format(other) , 0)



    count +=1
    SD.setKey(False)


'''
driverObj = "L_hipIk_Ctrl"
SD.addDriven(driverObj + ".ballRoll" , 10 , "L_ballRoll.rotateX" , 90 )
SD.addDriven(driverObj + ".ballRoll" ,-10 ,"L_ballHeelRoll.rotateX" , -90 )
SD.addDriven(driverObj + ".toeTipRoll" , 10 , "L_toeEndRoll.rotateX" , 90 )
SD.addDriven(driverObj + ".toeTipRoll" , -10 , "L_heelRoll.rotateX" , -90 )
SD.addDriven(driverObj + ".toeRoll" , 10 , "L_toeRoll.rotateX" , 90)
SD.addDriven(driverObj + ".toeRoll" , -10 , "L_toeRoll.rotateX" , -90)
SD.addDriven(driverObj + ".inOut" , 10 , "L_inRoll.rotateZ" , 90)
SD.addDriven(driverObj + ".inOut" , -10 , "L_outRoll.rotateZ" , -90)
SD.addDriven(driverObj + ".heelSpin" , 10 , "L_heelSpin.rotateY" , 90 )
SD.addDriven(driverObj + ".heelSpin" , -10 , "L_heelSpin.rotateY" , -90 )

SD.addDriven(driverObj + ".heelSpin" , 10 , "L_heelSpin.rotateY" , 90 )
SD.addDriven(driverObj + ".heelSpin" , -10 , "L_heelSpin.rotateY" , -90 )

SD.addDriven(driverObj + ".ballSpin" , 10 , "L_ballSpin.rotateY" , 90 )
SD.addDriven(driverObj + ".ballSpin" , -10 , "L_ballSpin.rotateY" , -90 )

SD.addDriven(driverObj + ".toeSpin" , 10 , "L_toeEndSpin.rotateY" , 90 )
SD.addDriven(driverObj + ".toeSpin" , -10 , "L_toeEndSpin.rotateY" , -90 )

SD.setKey()
'''