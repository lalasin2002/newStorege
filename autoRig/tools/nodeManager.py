# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import maya.cmds as cmds
import copy


class nodeManager():
     def __init__(self):
          self.default_data = {"node_id" : None,
                               "node_type" : None,
                               "node_name" : None,

                                "user_type" : None,
                                "set_attrs" : None,

                                

                                "tag" : {"rig_module": None,
                                         "rig_build" : None,
                                         "rig_side" : None,
                                         "rig_part" : None,
                                         "rig_system" :None
                                         },
                            
                                "meta" : {"description": None},

                                "source" : None,
                                "destination" : None


                               }


