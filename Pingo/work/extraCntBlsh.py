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
        
    def setKey(self):
        '''
        -셋드라이버 키 세팅
        '''
        if not self.relationships:
            cmds.warning("No relationships added!")
            return
            
        for rel in self.relationships:
            # Set 0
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

def addCustomAttr(item, longName, attrType, **kwargs):
    '''
    지정된 타입과 옵션으로 오브젝트에 사용자 정의 속성(Custom Attribute)을 추가합니다.

    Args:
        item (str): 속성을 추가할 대상 노드.
        longName (str): 추가할 속성의 이름.
        attrType (str): 속성의 데이터 타입 ('float', 'int', 'bool', 'string', 'enum', 'matrix').
        **kwargs: cmds.addAttr에 전달할 추가 인자 (예: min, max, dv 등).

    Returns:
        str or None: 생성된 속성 경로, 실패 시 None.
    '''
    attrPath = "{}.{}".format(item, longName)
    if cmds.attributeQuery(longName, node=item, exists=True):
        return attrPath
    
    typeMap = {
        'float': {'at': 'double'}, 'int': {'at': 'long'}, 'bool': {'at': 'bool'},
        'matrix': {'at': 'matrix'}, 'enum': {'at': 'enum'},
    }
    
    attrArgs = typeMap.get(attrType, {}).copy()
    if attrType not in ['string', 'matrix'] and 'k' not in kwargs and 'cb' not in kwargs:
        attrArgs["k"] = True
    if attrType == "enum" and (not kwargs.get('en') or ':' not in kwargs.get('en', '')):
        attrArgs["en"] = "A:B"
        
    attrArgs.update(kwargs)
    cmds.addAttr(item, ln=longName, **attrArgs)
    return attrPath




L_eye_blsh_Name = "Eye_L"
R_eye_blsh_Name = "Eye_R"

Puff_blsh_Name = "Face"

target_Data = {
    "IrisBig_L" : { "driverValue" : 10 ,
              "drivenValue" : 1 ,
              "min" : -10,
              "max" : 10,
              "driverAttr" : "Iris_L",
              "drivenAttr" : "Pu_OutBig",
              "driven" : "{}" .format(L_eye_blsh_Name),
              "driver" : "EyeBlsh_Ctrl"
    },
    "IrisBig_R" : { "driverValue" : 10 ,
                  "drivenValue" : 1 ,
                  "min" : -10,
                  "max" : 10,
                  "driverAttr" : "Iris_R",
                  "drivenAttr" : "Pu_OutBig",
                  "driven" : "{}" .format(R_eye_blsh_Name),
                  "driver" : "EyeBlsh_Ctrl"
    },
    "IrisSmall_L" : { "driverValue" : -10 ,
                  "drivenValue" : 1 ,
                  "min" : -10,
                  "max" : 10,
                  "driverAttr" : "Iris_L",
                  "drivenAttr" : "Pu_OutSmall",
                  "driven" : "{}" .format(L_eye_blsh_Name),
                  "driver" : "EyeBlsh_Ctrl"
    },
    "IrisSmall_R" : { "driverValue" : -10 ,
                  "drivenValue" : 1 ,
                  "min" : -10,
                  "max" : 10,
                  "driverAttr" : "Iris_R",
                  "drivenAttr" : "Pu_OutSmall",
                  "driven" : "{}" .format(R_eye_blsh_Name),
                  "driver" : "EyeBlsh_Ctrl"
    },
    "PupilBig_L" : { "driverValue" : 10 ,
                          "drivenValue" : 1 ,
                          "min" : -10,
                          "max" : 10,
                          "driverAttr" : "Pupil_L",
                          "drivenAttr" : "Pu_InBig",
                          "driven" : "{}" .format(L_eye_blsh_Name),
                          "driver" : "EyeBlsh_Ctrl"
    },
    "PupilBig_R" : { "driverValue" : 10 ,
                    "drivenValue" : 1 ,
                    "min" : -10,
                    "max" : 10,
                    "driverAttr" : "Pupil_R",
                    "drivenAttr" : "Pu_InBig",
                    "driven" : "{}" .format(R_eye_blsh_Name),
                    "driver" : "EyeBlsh_Ctrl"
    },


    "PupilSmall_L" : { "driverValue" : -10 ,
                      "drivenValue" : 1 ,
                      "min" : -10,
                      "max" : 10,
                      "driverAttr" : "Pupil_L",
                      "drivenAttr" : "Pu_InSmall",
                      "driven" : "{}" .format(L_eye_blsh_Name),
                      "driver" : "EyeBlsh_Ctrl"
    },
    "PupilSmall_R" : { "driverValue" : -10 ,
                    "drivenValue" : 1 ,
                    "min" : -10,
                    "max" : 10,
                    "driverAttr" : "Pupil_R",
                    "drivenAttr" : "Pu_InSmall",
                    "driven" : "{}" .format(R_eye_blsh_Name),
                    "driver" : "EyeBlsh_Ctrl"
    },



    "Puff_L" : { "driverValue" : 10 ,
                "drivenValue" : 1 ,
                "min" : 0,
                "max" : 10,
                "driverAttr" : "Puff_L",
                "drivenAttr" : "Ch_Puff_L",
                "driven" : "{}" .format(Puff_blsh_Name),
                "driver" : "MouthBlsh_Ctrl"
    },
    "Puff_R" : { "driverValue" : 10 ,
                "drivenValue" : 1 ,
                "min" : 0,
                "max" : 10,
                "driverAttr" : "Puff_R",
                "drivenAttr" : "Ch_Puff_R",
                "driven" : "{}" .format(Puff_blsh_Name),
                "driver" : "MouthBlsh_Ctrl"
    }
}




setDrivenKey = SetDrivenKey()

for key, data in target_Data.items():
    driver = data.get("driver")
    driven = data.get("driven")
    
    driverAttrName = data.get("driverAttr")
    drivenAttrName = data.get("drivenAttr")

    driverValue = data.get("driverValue")
    drivenValue = data.get("drivenValue")
    min = data.get("min")
    max = data.get("max")

    if not cmds.objExists(driver):
        raise ValueError("Driver object '{}' does not exist.".format(driver))



    driverAttr = "{}.{}". format(driver, driverAttrName)
    drivenAttr = "{}.{}". format(driven, drivenAttrName)


        

    if not cmds.attributeQuery(driverAttrName, node=driver, exists=True):
        addCustomAttr(driver, driverAttrName, "float",**{ "min":min, "max":max, "dv":0, "k":True})


    if not cmds.objExists(driverAttr) or not cmds.objExists(drivenAttr):
        print("Driver or driven attribute does not exist: {} or {}".format(driverAttr, drivenAttr))
        continue

    print("Attribute already exists: {}".format(driverAttr))
    setDrivenKey.addDriven(driverAttr , driverValue,  drivenAttr ,  drivenValue)
    setDrivenKey.setKey()




